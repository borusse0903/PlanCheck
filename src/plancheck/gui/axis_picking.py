"""Group a pattern line with its geometrically connected axis marker."""

from collections import defaultdict
from math import dist
from statistics import median

from shapely import set_precision
from shapely.geometry import LineString
from shapely.ops import polygonize

from ..normalize import _subpaths
from .pattern_picking import _straight_ink, _unit


def axis_groups(paths, texts, sheet):
    heads = defaultdict(list)
    bodies = defaultdict(list)
    dots = defaultdict(list)
    labels = [(text, sheet.bounds(text.bounds)) for text in texts.values() if text.text.strip()]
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
                        inside = [text.object_path for text, (x0, y0, x1, y1) in labels
                                  if text.layer_name == path.layer_name and text.object_path[:-1] == key[0]
                                  and max(dist((x, y), center) for x in (x0, x1) for y in (y0, y1)) < .92 * radius]
                        if len(inside) == 1:
                            heads[key].append((ref, center, radius, inside[0]))
            if size < 8 or (not path.style.dash_array and len(path.segments) < 6):
                continue
            marks = tuple(_straight_ink(path, sheet))
            if not marks or len(marks) * 2 != len(path.segments):
                continue
            axis = _unit(max(marks, key=lambda mark: dist(mark.start, mark.end)))
            if axis is not None:
                bodies[key].append((ref, path.style, axis, marks))

    for key, markers in heads.items():
        claimed = defaultdict(list)
        for head, center, radius, label in markers:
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
            if len(groups) == 1:
                yield member, tuple(sorted(groups[0]))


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
