"""Conservative recognition of straight, tick-ended PDF dimensions."""

from collections import Counter, defaultdict
from math import hypot
import re

from shapely import get_coordinates
from shapely.geometry import Point, box
from shapely.strtree import STRtree

_NUMBER = re.compile(r"(?:[<>≤≥]\s*)?[+-]?\d+(?:[.,]\d+)?(?:\s*(?:mm|cm|m))?")


def _label_groups(runs, texts, height):
    groups = []
    for run in sorted(runs):
        if groups:
            last = groups[-1][-1]
            gap = run[0] - last[1]
            same_baseline = abs(run[2] - last[2]) <= .18
            # A narrow digit such as 1 can leave extra white space before
            # a decimal separator in PDFs that paint each glyph separately.
            decimal_gap = (same_baseline and texts[last[3]][-1:].isdigit()
                           and texts[run[3]] in {",", "."})
            max_gap = 1.05 if decimal_gap else .85
            # CAD exports may paint the final millimetre digit as a separate superscript.
            superscript = (
                abs(run[2] - last[2]) <= 1.5
                and texts[run[3]].isdigit() and len(texts[run[3]]) == 1
                and 0 < height(run[3]) < .8 * height(last[3])
                and any("," in texts[part[3]] or "." in texts[part[3]] for part in groups[-1])
            )
            if -.15 <= gap <= max_gap and run[4] == last[4] and (same_baseline or superscript):
                groups[-1].append(run)
                continue
        groups.append([run])
    return groups


def _measurements(runs, stations, items, texts, across):
    def height(i):
        bounds = items[i].geometry.bounds
        return bounds[across + 2] - bounds[across]

    groups = _label_groups(runs, texts, height)
    if len(groups) != len(stations) - 1:
        return None
    labels, members = [], []
    for group, left, right in zip(groups, stations, stations[1:]):
        center = (group[0][0] + group[-1][1]) / 2
        if not left[0] - 8 <= center <= right[0] + 8:
            return None
        oriented = group if group[0][4] else reversed(group)
        label = "".join(texts[part[3]] for part in oriented)
        if not _NUMBER.fullmatch(label):
            return None
        labels.append(label.replace(",", "."))
        members.append(tuple(part[3] for part in group))
    return labels, members


def dimension_groups(items, *, include_label_members=False, contested=None):
    """Yield groups of indices, ordered stations and their labels in sheet coordinates."""
    lines = {}
    strokes = []
    texts = {}
    references = Counter(ref for item in items for ref in item.object_paths)
    for i, item in enumerate(items):
        if any(len(ref) != 1 for ref in item.object_paths):
            continue
        if item.kind == "line" and item.visible is None and item.properties.get("dash_array_mm") == ():
            strokes.append(i)
        elif item.kind == "text" and item.text_origin is not None and item.properties.get("render_mode") in (0, 1, 2):
            value = item.properties["text"].strip()
            if re.fullmatch(r"[\d.,+<>≤≥\s\-mc]+", value):
                texts[i] = value
    if not strokes or not texts:
        return
    for start in range(0, len(strokes), 4096):
        batch = strokes[start:start+4096]
        coordinates, owners = get_coordinates([items[i].geometry for i in batch], return_index=True)
        if len(owners) != 2 * len(batch) or not (owners[0::2] == owners[1::2]).all():
            pairs = [items[i].geometry.coords for i in batch]
        else:
            points = coordinates.tolist()
            pairs = zip(map(tuple, points[::2]), map(tuple, points[1::2]))
        for i, (a, b) in zip(batch, pairs):
            lines[i] = (a, b, abs(b[0]-a[0]), abs(b[1]-a[1]))
    short = [i for i, (_, _, dx, dy) in lines.items() if 0.25 <= hypot(dx, dy) <= 12]
    text_ids = list(texts)
    line_index = STRtree([items[i].geometry for i in short])
    text_index = STRtree([Point(items[i].text_origin) for i in text_ids])
    claims = []
    for i, (a, b, dx, dy) in lines.items():
        along = int(dy > dx)
        across = 1 - along
        if max(dx, dy) < 5 or min(dx, dy) > 0.05:
            continue
        if a[along] > b[along]:
            a, b = b, a
        y = (a[across] + b[across]) / 2
        lo, hi = a[along], b[along]
        layer = items[i].layer_name

        def search(start, end, depth):
            return box(y - depth, start, y + depth, end) if along else box(start, y - depth, end, y + depth)

        ticks, supports = [], []
        for position in line_index.query(search(lo - 2.5, hi + 2.5, 0.08)):
            j = short[position]
            if j == i or (layer and items[j].layer_name and items[j].layer_name != layer):
                continue
            c, d, _, _ = lines[j]
            v, w = d[along] - c[along], d[across] - c[across]
            if abs(w) < 0.4 or not min(c[across], d[across]) + .05 <= y <= max(c[across], d[across]) - .05:
                continue
            at = c[along] + v * (y - c[across]) / w
            if abs(v) <= .08:
                supports.append((at, j))
            elif .55 <= abs(v / w) <= 1.8 and abs(v) <= 5:
                ticks.append((at, j))
        stations = []
        for at, j in sorted(ticks):
            nearby = [k for pos, k in supports if abs(at - pos) <= .12]
            if len(nearby) == 1 and lo - .15 <= at <= hi + .15:
                stations.append((at, j, nearby[0]))
        if len(stations) < 2 or stations[0][0] - lo > 2.5 or hi - stations[-1][0] > 2.5:
            continue
        if any(q[0] - p[0] < .3 for p, q in zip(stations, stations[1:])):
            continue
        rows = defaultdict(list)
        # Long chains may place short end labels just outside the first tick.
        # For short chains a smaller search avoids picking up the next chain.
        margin = 5 if hi - lo > 25 else 3
        for position in text_index.query(search(lo - margin, hi + margin, 3.15)):
            j = text_ids[position]
            item = items[j]
            if layer and item.layer_name and item.layer_name != layer:
                continue
            origin = item.text_origin
            p, q = item.quad[:2]
            if abs(p[across] - q[across]) <= .1 and abs(p[along] - q[along]) > .05:
                levels = [pt[along] for pt in item.quad]
                rows[origin[across] > y].append(
                    (min(levels), max(levels), origin[across], j, q[along] > p[along])
                )
        members = {i}
        labels = []
        label_members = []
        for _, runs in sorted(rows.items()):
            row = _measurements(runs, stations, items, texts, across)
            if row is not None:
                values, refs = row
                labels.extend(values)
                label_members.extend(refs)
                members.update(j for group in refs for j in group)
        if labels:
            members.update(j for _, tick, support in stations for j in (tick, support))
            points = tuple((y, pt) if along else (pt, y) for pt, _, _ in stations)
            # The experimental comparison claims primitives, so a separate
            # wall subpath in the same paint operation can remain a line.
            claimed_refs = Counter(ref for j in members for ref in items[j].object_paths)
            if include_label_members or all(references[ref] == count for ref, count in claimed_refs.items()):
                claims.append((members, points, tuple(labels), label_members,
                               tuple(tick for _, tick, _ in stations),
                               {support for _, _, support in stations}))
    if contested is not None:
        # Keep even rejected claims. Their competitors may live on a
        # different layer when a carrier has no layer assignment.
        contested.update(ref for members, *_ in claims for i in members for ref in items[i].object_paths)
    ownership = Counter(i for members, *_ in claims for i in members)
    support_ownership = Counter(i for *_, supports in claims for i in supports)
    for group in claims:
        if all(ownership[i] == 1 or (include_label_members and ownership[i] == support_ownership[i])
               for i in group[0]):
            yield group[:-1] if include_label_members else group[:3]
