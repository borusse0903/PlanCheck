"""Recognize narrow, bounded hatch strips drawn as independent strokes."""

from collections import Counter, defaultdict
from math import atan2, cos, degrees, radians, sin
from statistics import median

from shapely import GeometryType, bounds, get_type_id, set_precision
from shapely.geometry import LineString, box
from shapely.ops import polygonize, unary_union
from shapely.strtree import STRtree

_ALIGNMENT = .04
_PITCH_TOLERANCE = .025
_MIN_STROKES = 10


def _line_bounds(items):
    """Batch GEOS calls, preserving original indices and clipped geometry."""
    for start in range(0, len(items), 4096):
        candidates = [(i, item) for i, item in enumerate(items[start:start+4096], start)
                      if item.kind == "line" and item.properties.get("dash_array_mm") == ()]
        geoms = [item.comparison_geometry for _, item in candidates]
        for (i, item), kind, box_bounds in zip(candidates, get_type_id(geoms), bounds(geoms).tolist()):
            if kind == GeometryType.LINESTRING:
                yield i, item, box_bounds


def hatch_strips(items):
    """Yield source indices, rectangular support and pitch for regular strips."""
    references = Counter(ref for item in items for ref in item.object_paths)
    strokes = defaultdict(list)
    rails = [[], []]
    for index, item, (x0, y0, x1, y1) in _line_bounds(items):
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


def compound_diagonal_strips(items):
    """Recover hatch strips emitted as many disconnected subpaths of one stroke."""
    rails = [[], []]
    candidates = defaultdict(list)
    for index, item, (x0, y0, x1, y1) in _line_bounds(items):
        dx, dy = x1 - x0, y1 - y0
        if min(dx, dy) <= .005 and max(dx, dy) >= 3:
            rails[int(dy > dx)].append(index)
        elif len(item.object_paths) == 1 and min(dx, dy) >= .5 and abs(dx - dy) <= .09:
            a, b = item.comparison_geometry.coords
            rising = (b[0] - a[0]) * (b[1] - a[1]) > 0
            for along, lo, hi, station in ((0, x0, x1, (y0 + y1) / 2),
                                           (1, y0, y1, (x0 + x1) / 2)):
                if hi - lo <= 12:
                    key = (along, item.layer_name, item.object_paths[0], rising, round(lo, 1), round(hi, 1))
                    candidates[key].append((station, lo, hi, index))

    trees = [STRtree([items[index].comparison_geometry for index in rail]) for rail in rails]
    strips = []
    for (along, layer, _, rising, *_), marks in candidates.items():
        if len(marks) < _MIN_STROKES:
            continue
        for run, pitch in _regular_runs(marks, tolerance=.065):
            lower = median(mark[1] for mark in run)
            upper = median(mark[2] for mark in run)
            start, stop = run[0][0], run[-1][0]
            if not all(_has_border(items, rails[1 - along], trees[1 - along], along, layer,
                                   edge, start, stop) for edge in (lower, upper)):
                continue
            bounds = (start, lower, stop, upper) if along else (lower, start, upper, stop)
            strips.append((tuple(mark[3] for mark in run), box(*bounds), round(pitch / 2 ** .5, 3),
                           45 if rising else -45))
    claimed = set()
    for strip in sorted(strips, key=lambda strip: -len(strip[0])):
        if not claimed.intersection(strip[0]):
            claimed.update(strip[0])
            yield strip


def _regular_runs(candidates, tolerance=_PITCH_TOLERANCE):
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
        if pitch is not None and abs(gap - pitch) <= tolerance:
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
        contour = frame.boundary.buffer(.01)
        styles = {_stroke_style(items[i]) for i in seeds}
        members = set(seeds)
        for position in tree.query(search):
            i = lines[position]
            item = items[i]
            if (item.layer_name == layer and _stroke_style(item) in styles
                    and all(len(ref) == 1 and clip_by_ref.get(ref, bounds) == bounds for ref in item.object_paths)
                    and search.covers(item.comparison_geometry)):
                members.add(i)
        # Keep frame segments as lines, including when a paint operation
        # also contains hatch strokes. Round dots may touch the boundary.
        members = {i for i in members if items[i].comparison_geometry.length == 0
                   or not contour.covers(items[i].comparison_geometry)}
        if len(members) >= 5:
            yield sorted(members), frame


def clipped_transverse_hatches(items, clips, excluded):
    """Recognize regular strokes spanning the width of one shared rectangular clip."""
    groups = defaultdict(list)
    for index, item in enumerate(items):
        if index in excluded or item.kind != "line" or len(item.object_paths) != 1:
            continue
        bounds = clips.get(item.object_paths[0])
        if bounds is None or item.properties.get("dash_array_mm") != ():
            continue
        x0, y0, x1, y1 = bounds
        along = int(y1 - y0 > x1 - x0)
        across = 1 - along
        if bounds[along + 2] - bounds[along] < 4 * (bounds[across + 2] - bounds[across]):
            continue
        line = item.comparison_geometry
        if line.geom_type != "LineString" or len(line.coords) != 2:
            continue
        a, b = sorted(line.coords, key=lambda point: point[across])
        if (abs(a[across] - bounds[across]) <= .002
                and abs(b[across] - bounds[across + 2]) <= .002
                and abs(a[along] - b[along]) <= .002
                and bounds[along] + .002 < a[along] < bounds[along + 2] - .002):
            groups[bounds, along, _stroke_style(item)].append(((a[along] + b[along]) / 2, index))
    for (bounds, along, _), strokes in groups.items():
        if len(strokes) < 5:
            continue
        ordered = sorted(strokes)
        gaps = [b[0] - a[0] for a, b in zip(ordered, ordered[1:])]
        pitch = median(gaps)
        if (pitch <= .002 or any(abs(gap - pitch) > min(.02, pitch * .05) for gap in gaps)
                or ordered[0][0] - bounds[along] > pitch + .002
                or bounds[along + 2] - ordered[-1][0] > pitch + .002):
            continue
        yield [index for _, index in ordered], box(*bounds)


def _stroke_style(item):
    props = item.properties
    return (props.get("stroke_rgba"), round(props.get("stroke_width_mm") or 0, 4), props.get("line_cap"))


def framed_pattern(strokes, frame, verified_styles=None):
    """Describe the visible line families without their absolute phase."""
    families = defaultdict(list)
    dots = []
    for stroke in strokes:
        a, b = stroke.comparison_geometry.coords[0], stroke.comparison_geometry.coords[-1]
        if a == b:
            dots.append(a)
            continue
        if verified_styles:
            angle = 45 if (b[1] - a[1]) * (b[0] - a[0]) > 0 else 135
        else:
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
        styles = verified_styles if verified_styles and len(families) == 1 else tuple(sorted(styles))
        signature.append((angle, pitch(carriers), styles, tuple(sorted(patterns))))
    return tuple(signature), (pitch(x for x, _ in dots), pitch(y for _, y in dots)) if dots else ()


def masonry_hatches(items, excluded):
    """Find diagonal hatches in closed masonry outlines, including wall junctions."""
    outlines, diagonals = defaultdict(list), defaultdict(list)
    for index, item in enumerate(items):
        geometry = item.comparison_geometry
        if (item.kind != "line" or geometry.geom_type != "LineString"
                or "mauerwerk" not in (item.layer_name or "").casefold()
                or item.properties.get("dash_array_mm") != ()):
            continue
        x0, y0, x1, y1 = geometry.bounds
        dx, dy = x1 - x0, y1 - y0
        if min(dx, dy) < .005 and max(dx, dy) > .05:
            outlines[item.layer_name].append(set_precision(geometry, .003))
        elif index not in excluded and min(dx, dy) > .02 and abs(dx - dy) < .015:
            diagonals[item.layer_name].append(index)

    for layer, indices in diagonals.items():
        tree = STRtree([items[index].comparison_geometry for index in indices])
        for region in polygonize(unary_union(outlines[layer])):
            if region.area < 1:
                continue
            boundary = region.boundary.buffer(.025)
            search = region.buffer(.015)
            families = defaultdict(list)
            for position in tree.query(search):
                index = indices[position]
                item = items[index]
                geometry = item.comparison_geometry
                if not search.covers(geometry):
                    continue
                a, b = sorted(geometry.coords)
                direction = 1 if b[1] > a[1] else -1
                if boundary.covers(geometry.boundary):
                    families[direction, _stroke_style(item)].append(
                        (round((a[1] - direction * a[0]) / (2 ** .5), 2), index)
                    )
            matches = []
            for members in families.values():
                carriers = sorted({offset for offset, _ in members})
                gaps = [b - a for a, b in zip(carriers, carriers[1:])]
                if len(gaps) < 2:
                    continue
                pitch = min(gaps)
                if (pitch >= .25 and sum(abs(gap - pitch) <= .04 for gap in gaps) >= 2
                        and all(abs(gap - round(gap / pitch) * pitch) <= .06 for gap in gaps)):
                    matches.append([index for _, index in members])
            if len(matches) == 1:
                members, = matches
                yield sorted(members), region, ("solid",)


def diagonal_hatches(items, excluded):
    """Recover regular diagonal hatch strokes inside a drawn rectangle."""
    horizontal = defaultdict(list)
    vertical = {}
    diagonal = []
    for index, item in enumerate(items):
        line = item.comparison_geometry
        if item.kind != "line" or line.geom_type != "LineString":
            continue
        x0, y0, x1, y1 = line.bounds
        dx, dy = x1 - x0, y1 - y0
        x0, y0, x1, y1 = (round(value, 2) for value in line.bounds)
        if dy < .003 and dx >= 1:
            horizontal[item.layer_name, x0, x1].append((y0, line.bounds[1]))
        elif dx < .003 and dy >= 1:
            vertical[(item.layer_name, x0, y0, y1)] = line.bounds[0]
        elif index not in excluded and min(dx, dy) > .003 and abs(dx - dy) < .01:
            diagonal.append(index)
    tree = STRtree([items[i].comparison_geometry for i in diagonal])
    frames = []
    for (layer, left, right), edges in horizontal.items():
        if right - left > 500:
            continue
        edges = sorted(set(edges))
        for index, (bottom, exact_bottom) in enumerate(edges):
            for top, exact_top in edges[index + 1:]:
                if not 1 <= top - bottom <= 500:
                    continue
                sides = [vertical.get((layer, x, bottom, top)) for x in (left, right)]
                if None not in sides:
                    frames.append((box(sides[0], exact_bottom, sides[1], exact_top), layer))

    claimed = set()
    for frame, layer in sorted(frames, key=lambda entry: entry[0].area):
        search = frame.buffer(.015)
        families = defaultdict(list)
        for position in tree.query(search):
            i = diagonal[position]
            stroke = items[i]
            if i in claimed or stroke.layer_name != layer or not search.covers(stroke.comparison_geometry):
                continue
            a, b = sorted(stroke.comparison_geometry.coords)
            families[(b[1] > a[1], _stroke_style(stroke))].append(i)
        matches = [(members, styles) for (rising, _), members in families.items()
                   if (styles := _diagonal_styles(items, members, frame, rising))]
        if len(matches) == 1:
            (members, styles), = matches
            claimed.update(members)
            yield sorted(members), frame, styles


def _diagonal_styles(items, members, frame, rising):
    # The intercept identifies a diagonal carrier regardless of PDF segmentation.
    direction = 1 if rising else -1
    carriers = defaultdict(list)
    for i in members:
        a, b = sorted(items[i].comparison_geometry.coords)
        offset = round(((a[1] + b[1]) - direction * (a[0] + b[0])) / 2, 2)
        carriers[offset].append(i)
    offsets = sorted(carriers)
    gaps = [b - a for a, b in zip(offsets, offsets[1:])]
    sparse = len(offsets) < 5
    x0, y0, x1, y1 = frame.bounds
    if len(offsets) < 2 or (sparse and max(x1 - x0, y1 - y0) > 15):
        return ()
    pitch = median(gaps)
    if any(abs(gap - pitch) > .045 for gap in gaps):
        return ()

    solid, dashed = [], []
    longest_dash = 0.
    for position, offset in enumerate(offsets):
        axis = LineString([(x, direction * x + offset) for x in (x0, x1)])
        length = frame.intersection(axis).length
        if length < 1.25:
            continue
        strokes = [items[i] for i in carriers[offset]]
        intervals = sorted(sorted((x + direction * y) / (2 ** .5)
                                  for x, y in stroke.comparison_geometry.coords) for stroke in strokes)
        ink = 0.
        end = intervals[0][0]
        for lo, hi in intervals:
            ink += max(0., hi - max(lo, end))
            end = max(end, hi)
        explicit = [stroke.properties["dash_array_mm"] for stroke in strokes
                    if stroke.properties.get("dash_array_mm")]
        if explicit or ink < length - .18:
            dashed.append(position % 2)
            mark = max(max(dash[::2]) for dash in explicit) if explicit else max(hi - lo for lo, hi in intervals)
            longest_dash = max(longest_dash, mark)
        else:
            solid.append((position % 2, length))
    if sparse and not dashed:
        # A small column can show only two complete diagonals after clipping.
        return ("solid",) if len(solid) >= 2 else ()
    # A clipped dash can fill a short carrier end to end.
    if not dashed:
        return ("solid",) if len(solid) >= 3 else ()
    solid_parity = {parity for parity, length in solid if length > longest_dash + .18}
    dashed_parity = set(dashed)
    if len(dashed_parity) == len(solid_parity) == 1 and dashed_parity.isdisjoint(solid_parity):
        return "dashed", "solid"
    return ()


def _clipped_curve_chains(strokes, bounds, along):
    """Yield unbranched curved runs spanning both long edges of a clip."""
    across = 1 - along
    joints = defaultdict(list)
    representatives = {}
    snapped = {}
    for index, (a, b, clipped) in strokes.items():
        keys = [tuple(round(v, 3) for v in point) for point in (a, b)]
        u, v = (representatives.setdefault(key, point) for key, point in zip(keys, (a, b)))
        if u == v:
            continue
        snapped[index] = u, v, clipped
        joints[u].append(index)
        joints[v].append(index)
    strokes = snapped

    unseen = set(strokes)
    while unseen:
        queue = [unseen.pop()]
        tips = []
        branched = False
        for index in queue:
            for point in strokes[index][:2]:
                incident = joints[point]
                if len(incident) == 1:
                    tips.append(point)
                branched |= len(incident) > 2
                for other in incident:
                    if other in unseen:
                        unseen.remove(other)
                        queue.append(other)
        if branched or len(tips) != 2 or len(queue) < 3:
            continue
        if not all(strokes[joints[tip][0]][2] for tip in tips):
            continue
        points = sorted({point for index in queue for point in strokes[index][:2]},
                        key=lambda point: point[across])
        a, b = points[0], points[-1]
        width = b[across] - a[across]
        if (width <= .002 or a not in tips or b not in tips
                or abs(a[across] - bounds[across]) > .002
                or abs(b[across] - bounds[across + 2]) > .002):
            continue
        ordered = {frozenset((u, v)) for u, v in zip(points, points[1:])}
        if ordered != {frozenset(strokes[index][:2]) for index in queue}:
            continue
        chord = LineString((a, b))
        line = LineString(points)
        if line.hausdorff_distance(chord) < .04 * width:
            continue
        # Reject sharp corners in otherwise connected ink.
        angles = [atan2(v[along] - u[along], v[across] - u[across])
                  for u, v in zip(points, points[1:])]
        if any(abs(u - v) > radians(50) for u, v in zip(angles, angles[1:])):
            continue
        # Sample in transverse coordinates so a different polyline subdivision
        # of the same visible curve produces the same profile.
        samples = []
        pairs = list(zip(points, points[1:]))
        for step in range(1, 8):
            x = a[across] + width * step / 8
            u, v = next((u, v) for u, v in pairs if u[across] <= x < v[across])
            p = (x - u[across]) / (v[across] - u[across])
            samples.append(u[along] + p * (v[along] - u[along]) - a[along])
        yield a[along], (*samples, b[along] - a[along]), queue


def clipped_curved_hatches(items, clips, masked, excluded):
    """Recognize translation repeats of clipped curves while retaining source segments."""
    segments = {}
    groups = defaultdict(list)
    for index, item in enumerate(items):
        if index in excluded or item.kind != "line" or len(item.object_paths) != 1:
            continue
        if item.properties.get("dash_array_mm") != ():
            continue
        line = item.comparison_geometry
        if line.geom_type != "LineString" or len(line.coords) != 2 or line.length <= .001:
            continue
        segments[index] = line
        if (bounds := clips.get(item.object_paths[0])) is not None:
            groups[bounds, _stroke_style(item)].append(index)

    indices = list(segments)
    tree = STRtree(list(segments.values()))
    proposals = []
    for (bounds, style), seeds in groups.items():
        if len(seeds) < 6:
            continue
        face = box(*bounds)
        along = int(bounds[3] - bounds[1] > bounds[2] - bounds[0])
        across = 1 - along
        width = bounds[across + 2] - bounds[across]
        if width <= .002 or bounds[along + 2] - bounds[along] < 2 * width:
            continue
        search = face.buffer(.002)
        edges = face.boundary.buffer(.002)
        strokes = {}
        for candidate in tree.query(search):
            index = indices[candidate]
            line = segments[index]
            ref, = items[index].object_paths
            if (ref in masked and clips.get(ref) != bounds
                    or _stroke_style(items[index]) != style
                    or not search.covers(line) or edges.covers(line)):
                continue
            strokes[index] = (*line.coords, ref in masked)
        curves = sorted(_clipped_curve_chains(strokes, bounds, along))
        if len(curves) < 3:
            continue
        gaps = [b[0] - a[0] for a, b in zip(curves, curves[1:])]
        pitch = median(gaps)
        if (pitch <= .002 or any(abs(gap - pitch) > min(.02, pitch * .05) for gap in gaps)
                or curves[0][0] - bounds[along] > pitch + .002
                or bounds[along + 2] - curves[-1][0] > pitch + .002):
            continue
        profile = tuple(median(curve[1][i] for curve in curves) for i in range(8))
        if any(abs(value - mean) > max(.002, .05 * width)
               for _, samples, _ in curves for value, mean in zip(samples, profile)):
            continue
        members = [index for _, _, chain in curves for index in chain]
        signature = along, round(pitch, 2), tuple(round(value, 3) for value in profile)
        proposals.append((members, face, signature))
    claims = Counter(index for members, _, _ in proposals for index in members)
    yield from ((members, face, signature) for members, face, signature in proposals
                if all(claims[index] == 1 for index in members))
