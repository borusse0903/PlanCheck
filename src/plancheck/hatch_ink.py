"""Conservative vector evidence for mixed native and drawn hatch comparisons."""

from collections import defaultdict
from math import ceil, floor, hypot, isfinite
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

from .model import Affine

_PRECISION = .002
_TILE_LIMIT = 4096
_CAPS = ("flat", "round", "square")
_JOINS = ("mitre", "round", "bevel")


def native_ink(cell, sheet, face):
    bounds, matrix, xstep, ystep, strokes = cell
    if len(bounds) != 4 or len(matrix) != 6 or not all(map(isfinite, (*bounds, *matrix, xstep, ystep))):
        return ()
    x0, y0, x1, y1 = bounds
    if not (0 < x1 - x0 <= xstep and 0 < y1 - y0 <= ystep):
        return ()
    transform = sheet.compose(Affine(*matrix))
    a, b, c, d = transform.a, transform.b, transform.c, transform.d
    scale = hypot(a, b)
    if not scale or abs(scale - hypot(c, d)) > 1e-8 or abs(a*c + b*d) > 1e-8:
        return ()
    u0, v0, u1, v1 = transform.inverse().bounds(face.bounds)
    limits = ((u0 - x1) / xstep, (u1 - x0) / xstep,
              (v0 - y1) / ystep, (v1 - y0) / ystep)
    if not all(map(isfinite, limits)):
        return ()
    left, right, bottom, top = limits
    columns = range(ceil(left), floor(right) + 1)
    rows = range(ceil(bottom), floor(top) + 1)
    if (columns.stop - columns.start) * (rows.stop - rows.start) * sum(
            len(points) - 1 for points, *_ in strokes) > _TILE_LIMIT:
        return ()
    ink = defaultdict(list)
    tile = box(*bounds)
    for points, width, cap, join in strokes:
        if not isfinite(width) or not all(isfinite(x) and isfinite(y) for x, y in points):
            return ()
        if not tile.covers(LineString(points)):
            return ()
        key = round(width * scale, 4), cap
        for col in columns:
            for row in rows:
                line = LineString([transform.apply((x + col*xstep, y + row*ystep)) for x, y in points])
                if line.length <= _PRECISION:
                    return ()
                aperture = Polygon([transform.apply((x + col*xstep, y + row*ystep))
                                    for x, y in tile.exterior.coords])
                visible = line.buffer(width * scale / 2, cap_style=_CAPS[cap],
                                      join_style=_JOINS[join], mitre_limit=10).intersection(aperture).intersection(face)
                if visible.area > 0:
                    ink[key].append(visible)
    return tuple((key, unary_union(parts)) for key, parts in sorted(ink.items()))


def drawn_ink(strokes, face):
    ink = defaultdict(list)
    for stroke in strokes:
        props = stroke.properties
        color = props.get("stroke_rgba")
        width = props.get("stroke_width_mm")
        cap = props.get("line_cap") or 0
        if not color or color[-1] != 255 or not width or props.get("dash_array_mm") != ():
            return ()
        if stroke.geometry.length <= _PRECISION or cap not in (0, 1, 2):
            return ()
        visible = stroke.geometry.buffer(width / 2, cap_style=_CAPS[cap]).intersection(face)
        ink[round(width, 4), cap].append(visible)
    return tuple((key, unary_union(parts)) for key, parts in sorted(ink.items()))


def same_mixed_hatch_ink(old, new, *, changed_extent=False):
    if ("tiling_pattern" in old.properties) == ("tiling_pattern" in new.properties):
        return False
    if not old.hatch_ink or not new.hatch_ink:
        return False
    old_face, new_face = old.comparison_geometry, new.comparison_geometry
    same_face = old_face.equals_exact(new_face, _PRECISION, normalize=True) or old_face.equals(new_face)
    common = None
    if not same_face:
        if not changed_extent:
            return False
        common = old_face.intersection(new_face)
        if common.area <= 0:
            return False
    if tuple(key for key, _ in old.hatch_ink) != tuple(key for key, _ in new.hatch_ink):
        return False
    for (_, a), (_, b) in zip(old.hatch_ink, new.hatch_ink):
        if common is not None:
            a, b = a.intersection(common), b.intersection(common)
        if (min(a.area, b.area) <= _PRECISION ** 2
                or abs(a.area - b.area) > _PRECISION * max(a.length, b.length)
                or not a.buffer(_PRECISION).covers(b) or not b.buffer(_PRECISION).covers(a)):
            return False
    return True
