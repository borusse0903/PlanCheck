"""Group a pattern line with its geometrically connected axis marker."""

from bisect import bisect_left, bisect_right
from collections import defaultdict
from math import dist, isfinite
from statistics import median

from shapely import set_precision
from shapely.geometry import LineString
from shapely.ops import polygonize

from .normalize import _subpaths
from .gui.pattern_picking import Ink, _unit


def axis_groups(paths, texts, sheet):
    heads = defaultdict(list)
    bodies = defaultdict(list)
    dots = defaultdict(list)
    labels = defaultdict(list)
    for text in texts.values():
        if text.text.strip():
            bounds = sheet.bounds(text.bounds)
            if isfinite(bounds[0]):
                labels[text.object_path[:-1], text.layer_name].append((bounds[0], text.object_path, bounds))
    for group in labels.values():
        group.sort(key=lambda row: row[0])
    for ref, path in paths.items():
        a, b, c, d = sheet.bounds(path.bounds)
        size = max(c - a, d - b)
        center = ((a + c) / 2, (b + d) / 2)
        key = (ref[:-1], path.layer_name)
        if path.clip_paths:
            continue
        if size <= .3 and path.style.fill_rule:
            dots[key].append((ref, center, path.style.fill_rgba))
        elif path.stroked and not path.style.fill_rule:
            if 2 <= size <= 18 and .85 <= (c - a) / max(d - b, .001) <= 1.18:
                lines = [LineString(piece.points) for subpath in _subpaths(sheet, path, .035, True)
                         for piece in subpath]
                if 3 <= len(lines) <= 16:
                    polygons = list(polygonize([set_precision(line, .02) for line in lines]))
                    radii = [dist(p, center) for line in lines for p in line.coords]
                    radius = median(radii)
                    if len(polygons) == 1 and radius > 0 and max(radii)-min(radii) <= .15 * radius:
                        inside = _inside_labels(labels.get(key, ()), center, radius)
                        if len(inside) == 1:
                            heads[key].append((ref, center, radius, inside[0]))
            if size < 8 or (not path.style.dash_array and len(path.segments) < 6):
                continue
            marks = _axis_strokes(path, sheet)
            if not marks:
                continue
            axis = _unit(max(marks, key=lambda mark: dist(mark.start, mark.end)))
            if axis is not None:
                bodies[key].append((ref, path.style, axis, marks))

    for key, markers in heads.items():
        spanning = _two_ended_axes(markers, bodies[key], dots[key], texts)
        for member, refs in spanning.items():
            yield member, refs

        claimed = defaultdict(list)
        for head, center, radius, label in markers:
            if head in spanning:
                continue
            primary = []
            for ref, style, axis, marks in bodies[key]:
                intervals = _carrier(marks, center, axis)
                if intervals is None:
                    continue
                lo, hi = intervals[0][0], intervals[-1][1]
                end = min(abs(lo), abs(hi))
                if hi - lo < 5 * radius or not .9 * radius <= end <= 1.18 * radius or lo * hi < 0:
                    continue
                gaps = [b[0] - a[1] for a, b in zip(intervals, intervals[1:])]
                if not style.dash_array and (len(gaps) < 2 or min(gaps) <= .045):
                    continue
                primary.append((ref, style, axis, intervals))
            if len(primary) != 1:
                continue
            ref, style, axis, carrier = primary[0]
            lo, hi = carrier[0][0], carrier[-1][1]
            refs = {head, label, ref}
            gaps = [(a[1], b[0]) for a, b in zip(carrier, carrier[1:])]
            for candidate, other_style, _, marks in bodies[key]:
                if candidate == ref or other_style != style:
                    continue
                intervals = _carrier(marks, center, axis)
                if intervals and len(intervals) >= 3 and all(
                    any(start - .08 <= a <= b <= end + .08 for start, end in gaps)
                    for a, b in intervals
                ):
                    refs.add(candidate)
            ux, uy = axis
            for dot, position, color in dots[key]:
                if color == style.stroke_rgba and min(dist(position, (center[0]+t*ux, center[1]+t*uy))
                                                      for t in (lo, hi)) <= .12:
                    refs.add(dot)
            for member in refs:
                claimed[member].append(refs)
        for member, groups in claimed.items():
            if member not in spanning and len(groups) == 1:
                yield member, tuple(sorted(groups[0]))


def _axis_strokes(path, sheet):
    marks = []
    for subpath in _subpaths(sheet, path, .035, False):
        # PDF exporters can place a zero-length line before the first
        # actual dash. Keep the subpath if the remaining ink is one segment.
        visible = [piece for piece in subpath if piece.kind != "line"
                   or piece.points[0] != piece.points[-1]]
        if not visible:
            continue
        if len(visible) != 1 or visible[0].kind != "line" or visible[0].closes:
            return ()
        a, b = visible[0].points
        marks.append(Ink(path.object_path, a, b))
    return marks


def _two_ended_axes(markers, bodies, dots, texts):
    by_label = defaultdict(list)
    for marker in markers:
        by_label[texts[marker[3]].text.strip()].append(marker)

    claimed = defaultdict(list)
    for matches in by_label.values():
        for i, (head, center, radius, label) in enumerate(matches):
            for other_head, other_center, other_radius, other_label in matches[i + 1:]:
                length = dist(center, other_center)
                if length < 10 * max(radius, other_radius):
                    continue
                axis = tuple((b - a) / length for a, b in zip(center, other_center))
                styles = defaultdict(dict)
                for ref, style, _, marks in bodies:
                    intervals = _carrier(marks, center, axis)
                    if (intervals and intervals[0][0] >= .9 * radius
                            and intervals[-1][1] <= length - .9 * other_radius):
                        styles[style][ref] = intervals

                for style, parts in styles.items():
                    ink = sorted({pair for intervals in parts.values() for pair in intervals
                                  if pair[1] - pair[0] > .01})
                    if not ink:
                        continue
                    lo, hi = ink[0][0], ink[-1][1]
                    if lo > 1.18 * radius or length - hi > 1.18 * other_radius:
                        continue
                    if style.dash_array:
                        if len(parts) != 1 or len(ink) != 1:
                            continue
                    elif not _continuous_axis_ink(ink):
                        continue
                    refs = {head, label, other_head, other_label, *parts}
                    for dot, position, color in dots:
                        dx, dy = (b - a for a, b in zip(center, position))
                        ux, uy = axis
                        t = dx * ux + dy * uy
                        if (color == style.stroke_rgba and abs(dx * uy - dy * ux) <= .08
                                and (.9 * radius <= t <= lo + .12
                                     or hi - .12 <= t <= length - .9 * other_radius)):
                            refs.add(dot)
                    for member in refs:
                        claimed[member].append(refs)
    return {ref: tuple(sorted(groups[0])) for ref, groups in claimed.items()
            if all(len(claimed[member]) == 1 for member in groups[0])}


def _continuous_axis_ink(ink):
    # Exporters can split the long and short strokes at unrelated object
    # boundaries. Verify the gaps after ordering all source segments on the axis.
    gaps = [c - b for (_, b), (c, _) in zip(ink, ink[1:])]
    if len(gaps) < 5:
        return False
    gap = median(gaps)
    return gap > .045 and all(abs(probe - gap) <= max(.06, .08 * gap) for probe in gaps)


def _carrier(marks, center, axis):
    cx, cy = center
    ux, uy = axis
    intervals = []
    for mark in marks:
        ends = [(x-cx, y-cy) for x, y in (mark.start, mark.end)]
        if any(abs(x*uy - y*ux) > .08 for x, y in ends):
            return None
        intervals.append(tuple(sorted(x*ux + y*uy for x, y in ends)))
    return sorted(intervals)


def _inside_labels(group, center, radius):
    """Broad x range only. Keep the original strict four-corner test."""
    x = center[0]
    lo = bisect_left(group, x - radius, key=lambda row: row[0])
    hi = bisect_right(group, x + radius, key=lambda row: row[0])
    return [ref for _, ref, (x0, y0, x1, y1) in group[lo:hi]
            if max(dist((u, v), center) for u in (x0, x1) for v in (y0, y1)) < .92 * radius]
