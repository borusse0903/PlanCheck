"""Recognize narrow, bounded hatch strips drawn as independent strokes."""

from collections import Counter, defaultdict
from math import atan2, cos, degrees, radians, sin
from statistics import median

from shapely.geometry import LineString, box
from shapely.strtree import STRtree

_ALIGNMENT = .04
_PITCH_TOLERANCE = .025
_MIN_STROKES = 10


def hatch_strips(items):
    """Yield source indices, rectangular support and pitch for regular strips."""
    references = Counter(ref for item in items for ref in item.object_paths)
    strokes = defaultdict(list)
    rails = [[], []]
    for index, item in enumerate(items):
        if (item.kind != "line" or item.comparison_geometry.geom_type != "LineString"
                or item.properties.get("dash_array_mm") != ()):
            continue
        x0, y0, x1, y1 = item.comparison_geometry.bounds
        along = int(y1 - y0 > x1 - x0)
        a, b, c, d = (y0, x0, y1, x1) if along else (x0, y0, x1, y1)
        if d - b > .005:
            continue
        if c - a >= 3:
            rails[along].append(index)
        if .4 <= c - a <= 8 and all(len(ref) == 1 and references[ref] == 1 for ref in item.object_paths):
            style = item.properties
            key = (along, item.layer_name, round(a / _ALIGNMENT), round(c / _ALIGNMENT),
                   style.get("stroke_rgba"), round(style.get("stroke_width_mm") or 0, 4), style.get("line_cap"))
            strokes[key].append(((b + d) / 2, a, c, index))

    trees = [STRtree([items[index].comparison_geometry for index in rail]) for rail in rails]
    for (along, layer, *_), candidates in strokes.items():
        for run, pitch in _regular_runs(candidates):
            lower = median(mark[1] for mark in run)
            upper = median(mark[2] for mark in run)
            start, stop = run[0][0], run[-1][0]
            if upper - lower < 1.3 * pitch:
                continue
            if not all(_has_border(items, rails[1 - along], trees[1 - along], along, layer,
                                   edge, start, stop) for edge in (lower, upper)):
                continue
            bounds = (start, lower, stop, upper) if along else (lower, start, upper, stop)
            yield tuple(mark[3] for mark in run), box(*bounds), round(pitch, 3), 90 * along


def _regular_runs(candidates):
    stations = []
    for mark in sorted(candidates):
        if stations and mark[0] - stations[-1][0][0] <= .005:
            stations[-1].append(mark)
        else:
            stations.append([mark])
    start = 0
    pitch = None
    for index in range(1, len(stations)):
        gap = stations[index][0][0] - stations[index - 1][0][0]
        if pitch is None and .2 <= gap <= 1.3:
            pitch = gap
        if pitch is not None and abs(gap - pitch) <= _PITCH_TOLERANCE:
            continue
        if index - start >= _MIN_STROKES:
            yield [mark for station in stations[start:index] for mark in station], pitch
        start = index
        pitch = None
    if len(stations) - start >= _MIN_STROKES:
        yield [mark for station in stations[start:] for mark in station], pitch


def _has_border(items, rails, tree, along, layer, edge, start, stop):
    area = (start, edge - .1, stop, edge + .1) if along else (edge - .1, start, edge + .1, stop)
    spans = []
    for position in tree.query(box(*area)):
        item = items[rails[position]]
        if item.layer_name != layer:
            continue
        lo, hi = item.comparison_geometry.bounds[(1 - along)::2]
        spans.append((max(start, lo), min(stop, hi)))
    covered, end = 0., start
    for lo, hi in sorted(spans):
        covered += max(0, hi - max(lo, end))
        end = max(end, hi)
    return covered >= .85 * (stop - start)


def framed_hatches(items, clip_by_ref):
    """Group strokes with a shared rectangular clip and a separate drawn frame."""
    groups = defaultdict(list)
    frame_edges = set()
    lines = []
    references = Counter(ref for item in items for ref in item.object_paths)

    def key(bounds, layer):
        return layer, tuple(round(value, 2) for value in bounds)

    for index, item in enumerate(items):
        if item.kind != "line" or item.comparison_geometry.geom_type != "LineString":
            continue
        lines.append(index)
        if all(ref not in clip_by_ref for ref in item.object_paths):
            frame_edges.add(key(item.geometry.bounds, item.layer_name))
        elif all(ref in clip_by_ref for ref in item.object_paths):
            clips = {clip_by_ref[ref] for ref in item.object_paths}
            if len(clips) == 1:
                bounds, = clips
                groups[bounds, item.layer_name].append(index)
    tree = STRtree([items[i].comparison_geometry for i in lines])
    for (bounds, layer), seeds in groups.items():
        x0, y0, x1, y1 = bounds
        edges = ((x0, y0, x1, y0), (x0, y1, x1, y1), (x0, y0, x0, y1), (x1, y0, x1, y1))
        if len(seeds) < 5 or not all(key(edge, layer) in frame_edges for edge in edges):
            continue
        frame = box(*bounds)
        search = frame.buffer(.01)
        styles = {_stroke_style(items[i]) for i in seeds}
        members = set(seeds)
        for position in tree.query(search):
            i = lines[position]
            item = items[i]
            if (item.layer_name == layer and _stroke_style(item) in styles
                    and all(len(ref) == 1 and clip_by_ref.get(ref, bounds) == bounds for ref in item.object_paths)
                    and search.covers(item.comparison_geometry)):
                members.add(i)
        counts = Counter(ref for i in members for ref in items[i].object_paths)
        # Repainting or removing a PDF object must not affect other primitives.
        if len(counts) < 5 or any(references[ref] != count for ref, count in counts.items()):
            continue
        yield sorted(members), frame


def _stroke_style(item):
    props = item.properties
    return (props.get("stroke_rgba"), round(props.get("stroke_width_mm") or 0, 4), props.get("line_cap"))


def framed_pattern(strokes, frame):
    """Describe the visible line families without their absolute phase."""
    families = defaultdict(list)
    dots = []
    for stroke in strokes:
        a, b = stroke.comparison_geometry.coords[0], stroke.comparison_geometry.coords[-1]
        if a == b:
            dots.append(a)
            continue
        angle = round(degrees(atan2(b[1] - a[1], b[0] - a[0])), 1) % 180
        families[angle].append((a, b, stroke.properties.get("dash_array_mm") or ()))

    def pitch(values):
        values = sorted(set(round(v, 2) for v in values))
        gaps = [b - a for a, b in zip(values, values[1:]) if b - a > .04]
        return round(median(gaps), 2) if gaps else None

    signature = []
    for angle, strokes in sorted(families.items()):
        ux, uy = cos(radians(angle)), sin(radians(angle))
        carriers = defaultdict(list)
        for a, b, dash in strokes:
            across = round(((a[1] + b[1]) * ux - (a[0] + b[0]) * uy) / 2, 2)
            lo, hi = sorted((x * ux + y * uy for x, y in (a, b)))
            carriers[across].append((lo, hi, dash))
        styles = set()
        patterns = set()
        center = frame.centroid
        station = center.x * ux + center.y * uy
        half = sum(frame.bounds[2:]) - sum(frame.bounds[:2])
        for across, spans in carriers.items():
            axis = LineString([
                (t * ux - across * uy, t * uy + across * ux)
                for t in (station - half, station + half)
            ])
            visible = frame.intersection(axis)
            if visible.length < min(2., half / 5):
                continue
            intervals = sorted(spans)
            end = intervals[0][1]
            broken = False
            for lo, hi, _ in intervals[1:]:
                broken |= lo - end > .06
                end = max(end, hi)
            broken |= visible.length - (end - intervals[0][0]) > .12
            explicit = {tuple(round(v, 3) for v in dash) for _, _, dash in intervals if dash}
            styles.add("dashed" if broken or explicit else "solid")
            patterns.update(explicit)
        signature.append((angle, pitch(carriers), tuple(sorted(styles)), tuple(sorted(patterns))))
    return tuple(signature), (pitch(x for x, _ in dots), pitch(y for _, y in dots)) if dots else ()
