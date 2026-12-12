"""Recognize CAD dimensions drawn as small, compound stroke objects."""

from collections import defaultdict
from dataclasses import dataclass, replace
from itertools import combinations
from math import dist, hypot

from shapely.geometry import LineString

from ..model import PathElement
from ..normalize import _subpaths
from .pattern_picking import Ink, _straight_ink, _unit


@dataclass(frozen=True)
class _Module:
    axis: tuple
    baseline: Ink
    stations: tuple
    supports: tuple
    ticks: tuple
    label: tuple = ()
    split: tuple = ()
    leader: float | None = None
    leader_ink: tuple = ()


@dataclass(frozen=True)
class DrawnDimension:
    segments: tuple
    baselines: tuple
    stations: tuple
    labels: tuple
    axis: tuple
    supports: tuple
    leaders: tuple
    ticks: tuple


def _dot(point, axis):
    return point[0] * axis[0] + point[1] * axis[1]


def _modules(element, sheet):
    if len(element.segments) < 6:
        return
    ink = tuple(_straight_ink(element, sheet))
    if not 3 <= len(ink) <= 24:
        return
    continuous = [module for baseline in ink for module in _module_on_axis(ink, baseline)]
    if continuous:
        yield from continuous
        return
    if len(ink) < 4:
        return
    # Very short sections can use two outward stubs. The same PDF path
    # can also carry end marks from neighboring sections.
    stubs = [mark for mark in ink if 0 < dist(mark.start, mark.end) <= 4]
    for first, second in combinations(stubs, 2):
        axis = _unit(first)
        if axis is None:
            continue
        normal = (-axis[1], axis[0])
        first_span, second_span = sorted(
            (sorted((mark.start, mark.end), key=lambda point: _dot(point, axis)) for mark in (first, second)),
            key=lambda span: _dot(span[0], axis),
        )
        a, b = first_span
        c, d = second_span
        levels = [_dot(point, normal) for point in (a, b, c, d)]
        if max(levels) - min(levels) > .05 or not .25 <= _dot(c, axis) - _dot(b, axis) <= 4:
            continue
        virtual = Ink(element.object_path, a, d)
        for module in _module_on_axis(ink, virtual):
            if all(abs(at - _dot(end, axis)) <= .10 for at, end in zip(module.stations, (b, c))):
                yield replace(module, split=(first, second))


def _module_on_axis(ink, baseline):
    axis = _unit(baseline)
    if axis is None or hypot(*(a - b for a, b in zip(baseline.start, baseline.end))) < .6:
        return
    normal = (-axis[1], axis[0])
    lo, hi = sorted((_dot(baseline.start, axis), _dot(baseline.end, axis)))
    level = _dot(baseline.start, normal)
    supports, ticks = [], []
    for mark in ink:
        if mark == baseline:
            continue
        a, b = _dot(mark.start, normal) - level, _dot(mark.end, normal) - level
        if abs(a - b) < .35 or min(a, b) > .035 or max(a, b) < -.035:
            continue
        start = _dot(mark.start, axis)
        run = _dot(mark.end, axis) - start
        at = start - a * run / (b - a)
        if not lo - .1 <= at <= hi + .1:
            continue
        if abs(run) <= .075:
            supports.append((at, mark))
        elif .38 <= abs(run / (b - a)) <= 2.5 and hypot(run, b-a) <= 7:
            ticks.append((at, mark))
    supports.sort(key=lambda entry: entry[0])
    if len(supports) != 2 or supports[1][0] - supports[0][0] < .35:
        return
    stations = tuple(at for at, _ in supports)
    if max(stations[0] - lo, hi - stations[-1]) > 3:
        return
    found = tuple((at, mark) for at, mark in ticks if min(abs(at-pos) for pos in stations) <= .16)
    yield _Module(axis, baseline, stations, tuple(m for _, m in supports), found)


def _label_ink(elements, module, sheet, *, detailed_labels=False, leader_tip=None):
    if not elements or (not detailed_labels and len(elements) > 40):
        return ()
    normal = (-module.axis[1], module.axis[0])
    lo, hi = module.stations
    level = _dot(module.baseline.start if leader_tip is None else leader_tip, normal)
    if leader_tip is not None:
        lo = hi = _dot(leader_tip, module.axis)
    ink = []
    level_min = level_max = None
    along_min = along_max = None
    for element in elements[:40]:
        if (not isinstance(element, PathElement) or not element.stroked or element.style.fill_rule
                or element.clip_paths):
            break
        candidate = [Ink(element.object_path, a, b)
                     for pieces in _subpaths(sheet, element, .02, True)
                     for part in pieces for a, b in zip(part.points, part.points[1:])]
        if not candidate:
            break
        points = [p for mark in candidate for p in (mark.start, mark.end)]
        along = [_dot(point, module.axis) for point in points]
        across = [_dot(point, normal) - level for point in points]
        if along_min is not None:
            along.extend((along_min, along_max))
            across.extend((level_min, level_max))
        x0, x1, y0, y1 = min(along), max(along), min(across), max(across)
        if (x1 - x0 > 17 or x0 < lo - 9 or x1 > hi + 9 or y1 - y0 > 5
                or max(abs(y0), abs(y1)) > 6 or (leader_tip is None and y0 < -.18 < .18 < y1)):
            break
        ink.extend(candidate)
        along_min, along_max, level_min, level_max = x0, x1, y0, y1
    return tuple(ink) if len(ink) >= 3 and level_max - level_min >= .65 else ()


def _with_label(module, elements, sheet, *, detailed_labels):
    if elements and isinstance(elements[0], PathElement):
        element = elements[0]
        if element.stroked and not element.style.fill_rule and len(element.segments) == 3:
            parts = list(_subpaths(sheet, element, .02, False))
            if len(parts) == 1 and len(parts[0]) == 2 and all(part.kind == "line" for part in parts[0]):
                arrow = tuple(Ink(element.object_path, *part.points) for part in parts[0])
                normal = (-module.axis[1], module.axis[0])
                level = _dot(module.baseline.start, normal)
                ends = (arrow[0].start, arrow[-1].end)
                anchor, tip = sorted(ends, key=lambda p: abs(_dot(p, normal) - level))
                at = _dot(anchor, module.axis)
                lo, hi = module.stations
                if (lo - .08 <= at <= hi + .08 and abs(_dot(anchor, normal) - level) <= .12
                        and abs(_dot(tip, normal) - level) >= .65):
                    label = _label_ink(elements[1:], module, sheet, detailed_labels=detailed_labels,
                                       leader_tip=tip if detailed_labels else None)
                    if label:
                        landing = min(arrow, key=lambda mark: min(dist(tip, mark.start), dist(tip, mark.end)))
                        reference = LineString((landing.start, landing.end))
                        gap = (min(reference.distance(LineString((mark.start, mark.end))) for mark in label)
                               if detailed_labels else
                               min(dist(tip, p) for mark in label for p in (mark.start, mark.end)))
                        if gap <= 1.4:
                            return replace(module, label=label, leader=at, leader_ink=arrow)
    return replace(module, label=_label_ink(elements, module, sheet, detailed_labels=detailed_labels))


def _nearby_tick(station, level, axis, marks):
    normal = (-axis[1], axis[0])
    for mark in marks:
        start, end = (_dot(pt, axis) - station for pt in (mark.start, mark.end))
        if min(start, end) > 0 or max(start, end) < 0:
            continue
        a, b = (_dot(pt, normal) - level for pt in (mark.start, mark.end))
        if min(a, b) > 0 or max(a, b) < 0 or abs(b-a) < .35:
            continue
        if not .38 <= abs((end-start)/(b-a)) <= 2.5 or hypot(end-start, b-a) > 7:
            continue
        if abs(start - a*(end-start)/(b-a)) <= .16:
            return mark
    return None


def _tick_style(element):
    return (element.object_path[:-1], element.layer_name,
            element.style.stroke_rgba, element.style.stroke_width)


def _tick_pair(module, pair):
    axis = module.axis
    level = _dot(module.baseline.start, (-axis[1], axis[0]))
    start, end = module.stations
    first = _nearby_tick(start, level, axis, pair)
    last = _nearby_tick(end, level, axis, pair)
    if first is not None and last is not None and first != last:
        return first, last
    return None


def _with_detached_ticks(module, pairs):
    matches = {match for pair in pairs if (match := _tick_pair(module, pair)) is not None}
    if len(matches) != 1:
        return module
    pair, = matches
    missing = tuple((station, mark) for station, mark in zip(module.stations, pair)
                    if not any(abs(at - station) <= .16 for at, _ in module.ticks))
    return replace(module, ticks=(*module.ticks, *missing))


def drawn_dimensions(page, sheet, *, detailed_labels=False):
    """Combine co-linear intervals only at their measured endpoint stations."""
    modules = []
    structural_ink = defaultdict(list)
    detached = defaultdict(list)
    module_styles = {}
    last = None
    elements = []
    for element in page.elements:
        usable = (
            isinstance(element, PathElement) and element.stroked and not element.style.fill_rule
            and element.style.dash_array == () and not element.clip_paths
        )
        if usable and len(element.segments) == 4:
            pair = tuple(_straight_ink(element, sheet))
            if len(pair) == 2:
                style = _tick_style(element)
                detached[style].append(pair)
                if last is not None and style == module_styles[last[1].baseline.ref] and _tick_pair(last[1], pair):
                    # A detached tick path can precede the outlined number.
                    continue
        candidates = tuple(_modules(element, sheet)) if usable else ()
        if candidates:
            if last is not None:
                bucket, module = last
                modules.append((bucket, _with_label(module, elements, sheet, detailed_labels=detailed_labels)))
            last = None
            if len(candidates) == 1:
                module, = candidates
                module_styles[module.baseline.ref] = _tick_style(element)
                structural_ink[element.layer_name].extend(_straight_ink(element, sheet))
                along = tuple(round(v, 3) for v in module.axis)
                level = _dot(module.baseline.start, (-module.axis[1], module.axis[0]))
                last = ((module.baseline.ref[:-1], element.layer_name, along, round(level / .06)), module)
            elements = []
        elif last is not None and len(elements) <= 40:
            elements.append(element)
    if last is not None:
        bucket, module = last
        modules.append((bucket, _with_label(module, elements, sheet, detailed_labels=detailed_labels)))

    rows = defaultdict(list)
    for bucket, module in modules:
        if len({at for at, _ in module.ticks}) < 2:
            module = _with_detached_ticks(module, detached[module_styles[module.baseline.ref]])
        rows[bucket].append(module)
    groups = []
    for (parent, layer, direction, _), row in rows.items():
        clusters = []
        for module in sorted(row, key=lambda member: member.stations):
            if clusters and abs(clusters[-1][-1].stations[1] - module.stations[0]) <= .10:
                clusters[-1].append(module)
            elif (clusters and module.split and abs(clusters[-1][-1].stations[1] - module.stations[1]) <= .10
                  and clusters[-1][-1].stations[0] < module.stations[0]):
                previous = clusters[-1][-1]
                clusters[-1][-1] = replace(previous, stations=(previous.stations[0], module.stations[0]))
                clusters[-1].append(module)
            else:
                clusters.append([module])
        for cluster in clusters:
            if not any(module.label for module in cluster):
                continue
            ticks = tuple(tick for module in cluster for tick in module.ticks)
            stations = (cluster[0].stations[0], *(module.stations[1] for module in cluster))
            axis = cluster[0].axis
            level = _dot(cluster[0].baseline.start, (-axis[1], axis[0]))
            missing = [(station, _nearby_tick(station, level, axis, structural_ink[layer])) for station in stations
                       if not any(abs(at-station) <= .16 for at, _ in ticks)]
            if any(mark is None for _, mark in missing):
                continue
            labels = tuple(module.label for module in cluster)
            groups.append(((parent, layer, direction), DrawnDimension(
                tuple(dict.fromkeys([
                    *(mark for _, mark in missing), *(mark for module in cluster for mark in
                                (*(module.split or (module.baseline,)), *module.supports,
                                 *(m for _, m in module.ticks), *module.leader_ink, *module.label)),
                ])),
                tuple(module.baseline for module in cluster), stations, labels, axis,
                tuple(mark for module in cluster for mark in module.supports),
                tuple(module.leader for module in cluster),
                (*ticks, *missing),
            )))

    supports_by_style = defaultdict(lambda: defaultdict(list))
    for key, group in groups:
        for mark in group.supports:
            for endpoint in (mark.start, mark.end):
                cell = tuple(round(v / .05) for v in endpoint)
                supports_by_style[key][cell].append(mark)
    for key, group in groups:
        shared = []
        for mark in group.supports:
            for endpoint in (mark.start, mark.end):
                cell = tuple(round(v / .05) for v in endpoint)
                for other in supports_by_style[key][cell]:
                    if other != mark and any(hypot(*(a-b for a,b in zip(pt, endpoint))) <= .06
                                             for pt in (other.start, other.end)):
                        shared.append(other)
        yield replace(group, segments=tuple(dict.fromkeys((*group.segments, *shared))))
