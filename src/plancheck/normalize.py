"""Normalisierung des PDF-Objektmodells in sichtbare Blattkoordinaten."""

from time import monotonic
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from itertools import chain
from math import atan2, degrees, dist, floor, hypot, isclose
from typing import Literal

from shapely import get_coordinates
from shapely.errors import GEOSException
from shapely.geometry import LineString, MultiLineString, MultiPolygon, Polygon, box
from shapely.geometry.base import BaseGeometry
from shapely.ops import polygonize, unary_union

from .dimensions import dimension_groups
from .dimension_geometry import geometric_dimension_groups
from .hatch_ink import drawn_ink, native_ink
from .hatches import (
    clipped_curved_hatches, clipped_transverse_hatches, compound_diagonal_strips, diagonal_hatches, framed_hatches, framed_pattern, hatch_strips, masonry_hatches,
)
from .line_patterns import recognize_line_patterns
from .model import Affine, Page, PathElement, Point, Style, TextElement
from .plan_frame import detect_frame
from .text_groups import group_text

Kind = Literal["line", "curve", "area", "text", "image", "hatch", "dimension", "axis"]
KINDS = ("line", "curve", "area", "text", "image", "hatch", "dimension", "axis")
_LINE_JOIN_MM = .002
_LINE_ANGLE_SINE = .00001
ObjectPaths = tuple[tuple[int, ...], ...]
VectorPath = tuple[tuple[str, tuple[Point, ...]], ...]


@dataclass(slots=True, frozen=True)
class Primitive:
    kind: Kind
    geometry: BaseGeometry
    object_paths: ObjectPaths
    properties: dict
    quad: tuple[Point, ...] = ()
    vector: VectorPath = ()
    fill_rule: str | None = None
    dash_reversed: bool = False
    visible: BaseGeometry | None = None
    text_origin: Point | None = None
    layer_name: str | None = None
    pattern_members: tuple["Primitive", ...] = ()
    text_basis: tuple[float, float, float] | None = None
    partial_object_paths: tuple[tuple[int, ...], ...] = ()
    dimension_labels: tuple[BaseGeometry, ...] = ()
    dimension_ticks: tuple[BaseGeometry, ...] = ()
    dimension_glyphs: tuple[BaseGeometry, ...] = ()
    dimension_members: tuple["Primitive", ...] = ()
    dimension_label_refs: tuple[ObjectPaths, ...] = ()
    hatch_ink: tuple = ()
    axis_members: tuple["Primitive", ...] = ()

    @property
    def pattern_inferred(self):
        return bool(self.pattern_members)

    @property
    def comparison_geometry(self) -> BaseGeometry:
        return self.geometry if self.visible is None else self.visible


def _sheet_transform(page: Page) -> Affine:
    left, bottom, right, top = page.bounds
    scale = page.user_unit * 25.4 / 72
    rotation = {
        0: Affine(e=-left, f=-bottom),
        90: Affine(0, -1, 1, 0, -bottom, right),
        180: Affine(-1, 0, 0, -1, right, top),
        270: Affine(0, 1, -1, 0, top, -left),
    }[page.rotation % 360]
    return Affine(a=scale, d=scale).compose(rotation)


def _styles(style: Style, element, scale, direction=None):
    if style.stroke_width is None and style.stroke_rgba is None:
        return {}
    t = element.transform
    x_scale = hypot(t.a, t.b)
    y_scale = hypot(t.c, t.d)
    determinant = abs(t.a * t.d - t.b * t.c)
    stroke_scale = dash_scale = x_scale
    extra = {}
    if direction is not None and determinant and hypot(*direction):
        x, y = direction
        local_x = (t.d * x - t.c * y) / determinant
        local_y = (t.a * y - t.b * x) / determinant
        dash_scale = hypot(x, y) / hypot(local_x, local_y)
        stroke_scale = determinant / dash_scale
    elif not (
        isclose(x_scale, y_scale, rel_tol=1e-6)
        and abs(t.a * t.c + t.b * t.d) <= 1e-6 * x_scale * y_scale
    ):
        stroke_scale = dash_scale = 1
        extra["stroke_transform_metric"] = tuple(round(value, 10) for value in (
            x_scale ** 2, t.a * t.c + t.b * t.d, y_scale ** 2,
        ))

    dash = style.dash_array
    if dash and len(dash) % 2:
        dash = dash * 2
    scaled_dash = None if dash is None else tuple(value * dash_scale * scale for value in dash)
    phase = None
    if dash and style.dash_phase is not None and sum(dash) > 0:
        phase = (style.dash_phase % sum(dash)) * dash_scale * scale
    return {
        "stroke_rgba": style.stroke_rgba,
        "stroke_width_mm": (
            None if style.stroke_width is None else style.stroke_width * stroke_scale * scale
        ),
        "dash_array_mm": scaled_dash,
        "dash_phase_mm": phase,
        "line_cap": style.line_cap,
        "line_join": style.line_join,
        **extra,
    }


def _midpoint(a, b):
    return (a[0] + b[0]) / 2, (a[1] + b[1]) / 2


def _point_segment_distance(point, start, end):
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = hypot(dx, dy)
    if not length:
        return dist(point, start)
    ux, uy = dx / length, dy / length
    projection = (point[0] - start[0]) * ux + (point[1] - start[1]) * uy
    projected = min(length, max(0, projection))
    return dist(point, (start[0] + projected * ux, start[1] + projected * uy))


def _flatten_cubic(a, b, c, d, tolerance, depth=0):
    if max(_point_segment_distance(b, a, d), _point_segment_distance(c, a, d)) <= tolerance:
        yield d
        return
    if depth == 16:
        raise ValueError("Bézierkurve überschreitet die Unterteilungsgrenze")
    ab, bc, cd = _midpoint(a, b), _midpoint(b, c), _midpoint(c, d)
    abc, bcd = _midpoint(ab, bc), _midpoint(bc, cd)
    middle = _midpoint(abc, bcd)
    yield from _flatten_cubic(a, ab, abc, middle, tolerance, depth + 1)
    yield from _flatten_cubic(middle, bcd, cd, d, tolerance, depth + 1)


@dataclass(frozen=True)
class _Piece:
    kind: str
    points: tuple[Point, ...]
    controls: tuple[Point, ...]
    closes: bool = False


def _subpaths(sheet, path, tolerance, flatten_curves):
    pieces = []
    for segment in path.segments:
        points = tuple(sheet.apply(point) for point in segment.points)
        if segment.kind == "move":
            if pieces:
                yield pieces
            start = cursor = points[0]
            pieces = []
            continue
        if segment.kind == "cubic":
            polyline = (cursor, points[-1])
            if flatten_curves:
                polyline = (cursor, *_flatten_cubic(cursor, *points, tolerance))
            pieces.append(_Piece("curve", polyline, points))
        else:
            pieces.append(_Piece("line", (cursor, points[0]), points))
        cursor = points[-1]
        if segment.closes_subpath and cursor != start:
            pieces.append(_Piece("line", (cursor, start), (start,), True))
            cursor = start
        elif segment.closes_subpath:
            last = pieces[-1]
            pieces[-1] = _Piece(last.kind, last.points, last.controls, True)
    if pieces:
        yield pieces


def _winding(point, ring):
    x, y = point.x, point.y
    winding = 0
    for (ax, ay), (bx, by) in zip(ring, ring[1:]):
        cross = (bx - ax) * (y - ay) - (by - ay) * (x - ax)
        if ay <= y < by and cross > 0:
            winding += 1
        elif by <= y < ay and cross < 0:
            winding -= 1
    return winding


def _filled_geometry(subpaths, rule):
    rings = []
    for pieces in subpaths:
        ring = [pieces[0].points[0]]
        for piece in pieces:
            ring.extend(piece.points[1:])
        if ring[-1] != ring[0]:
            ring.append(ring[0])
        if len(ring) >= 4:
            rings.append(ring)
    if len(rings) == 1:
        polygon = Polygon(rings[0])
        if polygon.is_valid:
            return polygon
    faces = polygonize(unary_union([LineString(ring) for ring in rings]))
    filled = []
    for face in faces:
        interior = face.representative_point()
        winding = sum(_winding(interior, ring) for ring in rings)
        if (winding % 2 if rule == "evenodd" else winding):
            filled.append(face)
    return unary_union(filled)


def _path_primitives(page, sheet, element, kinds, tolerance):
    fill_kind = "hatch" if element.tiling_pattern is not None else "area"
    fill = fill_kind in kinds and element.style.fill_rule and (
        element.tiling_pattern is not None or _visible_color(element.style.fill_rgba)
    )
    stroke = element.stroked and bool({"line", "curve"} & kinds) and _visible_color(element.style.stroke_rgba)
    if not (fill or stroke):
        return
    subpaths = list(_subpaths(sheet, element, tolerance / 8, fill or "curve" in kinds))
    paths = (element.object_path,)
    scale = page.user_unit * 25.4 / 72
    if stroke:
        for pieces in subpaths:
            curve = []
            commands = []
            for piece in pieces:
                kind, points = piece.kind, piece.points
                if kind == "curve":
                    if "curve" in kinds:
                        if not curve:
                            commands = [("m", (points[0],))]
                        curve.extend(points[1:] if curve else points)
                        commands.append(("c", piece.controls))
                    continue
                if curve:
                    if len(set(curve)) > 1:
                        yield Primitive(
                            "curve", LineString(curve), paths, _styles(element.style, element, scale),
                            vector=tuple(commands),
                        )
                    curve = []
                if kind in kinds:
                    dx, dy = points[1][0] - points[0][0], points[1][1] - points[0][1]
                    # Undo display rotation to measure the original stroke transform.
                    direction = {0: (dx, dy), 90: (-dy, dx), 180: (-dx, -dy), 270: (dy, -dx)}
                    style = _styles(element.style, element, scale, direction[page.rotation % 360])
                    # Individual line segments have caps. Join appearance is not reconstructed.
                    style.pop("line_join", None)
                    dash = style.get("dash_array_mm")
                    phase = style.get("dash_phase_mm")
                    reversed_dash = bool(len(pieces) == 1 and points[0] > points[1] and dash and phase is not None)
                    if reversed_dash:
                        style["dash_array_mm"] = (dash[0], *reversed(dash[1:]))
                        style["dash_phase_mm"] = (dash[0] - phase - hypot(dx, dy)) % sum(dash)
                    yield Primitive("line", LineString(points), paths, style, dash_reversed=reversed_dash)
            if len(set(curve)) > 1:
                yield Primitive(
                    "curve", LineString(curve), paths, _styles(element.style, element, scale),
                    vector=tuple(commands),
                )
    if fill:
        geometry = _filled_geometry(subpaths, element.style.fill_rule)
        if not geometry.is_empty:
            commands = []
            for pieces in subpaths:
                commands.append(("m", (pieces[0].points[0],)))
                commands.extend(("c" if piece.kind == "curve" else "l", piece.controls) for piece in pieces)
                commands.append(("h", ()))
            yield Primitive(
                fill_kind, geometry, paths, ({"tiling_pattern": element.tiling_pattern}
                                             if fill_kind == "hatch" else {"fill_rgba": element.style.fill_rgba}),
                vector=tuple(commands), fill_rule=fill,
            )


def _line_endpoints(lines):
    if len(lines) < 32:
        return [(coords[0], coords[-1]) for coords in (line.geometry.coords for line in lines)]
    # Read each geometry once without a separate Python/GEOS call per endpoint.
    points, owners = get_coordinates([line.geometry for line in lines], return_index=True)
    starts = [0, *((owners[1:] != owners[:-1]).nonzero()[0] + 1)]
    if len(starts) != len(lines):
        return [(coords[0], coords[-1]) for coords in (line.geometry.coords for line in lines)]
    ends = [*(index - 1 for index in starts[1:]), len(points) - 1]
    return list(zip(map(tuple, points[starts].tolist()), map(tuple, points[ends].tolist())))


def _join_candidates(endpoints, tolerance, tangents=None, turn_limit=.02, *, endpoints_only=False):
    """Find mutually unique endpoint connections, optionally requiring alignment."""
    buckets = defaultdict(list)
    candidates = {}
    representatives = {}
    multiplicity = defaultdict(int)
    for idx, (a, b) in enumerate(endpoints):
        key = tuple(sorted((a, b))) if tangents is None else (a, b, tangents[idx])
        representative = representatives.setdefault(key, idx)
        multiplicity[representative] += 1

    def cell(point):
        return floor(point[0] / tolerance), floor(point[1] / tolerance)

    for idx in representatives.values():
        a, b = endpoints[idx]
        if dist(a, b) <= tolerance and tangents is None:
            continue
        for side, point in enumerate((a, b)):
            x, y = cell(point)
            buckets[x, y].append((idx, side))

    # Probe each neighbouring cell pair once. Only unique matches
    # survive below, so neighbour order cannot decide a tie.
    adjacent = defaultdict(list)
    for (x, y), members in buckets.items():
        for neighbor in ((x, y+1), (x+1, y-1), (x+1, y), (x+1, y+1)):
            others = buckets.get(neighbor)
            if others is not None:
                adjacent[x, y].append(others)
                adjacent[neighbor].append(members)
    for key, members in buckets.items():
        nearby = members
        if key in adjacent:
            nearby = members.copy()
            for group in adjacent.pop(key):
                nearby.extend(group)
        elif len(members) == 1:
            continue
        for idx, side in members:
            if multiplicity[idx] > 1:
                continue
            origin, other = endpoints[idx][side], endpoints[idx][1 - side]
            found = []
            for target, target_side in nearby:
                if target == idx:
                    continue
                tip, far = endpoints[target][target_side], endpoints[target][1 - target_side]
                if dist(origin, tip) > tolerance:
                    continue
                if endpoints_only:
                    aligned = True
                elif tangents is None:
                    a = (other[0] - origin[0], other[1] - origin[1])
                    b = (far[0] - tip[0], far[1] - tip[1])
                    aligned = (
                        abs(a[0] * b[1] - a[1] * b[0]) <= _LINE_ANGLE_SINE * hypot(*a) * hypot(*b)
                        and max(
                            _point_segment_distance(origin, other, far),
                            _point_segment_distance(tip, other, far),
                        ) <= tolerance
                    )
                else:
                    a, b = tangents[idx][side], tangents[target][target_side]
                    aligned = abs(a[0] * b[1] - a[1] * b[0]) <= turn_limit * hypot(*a) * hypot(*b)
                if aligned and (endpoints_only or a[0] * b[0] + a[1] * b[1] < 0):
                    found.append((target, target_side))
                    if multiplicity[target] > 1:
                        found.append((target, target_side))
                    if len(found) > 1:
                        break
            if len(found) == 1:
                candidates[idx, side] = found[0]
    return {
        side: target for side, target in candidates.items() if candidates.get(target) == side
    }


def _merge_lines(lines):
    # Joining ink uses PDF rounding precision, independent of comparison tolerance.
    tolerance = _LINE_JOIN_MM
    groups = defaultdict(list)
    for line in lines:
        if line.visible is not None or line.properties.get("dash_array_mm") != ():
            yield line
        else:
            key = tuple(
                (name, round(value, 6) if isinstance(value, float) else value)
                for name, value in line.properties.items()
            )
            groups[(line.layer_name, key)].append(line)

    for group in groups.values():
        if len(group) == 1:
            yield group[0]
            continue
        endpoints = _line_endpoints(group)
        joins = _join_candidates(endpoints, tolerance)
        visited = set()
        for idx in range(len(group)):
            if idx in visited or ((idx, 0) in joins and (idx, 1) in joins):
                continue
            side = int((idx, 0) in joins)
            chain = []
            coordinates = []
            current = (idx, side)
            while current is not None and current[0] not in visited:
                item, entry = current
                visited.add(item)
                chain.append(group[item])
                coordinates.extend((endpoints[item][entry], endpoints[item][1 - entry]))
                current = joins.get((item, 1 - entry))
            first, last = coordinates[0], coordinates[-1]
            if len(chain) > 1 and all(
                _point_segment_distance(point, first, last) <= tolerance for point in coordinates
            ):
                refs = tuple(sorted({ref for line in chain for ref in line.object_paths}))
                yield replace(chain[0], geometry=LineString((first, last)), object_paths=refs)
            else:
                yield from chain
        for idx, line in enumerate(group):
            if idx not in visited:
                yield line


def is_exterior_wall(item):
    # PDFium may drop the sharp S in layer names exported by some CAD tools.
    words = (item.layer_name or "").casefold().replace(".", " ").split()
    if words and words[0].isdigit():
        words = words[1:]
    return len(words) >= 2 and words[0] == "wand" and words[1] in {"aussen", "auen"}


def _join_continuous_lines(items, *, across_layers=False):
    """Join contiguous solid strokes while keeping their paint breakpoints."""
    carriers = defaultdict(list)
    for item in items:
        if (item.kind != "line" or item.visible is not None or item.properties.get("line_type")
                or item.properties.get("dash_array_mm") != () or item.geometry.length < _LINE_JOIN_MM):
            yield item
            continue
        a, b = item.geometry.coords
        along = int(abs(b[1] - a[1]) > abs(b[0] - a[0]))
        if a[along] > b[along]:
            a, b = b, a
        length = dist(a, b)
        ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length
        layer = None if across_layers else item.layer_name
        key = along, layer, round(ux, 5), round(uy, 5), round((ux * a[1] - uy * a[0]) / _LINE_JOIN_MM)
        carriers[key].append((a, b, item))

    def stroke_key(properties):
        return tuple(sorted(
            (name, round(value, 6) if isinstance(value, float) else value)
            for name, value in properties.items()
        ))

    def joined(chain):
        if len(chain) == 1 and (len(chain[0][2]) == 1 or not is_exterior_wall(chain[0][2][0])):
            yield from chain[0][2]
            return
        a, b = chain[0][0], chain[-1][1]
        if any(_point_segment_distance(point, a, b) > _LINE_JOIN_MM
               for start, end, _ in chain for point in (start, end)):
            yield from (item for _, _, members in chain for item in members)
            return
        spans = []
        for start, end, members in chain:
            properties = stroke_key(members[0].properties)
            stop = dist(a, end)
            if spans and spans[-1][2] == properties:
                spans[-1] = (spans[-1][0], stop, properties)
            else:
                spans.append((dist(a, start), stop, properties))
        refs = tuple(sorted({ref for _, _, members in chain for item in members for ref in item.object_paths}))
        layers = {item.layer_name for _, _, members in chain for item in members}
        properties = chain[0][2][0].properties
        if len(spans) > 1:
            properties = {**properties, "stroke_spans_mm": tuple(
                (round(start, 6), round(end, 6), style) for start, end, style in spans
            )}
        yield replace(chain[0][2][0], geometry=LineString((a, b)), properties=properties, object_paths=refs,
                      layer_name=next(iter(layers)) if len(layers) == 1 else None)

    for (along, *_), segments in carriers.items():
        chain = []
        for a, b, item in sorted(segments, key=lambda row: (row[0][along], row[1][along])):
            if chain:
                start, end, members = chain[-1]
                color = item.properties.get("stroke_rgba")
                overlap = (is_exterior_wall(item) and a[along] <= end[along]
                           and _point_segment_distance(a, start, end) <= _LINE_JOIN_MM)
                duplicate = dist(start, a) <= _LINE_JOIN_MM and dist(end, b) <= _LINE_JOIN_MM
                if ((overlap or duplicate)
                        and stroke_key(item.properties) == stroke_key(members[0].properties)
                        and color and color[-1] == 255):
                    # CAD exports may paint a full edge and repeat parts of it.
                    # Keep its union and the provenance of every opaque stroke.
                    members.append(item)
                    chain[-1] = (start, max(end, b, key=lambda point: point[along]), members)
                    continue
                mixed_style = (across_layers and item.layer_name != members[0].layer_name
                               and stroke_key(item.properties) != stroke_key(members[0].properties))
                if dist(end, a) > _LINE_JOIN_MM or mixed_style:
                    yield from joined(chain)
                    chain = []
            chain.append((a, b, [item]))
        if chain:
            yield from joined(chain)


def _curve_segments(curve):
    start = curve.vector[0][1][0]
    segments = []
    for _, (a, b, end) in curve.vector[1:]:
        segments.append((start, a, b, end))
        start = end
    return segments


def _tangent(origin, *points):
    for endpoint in points:
        if origin != endpoint:
            return endpoint[0] - origin[0], endpoint[1] - origin[1]
    return 0, 0


def _is_circle(points):
    if len(points) < 9 or not LineString(points).is_ring:
        return False
    # Use vertices rather than interpolating through the interior of a chord.
    ax, ay = min(points)
    bx, by = max(points)
    bx, by = bx - ax, by - ay
    cx, cy = max(points, key=lambda point: abs(bx * (point[1] - ay) - by * (point[0] - ax)))
    cx, cy = cx - ax, cy - ay
    determinant = 2 * (bx * cy - by * cx)
    if abs(determinant) < 1e-9:
        return False
    b2, c2 = bx * bx + by * by, cx * cx + cy * cy
    center = (ax + (cy * b2 - by * c2) / determinant, ay + (bx * c2 - cx * b2) / determinant)
    radius = dist(points[0], center)
    return all(abs(dist(point, center) - radius) <= max(.015, .04 * radius) for point in points)


def _group_circles(items, tolerance):
    groups = defaultdict(list)
    for item in items:
        if item.visible is not None or item.properties.get("dash_array_mm") != ():
            yield item
            continue
        props = item.properties
        key = (item.layer_name, props.get("stroke_rgba"), round(props.get("stroke_width_mm") or 0, 5),
               props.get("line_cap"))
        groups[key].append(item)
    for group in groups.values():
        tangents = []
        controls = []
        endpoints = _line_endpoints(group)
        for item, (a, b) in zip(group, endpoints):
            segments = _curve_segments(item) if item.kind == "curve" else [(a, b)]
            controls.append(segments)
            tangents.append((_tangent(a, *segments[0][1:]), _tangent(b, *reversed(segments[-1][:-1]))))
        joins = _join_candidates(endpoints, tolerance, tangents, turn_limit=.72)
        visited = set()
        for index, item in enumerate(group):
            if index in visited:
                continue
            if endpoints[index][0] == endpoints[index][1] and item.geometry.is_ring:
                visited.add(index)
                if _is_circle(tuple(item.geometry.coords)):
                    yield replace(item, properties=_circle_properties(item))
                else:
                    yield item
                continue
            if (index, 0) not in joins or (index, 1) not in joins:
                continue
            start = current = (index, 0)
            chain, points, vector = [], [], []
            while current is not None and current[0] not in visited:
                part, reverse = current
                visited.add(part)
                chain.append(group[part])
                geometry = tuple(group[part].geometry.coords)
                segments = controls[part]
                if reverse:
                    geometry = geometry[::-1]
                    segments = [segment[::-1] for segment in reversed(segments)]
                if not vector:
                    vector.append(("m", (geometry[0],)))
                elif points[-1] != geometry[0]:
                    vector.append(("l", (geometry[0],)))
                points.extend(geometry if not points or points[-1] != geometry[0] else geometry[1:])
                vector.extend(("c" if len(segment) == 4 else "l", segment[1:]) for segment in segments)
                current = joins.get((part, 1 - reverse))
            if current == start:
                if points[-1] != points[0]:
                    points.append(points[0])
                if _is_circle(points):
                    paths = tuple(sorted({ref for part in chain for ref in part.object_paths}))
                    yield replace(item, kind="curve", geometry=LineString(points), object_paths=paths,
                                  vector=(*vector, ("h", ())), properties=_circle_properties(item))
                    continue
            yield from chain
        for index, item in enumerate(group):
            if index not in visited:
                yield item


def _circle_properties(item):
    properties = {**item.properties, "circle": True}
    properties.pop("line_join", None)
    return properties


def _endpoint_chains(group):
    joins = _join_candidates(_line_endpoints(group), _LINE_JOIN_MM, endpoints_only=True)
    visited = set()
    starts = sorted(range(len(group)), key=lambda index: ((index, 0) in joins and (index, 1) in joins))
    for index in starts:
        if index in visited:
            continue
        entry = int((index, 0) in joins)
        start = current = (index, entry)
        chain = []
        while current is not None and current[0] not in visited:
            part, end = current
            visited.add(part)
            chain.append((group[part], end))
            current = joins.get((part, 1 - end))
        yield chain, current == start


def _joined_curve(chain, closed, *, cloud=False):
    coordinates, vector = [], []
    for item, reverse in chain:
        points = tuple(item.geometry.coords)
        if reverse:
            points = points[::-1]
        if not vector:
            vector.append(("m", (points[0],)))
        elif coordinates[-1] != points[0]:
            vector.append(("l", (points[0],)))
        if cloud:
            vector.append(("l", (points[-1],)))
        else:
            segments = _curve_segments(item)
            if reverse:
                segments = [segment[::-1] for segment in reversed(segments)]
            vector.extend(("c", segment[1:]) for segment in segments)
        coordinates.extend(points if not coordinates or coordinates[-1] != points[0] else points[1:])
    if closed:
        if coordinates[0] != coordinates[-1]:
            coordinates.append(coordinates[0])
        vector.append(("h", ()))
    first = chain[0][0]
    properties = {**first.properties, "revision_cloud": True} if cloud else first.properties
    return replace(first, kind="curve", geometry=LineString(coordinates), vector=tuple(vector),
                   object_paths=tuple(sorted({ref for item, _ in chain for ref in item.object_paths})),
                   properties=properties)


def _is_revision_cloud(points):
    directions = [atan2(b[1] - a[1], b[0] - a[0]) for a, b in zip(points, points[1:])]
    if points[0] == points[-1]:
        directions.append(directions[0])
    turns = [(degrees(b - a) + 180) % 360 - 180 for a, b in zip(directions, directions[1:])]
    for sign in (-1, 1):
        corners = [i for i, turn in enumerate(turns) if -165 <= sign * turn <= -65]
        if len(corners) < 2:
            continue
        if all(sum(2 <= sign * turn <= 45 for turn in turns[a + 1:b]) >= 3
               for a, b in zip(corners, corners[1:])):
            smooth = sum(2 <= sign * turn <= 45 for turn in turns)
            if smooth >= 6 and smooth >= .55 * sum(abs(turn) >= 2 for turn in turns):
                return True
    return False


def _group_revision_clouds(items):
    groups = defaultdict(list)
    for item in items:
        if (item.kind != "line" or item.visible is not None or item.properties.get("dash_array_mm") != ()
                or item.geometry.length <= _LINE_JOIN_MM):
            yield item
            continue
        key = (item.layer_name, tuple((name, round(value, 6) if isinstance(value, float) else value)
                                      for name, value in item.properties.items()))
        groups[key].append(item)
    for group in groups.values():
        for chain, closed in _endpoint_chains(group):
            if len(chain) < 9:
                yield from (item for item, _ in chain)
                continue
            points = [item.geometry.coords[end] for item, end in chain]
            item, end = chain[-1]
            points.append(points[0] if closed else item.geometry.coords[1 - end])
            if _is_revision_cloud(points):
                yield _joined_curve(chain, closed, cloud=True)
            else:
                yield from (item for item, _ in chain)


def _merge_curves(curves):
    groups = defaultdict(list)
    for curve in curves:
        coords = curve.geometry.coords
        if (curve.visible is not None or curve.properties.get("dash_array_mm") != ()
                or curve.properties.get("circle") or curve.properties.get("revision_cloud")
                or coords[0] == coords[-1]):
            yield curve
        else:
            properties = tuple((name, round(value, 6) if isinstance(value, float) else value)
                               for name, value in curve.properties.items())
            groups[(curve.layer_name, properties)].append(curve)
    for group in groups.values():
        for chain, closed in _endpoint_chains(group):
            yield chain[0][0] if len(chain) == 1 else _joined_curve(chain, closed)


def _visible_color(color):
    return color is None or color[-1] != 0


def _clip_mask(paths, sheet, warnings, ref):
    mask = None
    for contour in paths:
        points = [sheet.apply(segment.points[0]) for segment in contour if segment.kind != "cubic"]
        if not contour:
            return Polygon()
        if len(points) < 3 or len(points) != len(contour) or sum(
            segment.kind == "move" for segment in contour
        ) != 1:
            warnings.append(f"{ref}: Komplexer Clip-Pfad im Vergleich nicht ausgewertet")
            continue
        polygon = Polygon(points)
        if not polygon.is_valid:
            warnings.append(f"{ref}: Nicht einfacher Clip-Pfad im Vergleich nicht ausgewertet")
            continue
        mask = polygon if mask is None else mask.intersection(polygon)
        if mask.is_empty:
            return mask
    return mask


def _apply_clip(item, mask):
    if mask is None or mask.covers(item.geometry):
        return item
    visible = item.geometry.intersection(mask)
    if visible.is_empty:
        return None
    if item.kind in {"line", "curve", "area", "hatch"}:
        polygon = item.kind in {"area", "hatch"}
        target = "Polygon" if polygon else "LineString"
        if visible.geom_type == "GeometryCollection":
            parts = [part for part in visible.geoms if part.geom_type == target]
            visible = MultiPolygon(parts) if polygon else MultiLineString(parts)
        if visible.is_empty or (visible.area if polygon else visible.length) == 0:
            return None
    return replace(item, visible=visible)


def _axis_primitives(page, sheet, items):
    from .axes import axis_groups

    by_ref = defaultdict(list)
    for item in items:
        by_ref[item.object_paths[0]].append(item)
    paths = {element.object_path: element for element in page.elements
             if element.object_path in by_ref and isinstance(element, PathElement)}
    texts = {element.object_path: element for element in page.elements
             if element.object_path in by_ref and isinstance(element, TextElement)}
    assignments = dict(axis_groups(paths, texts, sheet))
    for refs in sorted(set(assignments.values())):
        if any(assignments.get(ref) != refs for ref in refs):
            continue
        members = tuple(item for ref in refs for item in by_ref[ref])
        labels = tuple(sorted(item.properties["text"] for item in members if item.kind == "text"))
        if labels:
            yield Primitive(
                "axis", unary_union([item.comparison_geometry for item in members]), refs,
                {"labels": labels}, layer_name=paths[next(ref for ref in refs if ref in paths)].layer_name,
                axis_members=members,
            )


def normalize_page(page: Page, kinds: frozenset[str], tolerance: float, *, ignore_colors=False,
                   join_across_layers=False, experimental_dimensions=False, geometric_dimensions=False,
                   preserve_hatch_segments=False, compare_clipped_hatches=False, classify_axes=False):
    stages = normalization_stages(
        page, kinds, tolerance, ignore_colors=ignore_colors, join_across_layers=join_across_layers,
        experimental_dimensions=experimental_dimensions, geometric_dimensions=geometric_dimensions,
        preserve_hatch_segments=preserve_hatch_segments, compare_clipped_hatches=compare_clipped_hatches,
        classify_axes=classify_axes)
    next(stages)
    return next(stages)


class StrokeCache:
    """One bounded prefix of simple strokes in the serial selection worker.

    Reuse only raw primitives. Re-evaluate clipping, visibility, joins and
    ownership even for unchanged ink after a layer transition.
    """

    def __init__(self, limit=16384):
        self.limit = limit
        self.entries = {}
        self.hits = self.misses = 0

    def accepts(self, element):
        return (not element.clip_paths and not element.tiling_pattern
                and not element.style.fill_rule and element.style.dash_array == ()
                and len(element.segments) == 2 and element.segments[0].kind == "move"
                and element.segments[1].kind == "line" and len(element.object_path) == 1
                and element.object_path[0] < self.limit)

    def read(self, page, sheet, element, kinds, tolerance):
        key = (sheet, page.user_unit, page.rotation, element, kinds, tolerance)
        ref = element.object_path
        old = self.entries.get(ref)
        if old is not None and key == old[0]:
            self.hits += 1
            return old[1]
        self.misses += 1
        items = tuple(_path_primitives(page, sheet, element, kinds, tolerance))
        self.entries[ref] = key, items
        return items


def normalization_stages(page: Page, kinds: frozenset[str], tolerance: float, *, ignore_colors=False,
                   join_across_layers=False, experimental_dimensions=False, geometric_dimensions=False,
                   preserve_hatch_segments=False, compare_clipped_hatches=False, classify_axes=False,
                   reusable=None, isolated_layer=None, contested=None, cooperative=False):
    """Yield settled legacy claims, then the full result without replay."""
    requested = kinds
    kinds = kinds | {"line", "text", "area", "hatch", "curve"}
    sheet = _sheet_transform(page)
    items = []
    warnings = []
    masks = {}
    rectangles = {}
    hatch_clips = {}
    transverse_clips = {}
    masked_strokes = set()
    frame_refs = (set(page.frame_paths) if page.frame_paths is not None
                  else {element.object_path for element in detect_frame(page)})
    deadline = monotonic() + .035
    for ordinal, element in enumerate(page.elements):
        if cooperative and ordinal % 32 == 0 and monotonic() >= deadline:
            yield None
            deadline = monotonic() + .035
        if element.object_path in frame_refs:
            continue
        if isinstance(element, PathElement):
            if not (
                ("hatch" if element.tiling_pattern is not None else "area") in kinds and element.style.fill_rule
                or element.stroked and ({"line", "curve"} & kinds)
            ):
                continue
        elif element.kind not in kinds:
            continue
        if element.clip_paths and element.clip_paths not in masks:
            masks[element.clip_paths] = _clip_mask(element.clip_paths, sheet, warnings, element.object_path)
        mask = masks.get(element.clip_paths)
        if isinstance(element, PathElement):
            if compare_clipped_hatches and mask is not None:
                masked_strokes.add(element.object_path)
            if (len(element.object_path) == 1 and element.stroked and not element.style.fill_rule
                    and mask is not None):
                # The masks dictionary retains each clip for this page.
                # Test its rectangularity once, even for thousands of strokes.
                key = id(mask)
                if key not in rectangles:
                    rectangles[key] = None
                    if mask.geom_type == "Polygon" and not mask.is_empty:
                        bounds = mask.bounds
                        x0, y0, x1, y1 = bounds
                        if max(x1-x0, y1-y0) <= 500 and mask.equals(box(*bounds)):
                            rectangles[key] = bounds
                bounds = rectangles[key]
                if bounds is not None:
                    x0, y0, x1, y1 = bounds
                    if 1 <= min(x1-x0, y1-y0) <= 35:
                        hatch_clips[element.object_path] = bounds
                    if compare_clipped_hatches:
                        transverse_clips[element.object_path] = bounds
            try:
                if reusable is not None and reusable.accepts(element):
                    raw_items = reusable.read(page, sheet, element, kinds, tolerance)
                else:
                    raw_items = _path_primitives(page, sheet, element, kinds, tolerance)
                for item in raw_items:
                    clipped = _apply_clip(replace(item, layer_name=element.layer_name), mask)
                    if clipped is not None:
                        if (compare_clipped_hatches and clipped.kind == "hatch" and element.pattern_cell
                                and "hatch" in requested):
                            clipped = replace(clipped, hatch_ink=native_ink(
                                element.pattern_cell, sheet, clipped.comparison_geometry))
                        items.append(clipped)
            except (ValueError, GEOSException) as error:
                warnings.append(f"{element.object_path}: {error}")
        elif element.kind in kinds:
            basis = None
            quad = tuple(sheet.apply(point) for point in element.quad)
            polygon = Polygon(quad)
            geometry = polygon if polygon.is_valid else polygon.convex_hull
            if isinstance(element, TextElement):
                if element.render_mode in (3, 7) or (
                    element.style.fill_rgba is not None or element.style.stroke_rgba is not None
                ) and all(
                    color is None or color[-1] == 0 for color in (
                        element.style.fill_rgba, element.style.stroke_rgba,
                    )
                ):
                    continue
                matrix = sheet.compose(element.transform)
                origin = (matrix.e, matrix.f)
                scale = hypot(matrix.a, matrix.b)
                if scale and element.font_size > 0:
                    basis = (matrix.a / scale, matrix.b / scale, element.font_size * scale)
                props = {
                    "text": element.text,
                    "font_name": element.font_name,
                    "fill_rgba": element.style.fill_rgba,
                    "render_mode": element.render_mode,
                    **_styles(element.style, element, page.user_unit * 25.4 / 72),
                }
            else:
                origin = None
                props = {"pixel_size": element.pixel_size, "pixel_digest": element.pixel_digest}
            clipped = _apply_clip(
                Primitive(element.kind, geometry, (element.object_path,), props, quad,
                          text_origin=origin, layer_name=element.layer_name, text_basis=basis),
                mask,
            )
            if clipped is not None:
                items.append(clipped)

    if ignore_colors:
        # Normalize before grouping so recolored fragments do not split an
        # otherwise unchanged line, hatch or label. Opacity still matters.
        for item in items:
            for key in ("stroke_rgba", "fill_rgba"):
                color = item.properties.get(key)
                if color is not None:
                    item.properties[key] = (0, 0, 0, color[3])

    axes = list(_axis_primitives(page, sheet, items)) if classify_axes or "axis" in requested else []
    if axes:
        axis_refs = {ref for axis in axes for ref in axis.object_paths}
        items = [item for item in items if item.object_paths[0] not in axis_refs]

    dimensions = []
    if experimental_dimensions:
        from .dimension_compare import annotation_dimensions, drawn_comparison_dimensions

        dimensions, owned = drawn_comparison_dimensions(page, sheet, items)
        dimensions.extend(annotation_dimensions(page, sheet))
        items = [item for i, item in enumerate(items) if i not in owned]

    strokes = list(_group_circles([item for item in items if item.kind in {"line", "curve"}], tolerance / 4))
    strokes = list(_group_revision_clouds(strokes))
    line_items = [item for item in strokes if item.kind == "line"]
    curved_hatches = []
    if transverse_clips:
        claimed = set()
        source_counts = Counter(ref for item in items for ref in item.object_paths)
        for members, geometry, signature in clipped_curved_hatches(
                line_items, transverse_clips, masked_strokes, set()):
            claimed.update(members)
            parts = [line_items[i] for i in members]
            counts = Counter(ref for part in parts for ref in part.object_paths)
            paths = tuple(sorted(counts))
            curved_hatches.append(Primitive(
                "hatch", geometry, paths,
                {**parts[0].properties, "hatch_pattern": signature, "dash_phase_mm": None},
                layer_name=parts[0].layer_name,
                hatch_ink=drawn_ink(parts, geometry) if "hatch" in requested else (),
                partial_object_paths=tuple(ref for ref in paths if counts[ref] != source_counts[ref]),
            ))
        line_items = [item for i, item in enumerate(line_items) if i not in claimed]
    preserved = set()
    if preserve_hatch_segments and "hatch" in requested:
        # A branch can continue individual hatch carriers into a neighboring
        # wall. Keep the proven strip's original strokes through line merging.
        preserved = {i for members, *_ in compound_diagonal_strips(line_items) for i in members}
    lines = list(_merge_lines([item for i, item in enumerate(line_items) if i not in preserved]))
    lines.extend(line_items[i] for i in sorted(preserved))
    curves = _merge_curves([item for item in strokes if item.kind == "curve"])
    result = [item for item in items if item.kind not in {"line", "curve"}] + lines + list(curves)
    grouped = set()
    if isolated_layer:
        # A carrier with no layer can consume labels and marks across
        # partitions. Its search extends at most 5 mm beyond its endpoints
        # and 3.15 mm sideways. Bound all such competitors conservatively.
        from shapely import STRtree
        unassigned = STRtree([v.geometry for v in result if v.kind == "line" and not v.layer_name
                              and v.visible is None and v.properties.get("dash_array_mm") == ()
                              and v.geometry.length >= 5 and all(len(ref) == 1 for ref in v.object_paths)])

        def independent(v):
            if v.layer_name != isolated_layer:
                return False
            geom = v.geometry
            if v.text_origin is not None:
                x, y = v.text_origin
                region = box(x-6, y-6, x+6, y+6)
            else:
                x, y, u, w = geom.bounds
                region = box(x-6, y-6, u+6, w+6)
            return not len(unassigned.query(region))

        if contested is not None and len(unassigned):
            for v in result:
                if v.layer_name == isolated_layer and not independent(v):
                    contested.update(v.object_paths)

    dimension_claims = dimension_groups(result, include_label_members=experimental_dimensions, contested=contested)
    source_counts = Counter(ref for item in result for ref in item.object_paths) if experimental_dimensions else {}
    for members, stations, labels, *details in dimension_claims:
        if isolated_layer and not all(independent(result[i]) for i in members):
            continue
        grouped.update(members)
        label_members, tick_members = details if details else ((), ())
        origin = stations[0]
        offsets = tuple((x - origin[0], y - origin[1]) for x, y in stations)
        counts = Counter(ref for i in members for ref in result[i].object_paths)
        paths = tuple(sorted(counts))
        dimensions.append(Primitive(
            "dimension", LineString(stations), paths, {"measurements": labels, "station_offsets_mm": offsets},
            vector=(("m", (stations[0],)), *(("l", (point,)) for point in stations[1:])),
            dimension_labels=tuple(unary_union([result[j].geometry for j in group]) for group in label_members)
            if len(labels) == len(stations) - 1 else (),
            dimension_ticks=tuple(result[j].geometry for j in tick_members),
            partial_object_paths=tuple(ref for ref in paths if counts[ref] < source_counts.get(ref, 0)),
        ))
    # All references in a non-experimental claim are exclusively owned.
    # The following classifiers receive the remaining primitives only.
    yield tuple(dimensions)
    if isolated_layer:
        return
    if geometric_dimensions or experimental_dimensions:
        references = Counter(ref for item in result for ref in item.object_paths)
        additional = list(geometric_dimension_groups(
            result, grouped, recover_displaced=geometric_dimensions))
        for members, stations, labels, label_members, tick_members in additional:
            grouped.update(members)
            origin = stations[0]
            offsets = tuple((x-origin[0], y-origin[1]) for x, y in stations)
            counts = Counter(ref for i in members for ref in result[i].object_paths)
            dimensions.append(Primitive(
                "dimension", LineString(stations), tuple(sorted(counts)),
                {"measurements": labels, "station_offsets_mm": offsets},
                partial_object_paths=tuple(ref for ref in counts if counts[ref] < references[ref]),
                dimension_labels=tuple(unary_union([result[j].geometry for j in group]) for group in label_members),
                dimension_ticks=tuple(unary_union([result[j].geometry for j in group]) for group in tick_members),
                dimension_members=tuple(result[i] for i in sorted(members)),
                dimension_label_refs=tuple(tuple(ref for j in group for ref in result[j].object_paths)
                                           for group in label_members),
            ))
    if requested == {"dimension"}:
        dimensions.sort(key=lambda item: (item.geometry.bounds, item.object_paths))
        yield dimensions, warnings
        return
    remaining = [item for i, item in enumerate(result) if i not in grouped]
    framed = set()
    hatches = curved_hatches
    references = Counter(ref for item in remaining for ref in item.object_paths)
    bounded = [(members, geometry, None) for members, geometry in framed_hatches(
        remaining, hatch_clips)]
    framed.update(i for members, _, _ in bounded for i in members)
    transverse = set()
    if transverse_clips:
        for members, geometry in clipped_transverse_hatches(remaining, transverse_clips, framed):
            bounded.append((members, geometry, None))
            transverse.add(members[0])
            framed.update(members)
    masonry = list(masonry_hatches(remaining, framed))
    framed.update(i for members, _, _ in masonry for i in members)
    bounded.extend(masonry)
    bounded.extend(diagonal_hatches(remaining, framed))
    for members, geometry, styles in bounded:
        framed.update(members)
        strokes = [remaining[i] for i in members]
        segments = [tuple(sorted((stroke.comparison_geometry.coords[0], stroke.comparison_geometry.coords[-1])))
                    for stroke in strokes]
        signature = framed_pattern(strokes, geometry, styles)
        counts = Counter(ref for stroke in strokes for ref in stroke.object_paths)
        paths = tuple(sorted(counts))
        vector = tuple(command for a, b in segments for command in (("m", (a,)), ("l", (b,))))
        hatches.append(Primitive(
            "hatch", geometry, paths, {**strokes[0].properties, "hatch_pattern": signature, "dash_phase_mm": None},
            vector=vector, layer_name=strokes[0].layer_name,
            hatch_ink=drawn_ink(strokes, geometry) if members[0] in transverse and "hatch" in requested else (),
            partial_object_paths=tuple(ref for ref in paths if counts[ref] != references[ref]),
        ))
    remaining = [item for i, item in enumerate(remaining) if i not in framed]
    grouped = set()
    for members, geometry, pitch, angle in chain(hatch_strips(remaining), compound_diagonal_strips(remaining)):
        grouped.update(members)
        strokes = [remaining[i] for i in members]
        counts = Counter(ref for stroke in strokes for ref in stroke.object_paths)
        paths = tuple(sorted(counts))
        vector = tuple(command for stroke in strokes for command in (
            ("m", (stroke.comparison_geometry.coords[0],)),
            ("l", (stroke.comparison_geometry.coords[-1],)),
        ))
        hatches.append(Primitive(
            "hatch", geometry, paths, {"hatch_pitch_mm": pitch, "hatch_angle_deg": angle, **strokes[0].properties},
            vector=vector, layer_name=strokes[0].layer_name,
            partial_object_paths=tuple(ref for ref in paths if counts[ref] != references[ref]),
        ))
    result = [item for i, item in enumerate(remaining) if i not in grouped and item.kind in requested]
    if "hatch" in requested:
        result.extend(hatches)
    if "dimension" in requested:
        result.extend(dimensions)
    if "axis" in requested:
        result.extend(axes)
    result = list(_join_continuous_lines(recognize_line_patterns(group_text(result)), across_layers=join_across_layers))
    result.sort(key=lambda item: (item.kind, item.comparison_geometry.bounds, item.object_paths))
    yield result, warnings
