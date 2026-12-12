"""Opt-in ownership and comparison for dimension chains."""

from collections import defaultdict
from bisect import bisect_left
from math import dist

from shapely.affinity import translate
from shapely.geometry import LineString
from shapely.ops import unary_union

from .dimensions import _NUMBER
from .normalize import Primitive


def annotation_dimensions(page, sheet):
    for annotation in page.dimension_annotations:
        start, end = sorted(map(sheet.apply, annotation.endpoints))
        value = annotation.contents.strip()
        yield Primitive("dimension", LineString((start, end)), (), {
            "annotation": True,
            "annotation_contents": annotation.contents,
            "measurements": (value.replace(",", "."),) if _NUMBER.fullmatch(value) else (),
            "station_offsets_mm": ((0., 0.), (end[0]-start[0], end[1]-start[1])),
        })


def drawn_comparison_dimensions(page, sheet, items):
    from .gui.dimension_picking import drawn_dimensions

    by_reference = defaultdict(list)
    for i, item in enumerate(items):
        by_reference[item.object_paths[0]].append(i)
    dimensions, owned = [], set()
    for group in drawn_dimensions(page, sheet):
        ink = defaultdict(list)
        for mark in group.segments:
            ink[mark.ref].append(LineString((mark.start, mark.end)))
        claimed = {}
        for ref, segments in ink.items():
            coverage = unary_union(segments).buffer(.003)
            claimed[ref] = [i for i in by_reference.get(ref, ()) if items[i].kind == "line"
                            and items[i].visible is None and coverage.covers(items[i].geometry)]
        if any(not any(LineString((mark.start, mark.end)).buffer(.003).covers(items[i].geometry)
                       for i in claimed.get(mark.ref, ())) for mark in group.baselines):
            continue
        refs = tuple(sorted(ref for ref, members in claimed.items() if members))
        anchor = group.baselines[0].start
        ux, uy = group.axis
        origin = anchor[0] * ux + anchor[1] * uy
        stations = tuple((anchor[0] + (s - origin) * ux, anchor[1] + (s - origin) * uy)
                         for s in group.stations)
        if any(b <= a for a, b in zip(group.stations, group.stations[1:])):
            continue
        offsets = tuple((x - stations[0][0], y - stations[0][1]) for x, y in stations)
        dimensions.append(Primitive(
            "dimension", LineString(stations), refs,
            {"measurements": (), "station_offsets_mm": offsets},
            dimension_glyphs=tuple(
                unary_union([LineString((mark.start, mark.end)) for mark in label if claimed.get(mark.ref)])
                for label in group.labels
            ),
            dimension_ticks=tuple(
                unary_union([LineString((mark.start, mark.end)) for at, mark in group.ticks
                             if abs(at-station) <= .16 and claimed.get(mark.ref)])
                for station in group.stations
            ),
            partial_object_paths=tuple(ref for ref in refs if claimed[ref] != by_reference[ref]),
        ))
        owned.update(i for members in claimed.values() for i in members)
    return dimensions, owned


def _projection(old, new, tolerance, move_limit):
    a, *_, b = old.geometry.coords
    c, *_, d = new.geometry.coords
    length = dist(a, b)
    ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length

    def along(p):
        return (p[0] - a[0]) * ux + (p[1] - a[1]) * uy

    def across(p):
        return (p[1] - a[1]) * ux - (p[0] - a[0]) * uy

    start, end = along(c), along(d)
    if (end <= start or abs(across(c) - across(d)) > tolerance
            or max(abs(across(c)), abs(across(d))) > move_limit
            or min(abs(start), abs(end-length)) > tolerance
            or min(length, end) - max(0, start) < .5 * max(length, end-start)):
        return None
    old_stations = tuple(map(along, old.geometry.coords))
    new_stations = tuple(map(along, new.geometry.coords))
    if min(len(old_stations), len(new_stations)) > 2:
        aligned = 0
        for station in old_stations:
            index = bisect_left(new_stations, station - tolerance)
            aligned += index < len(new_stations) and new_stations[index] <= station + tolerance
        if aligned < max(2, min(len(old_stations), len(new_stations)) / 2):
            return None
    return old_stations, new_stations


def dimension_pairs(before, after, tolerance, move_limit):
    candidates = defaultdict(list)
    for i, old in before.items():
        for j, new in after.items():
            if (bool(old.dimension_labels) != bool(new.dimension_labels)
                    or old.properties.get("annotation") != new.properties.get("annotation")):
                continue
            projection = _projection(old, new, tolerance, move_limit)
            if projection is not None:
                candidates[i].append((j, projection))

    used = set()
    for stage in ("stationary", "parallel", "unique"):
        forward, backward = defaultdict(list), defaultdict(list)
        for i, matches in candidates.items():
            for j, projection in matches:
                if j in used:
                    continue
                old, new = before[i], after[j]
                distance = old.geometry.distance(new.geometry)
                if stage == "stationary" and old.geometry.hausdorff_distance(new.geometry) > .002:
                    continue
                forward[i].append((distance, j, projection))
                backward[j].append((distance, i))
        pairs = []
        for i, matches in forward.items():
            matches.sort()
            distance, j, projection = matches[0]
            reverse = sorted(backward[j])
            if reverse[0][1] != i:
                continue
            if stage == "parallel":
                a, b = projection
                values = before[i].properties["measurements"]
                if (not values or any(value is None for value in values)
                        or values != after[j].properties["measurements"]
                        or len(a) != len(b) or any(abs(u-v) > tolerance for u, v in zip(a, b))):
                    continue
                if any(len(side) > 1 and side[1][0] - distance <= tolerance for side in (matches, reverse)):
                    continue
            elif len(matches) != 1 or len(reverse) != 1:
                continue
            pairs.append((i, j, projection))
        for i, j, projection in pairs:
            del candidates[i]
            used.add(j)
            yield i, j, projection


def dimension_delta(old, new, positions, tolerance):
    """Return local ink regions in each revision's own sheet coordinates."""
    a, b = positions
    old_values = old.properties["measurements"]
    new_values = new.properties["measurements"]

    def regions(item, other, stations, other_stations, values, other_values):
        points = list(item.geometry.coords)
        start, end = stations[0], stations[-1]
        other_start, other_end = other_stations[0], other_stations[-1]
        parts = []

        def segment(lo, hi):
            axis = LineString((points[0], points[-1]))
            p, q = (axis.interpolate((s-start)/(end-start), normalized=True) for s in (lo, hi))
            parts.append(LineString((p, q)).buffer(.15, cap_style="flat"))

        if other_start - start > tolerance:
            segment(start, other_start)
        if end - other_end > tolerance:
            segment(other_end, end)

        def corresponding_interval(index):
            lo, hi = stations[index:index + 2]
            matches = [j for j, (left, right) in enumerate(zip(other_stations, other_stations[1:]))
                       if abs(lo-left) <= tolerance and abs(hi-right) <= tolerance]
            if not matches and len(stations) == len(other_stations):
                matches = [index]
            return matches[0] if len(matches) == 1 else None

        for index, station in enumerate(stations[1:-1], 1):
            if any(abs(station - s) <= tolerance for s in other_stations):
                continue
            if len(stations) == len(other_stations) and start < other_stations[index] < end:
                segment(*sorted((station, other_stations[index])))
            elif item.dimension_ticks:
                parts.append(item.dimension_ticks[index].buffer(.15, cap_style="flat"))
        if item.dimension_labels and len(other_values) == len(other_stations) - 1:
            for index, value in enumerate(values):
                if value is None:
                    continue
                counterpart = corresponding_interval(index)
                if counterpart is None or (other_values[counterpart] is not None
                                            and value != other_values[counterpart]):
                    parts.append(item.dimension_labels[index].boundary.buffer(.13))
        for index, label in enumerate(item.dimension_glyphs):
            if label.is_empty:
                continue
            match = corresponding_interval(index)
            if match is None:
                parts.append(label.buffer(.13))
                continue
            if not other.dimension_glyphs or other.dimension_glyphs[match].is_empty:
                continue
            counterpart = other.dimension_glyphs[match]
            p, q = label.centroid, counterpart.centroid
            aligned = translate(counterpart, p.x - q.x, p.y - q.y)
            if label.hausdorff_distance(aligned) > .10:
                parts.append(label.buffer(.13))
        return unary_union(parts).wkt if parts else ""

    return (regions(old, new, a, b, old_values, new_values),
            regions(new, old, b, a, new_values, old_values))
