"""Additional dimension chains supported by stations and nearby PDF text."""

from bisect import bisect_right
from collections import Counter, defaultdict
from math import dist, hypot
import re
from statistics import median

from shapely import length as lengths
from shapely.geometry import LineString, Point
from shapely.strtree import STRtree

from .dimensions import _NUMBER, _label_groups
from .gui.dimension_values import LabelEvidence, check_measurements, match_displaced_pdf_labels


def _frame(carrier):
    a, b = carrier.coords
    dominant = int(abs(b[1] - a[1]) > abs(b[0] - a[0]))
    if a[dominant] > b[dominant]:
        a, b = b, a
    length = hypot(b[0] - a[0], b[1] - a[1])
    ux, uy = (b[0] - a[0]) / length, (b[1] - a[1]) / length

    def project(p):
        x, y = p[0] - a[0], p[1] - a[1]
        return x * ux + y * uy, y * ux - x * uy

    def point(distance):
        return a[0] + distance * ux, a[1] + distance * uy

    return length, project, point


def _end_marks(carrier, length, project, items, lines, index, excluded):
    diagonals, supports = [], []
    for pos in index.query(carrier, predicate="dwithin", distance=.12):
        i = lines[pos]
        if i in excluded:
            continue
        (a, u), (b, v) = map(project, items[i].geometry.coords)
        if u > v:
            a, b, u, v = b, a, v, u
        if v-u < .23 or u > .09 or v < -.09:
            continue
        slope = (b-a)/(v-u)
        where = a - u*slope
        if not -.2 <= where <= length+.2:
            continue
        if abs(slope) <= .075:
            supports.append((where, i, max(abs(u), abs(v))))
        elif .38 <= abs(slope) <= 2.5 and hypot(b-a, v-u) <= 6:
            diagonals.append((where, i, u, v, slope))

    candidates = []
    clusters = []
    for mark in sorted(diagonals):
        if not clusters or mark[0]-clusters[-1][0][0] > .16:
            clusters.append([])
        clusters[-1].append(mark)
    for cluster in clusters:
        where = median(mark[0] for mark in cluster)
        signs = {mark[4] > 0 for mark in cluster}
        lower = min(mark[2] for mark in cluster)
        upper = max(mark[3] for mark in cluster)
        if len(signs) != 1 or lower > -.16 or upper < .16 or upper-lower < .65:
            continue
        extensions = tuple((i, reach) for at, i, reach in supports if abs(at-where) <= .16)
        candidates.append((where, tuple(mark[1] for mark in cluster), extensions, upper-lower, signs.pop()))
    if not candidates:
        return []
    span = median(mark[3] for mark in candidates)
    slopes = Counter(mark[4] for mark in candidates)
    stations = []
    for where, ticks, extensions, extent, positive in candidates:
        if not .48 * span <= extent <= 1.65 * span or slopes[positive]*2 < len(candidates):
            continue
        # A long crossing stroke can support the station and still
        # belong to neighbouring plan geometry.
        local = tuple(i for i, reach in extensions if reach <= 2 * span)
        stations.append((where, ticks, local, bool(extensions)))
    return stations


def _leader_anchors(carrier, project, stations, items, short, mark_index):
    anchors = []
    for pos in mark_index.query(carrier, predicate="dwithin", distance=.10):
        i = short[pos]
        a, b = sorted(map(project, items[i].geometry.coords), key=lambda p: abs(p[1]))
        if (abs(a[1]) <= .10 and abs(b[1]) >= .75 and abs(b[0]-a[0]) >= .65
                and stations[0] < a[0] < stations[-1]
                and all(abs(a[0]-station) > .28 for station in stations)):
            anchors.append((a[0], b, i))
    return anchors


def _candidate_labels(carrier, project, stations, items, texts, index, excluded, leaders, recover_displaced):
    rows = defaultdict(list)
    heights = {}
    for position in index.query(carrier, predicate="dwithin", distance=3.35):
        j = texts[position]
        if j in excluded:
            continue
        item = items[j]
        plane = tuple(map(project, item.quad))
        a, b = plane[:2]
        if abs(b[1]-a[1]) > .12 + .14*abs(b[0]-a[0]) or abs(b[0]-a[0]) <= .03:
            continue
        lo, hi = min(p[0] for p in plane), max(p[0] for p in plane)
        _, level = project(item.text_origin)
        center_level = sum(p[1] for p in plane) / 4
        if not .25 <= abs(center_level) <= 4.5:
            continue
        heights[j] = max(p[1] for p in plane) - min(p[1] for p in plane)
        rows[center_level > 0].append((lo, hi, level, j, b[0] > a[0]))

    groups_by_row = []
    crowded_rows = []
    for runs in rows.values():
        values = {run[3]: items[run[3]].properties["text"].strip() for run in runs}
        claims = defaultdict(list)
        aligned_numbers = defaultdict(list)
        for group in _label_groups(runs, values, heights.__getitem__):
            center = (group[0][0] + group[-1][1]) / 2
            level = median(run[2] for run in group)
            hints = [(anchor, ref) for anchor, (x, y), ref in leaders
                     if group[0][0]-.55 <= x <= group[-1][1]+.55 and abs(y-level) <= .55]
            where, leader = hints[0] if len(hints) == 1 else (center, None)
            ordered = group if group[0][4] else reversed(group)
            value = "".join(values[run[3]] for run in ordered)
            if recover_displaced and not hints and _NUMBER.fullmatch(value):
                aligned_numbers[round(level / .18)].append(
                    (value.replace(",", "."), tuple(run[3] for run in group), center, None))
            section = bisect_right(stations, where)-1
            if not 0 <= section < len(stations)-1:
                continue
            lo, hi = stations[section:section+2]
            # Keep midpoint-close labels. A displaced number without a
            # unique positional anchor remains an unclaimed text object.
            if min(where-lo, hi-where) < min(.16, .08*(hi-lo)) or len(hints) > 1:
                continue
            if _NUMBER.fullmatch(value):
                offset = abs(where-(lo+hi)/2)/(hi-lo) if leader is None else -.2
                claims[section].append((offset, value.replace(",", "."), tuple(run[3] for run in group), where, leader))
        groups_by_row.append({i: candidates[0] for i, candidates in claims.items() if len(candidates) == 1})
        crowded_rows.extend(aligned_numbers.values())
    chosen, ambiguous = {}, {}
    section_ids = set().union(*(row.keys() for row in groups_by_row))
    for i in section_ids:
        options = sorted(row[i] for row in groups_by_row if i in row)
        if len(options) == 1 or options[1][0]-options[0][0] >= .12:
            chosen[i] = options[0][1:]
        else:
            ambiguous[i] = options
    if ambiguous and len(chosen) >= 3:
        anchors = [LabelEvidence(value, center=center, section_hint=i, source_pdf_text=True)
                   for i, (value, _, center, _) in chosen.items()]
        for i, options in ambiguous.items():
            passing = []
            for _, value, refs, center, leader in options:
                evidence = LabelEvidence(value, center=center, section_hint=i, source_pdf_text=True)
                result = check_measurements(stations, [*anchors, evidence])[-1]
                if result.status == "confirmed" and result.section == i:
                    passing.append((value, refs, center, leader))
            if len(passing) == 1:
                chosen[i] = passing[0]
    if recover_displaced and len(chosen) < max(1, (len(stations) + 1) // 3):
        recovered = []
        for row in crowded_rows:
            evidence = [LabelEvidence(value, center=center, source_pdf_text=True)
                        for value, _, center, _ in row]
            matches = match_displaced_pdf_labels(stations, evidence)
            minimum = max(4, len(stations) // 2)
            if len(matches) >= minimum and all(matches.get(i) is not None
                    and row[matches[i]][1] == refs for i, (_, refs, _, _) in chosen.items()):
                recovered.append({i: row[j] for i, j in matches.items()})
        if len(recovered) == 1:
            chosen = recovered[0]
    return {i: (value, refs, leader) for i, (value, refs, _, leader) in chosen.items()}


def _join_fragments(claims):
    start_index = STRtree([Point(group[2][0]) for group in claims])
    following, incoming = defaultdict(list), defaultdict(list)
    for i, (_, _, points, _, _, marks, _) in enumerate(claims):
        baseline = LineString((points[0], points[-1]))
        for j in start_index.query(Point(points[-1]), predicate="dwithin", distance=.12):
            _, _, next_points, _, _, next_marks, _ = claims[j]
            if not set(marks[-1]).intersection(next_marks[0]):
                continue
            a, b = points[0], points[-1]
            c, d = next_points[0], next_points[-1]
            dot = ((b[0]-a[0])*(d[0]-c[0])+(b[1]-a[1])*(d[1]-c[1]))
            if dot < .99998 * baseline.length * dist(c, d):
                continue
            following[i].append(j)
            incoming[j].append(i)
    links = {i: targets[0] for i, targets in following.items()
             if len(targets) == 1 and len(incoming[targets[0]]) == 1}
    destinations = set(links.values())
    visited = set()
    for i, claim in enumerate(claims):
        if i in destinations:
            continue
        carrier, members, points, values, labels, marks, supports = claim
        carriers = {carrier}
        visited.add(i)
        while i in links and links[i] not in visited:
            i = links[i]
            visited.add(i)
            carrier, more, additional, numbers, refs, ticks, helpers = claims[i]
            carriers.add(carrier)
            members |= more
            points += additional[1:]
            values += numbers
            labels += refs
            marks = (*marks[:-1], tuple(sorted(set(marks[-1]) | set(ticks[0]))), *ticks[1:])
            supports |= helpers
        yield carriers, members, points, values, labels, marks, supports


def geometric_dimension_groups(items, reserved, *, recover_displaced=False):
    """Recognize separate rows and yield only geometrically owned pieces."""
    lines = [i for i, item in enumerate(items) if item.kind == "line" and item.visible is None
             and item.properties.get("dash_array_mm") == ()]
    sizes = lengths([items[i].geometry for i in lines]).tolist()
    short = [i for i, size in zip(lines, sizes) if .23 <= size <= 18]
    texts = [i for i, item in enumerate(items) if item.kind == "text" and item.text_origin is not None
             and item.visible is None and item.properties.get("render_mode") in (0, 1, 2)
             and re.fullmatch(r"[\d.,+<>≤≥\s\-mc]+", item.properties["text"].strip())]
    if not texts:
        return
    mark_index = STRtree([items[i].geometry for i in short])
    text_index = STRtree([Point(items[i].text_origin) for i in texts])
    claims = []
    for i, size in zip(lines, sizes):
        if i in reserved:
            continue
        carrier = items[i].geometry
        if size < 5 or not len(text_index.query(carrier, predicate="dwithin", distance=3.35)):
            continue
        length, project, point = _frame(carrier)
        stations = _end_marks(carrier, length, project, items, short, mark_index, {i})
        if len(stations) < 2:
            continue
        if stations[0][0] > 2.5 or length-stations[-1][0] > 2.5:
            continue
        offsets = tuple(at for at, *_ in stations)
        leaders = _leader_anchors(carrier, project, offsets, items, short, mark_index)
        labels = _candidate_labels(carrier, project, offsets, items, texts, text_index, reserved, leaders, recover_displaced)
        supported = sum(support for *_, support in stations)
        minimum = max(1, (len(stations)-1+2)//3)
        if len(labels) < minimum or (supported < 2 and len(labels) < len(stations)-1):
            continue
        members = {i, *(mark for _, marks, _, _ in stations for mark in marks)}
        supports = {refs[0] for _, _, refs, _ in stations if len(refs) == 1}
        label_members = tuple(labels.get(j, (None, (), None))[1] for j in range(len(stations)-1))
        values = tuple(labels.get(j, (None, (), None))[0] for j in range(len(stations)-1))
        members.update(ref for group in label_members for ref in group)
        claims.append((i, members, tuple(map(point, offsets)), values, label_members,
                       tuple(marks for _, marks, _, _ in stations), supports))

    claims = list(_join_fragments(claims))
    ownership = Counter(ref for _, members, *_ in claims for ref in members)
    for carriers, members, points, values, labels, marks, supports in claims:
        if any(ownership[carrier] != 1 for carrier in carriers):
            continue
        safe = {ref for ref in members if ownership[ref] == 1 and ref not in reserved}
        safe.update(ref for ref in supports if not ownership[ref] and ref not in reserved)
        label_members = tuple(group if set(group) <= safe else () for group in labels)
        values = tuple(value if group else None for value, group in zip(values, label_members))
        if not any(group for group in label_members):
            continue
        ticks = tuple(tuple(ref for ref in group if ref in safe) for group in marks)
        yield safe, points, values, label_members, ticks
