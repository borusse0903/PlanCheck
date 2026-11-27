"""Conservative recognition of straight, tick-ended PDF dimensions."""

from collections import Counter
from math import hypot
import re

from shapely.geometry import Point, box
from shapely.strtree import STRtree

_NUMBER = re.compile(r"(?:[<>≤≥]\s*)?[+-]?\d+(?:[.,]\d+)?(?:\s*(?:mm|cm|m))?")


def dimension_groups(items):
    """Yield groups of indices, ordered stations and their labels in sheet coordinates."""
    lines = {}
    texts = {}
    references = Counter(ref for item in items for ref in item.object_paths)
    for i, item in enumerate(items):
        if any(len(ref) != 1 or references[ref] != 1 for ref in item.object_paths):
            continue
        if item.kind == "line" and item.visible is None and item.properties.get("dash_array_mm") == ():
            a, b = item.geometry.coords
            dx, dy = abs(b[0] - a[0]), abs(b[1] - a[1])
            lines[i] = (a, b, dx, dy)
        elif item.kind == "text" and item.text_origin is not None and item.properties.get("render_mode") in (0, 1, 2):
            value = item.properties["text"].strip()
            if re.fullmatch(r"[\d.,+<>≤≥\s\-mc]+", value):
                texts[i] = value
    if not lines or not texts:
        return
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

        def search(start, end, depth):
            return box(y - depth, start, y + depth, end) if along else box(start, y - depth, end, y + depth)

        ticks, supports = [], []
        for position in line_index.query(search(lo - 2.5, hi + 2.5, 0.08)):
            j = short[position]
            if j == i:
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
        runs = []
        for position in text_index.query(search(lo - 8, hi + 8, 4.5)):
            j = text_ids[position]
            item = items[j]
            origin = item.text_origin
            p, q = item.quad[:2]
            if abs(p[across] - q[across]) <= .1 and abs(p[along] - q[along]) > .05:
                levels = [pt[along] for pt in item.quad]
                runs.append((min(levels), max(levels), origin[across], j, q[along] > p[along]))
        groups = []
        for run in sorted(runs):
            if groups:
                last = groups[-1][-1]
                if run[0] - last[1] <= .85 and abs(run[2] - last[2]) <= .18 and run[4] == last[4]:
                    groups[-1].append(run)
                    continue
            groups.append([run])
        labels = []
        members = {i}
        if len(groups) != len(stations) - 1:
            continue
        for group, left, right in zip(groups, stations, stations[1:]):
            center = (group[0][0] + group[-1][1]) / 2
            if not left[0] - 8 <= center <= right[0] + 8:
                break
            oriented = group if group[0][4] else reversed(group)
            label = "".join(texts[row[3]] for row in oriented)
            if not _NUMBER.fullmatch(label):
                break
            labels.append(label.replace(",", "."))
            members.update(row[3] for row in group)
        if len(labels) == len(stations) - 1:
            members.update(j for _, tick, support in stations for j in (tick, support))
            points = tuple((y, pt) if along else (pt, y) for pt, _, _ in stations)
            claims.append((members, points, tuple(labels)))
    ownership = Counter(i for members, _, _ in claims for i in members)
    yield from (group for group in claims if all(ownership[i] == 1 for i in group[0]))


def dimension_paints(pdf, document):
    """Map recognized page-level PDFium object indices to PDF paint instructions."""
    from io import BytesIO

    import pikepdf
    import pypdfium2 as pdfium
    from pypdfium2 import raw

    from .extract import _marked_names, _pdfium_lock
    from .normalize import normalize_page
    from .pdf_content import instruction

    selected = {}
    originals = {}
    tagged_ops = {}
    for index, model in enumerate(document.pages):
        primitives, _ = normalize_page(model, frozenset({"dimension"}), 0.1)
        if not primitives:
            continue
        selected[index] = {ref[0] for group in primitives for ref in group.object_paths}
        page = pdf.pages[index]
        originals[index] = page.Contents
        output = []
        path_start = None
        tagged_ops[index] = {}
        for number, item in enumerate(pikepdf.parse_content_stream(page)):
            op = str(item.operator)
            if op in {"m", "re"} and path_start is None:
                path_start = len(output)
            if op in {"S", "s", "b", "b*", "B", "B*", "f", "F", "f*", "n"}:
                if path_start is not None and op != "n":
                    tag = f"PCDimensionSource{number}"
                    tagged_ops[index][tag] = number
                    output.insert(path_start, instruction("BMC", pikepdf.Name("/" + tag)))
                    output.extend((item, instruction("EMC")))
                    path_start = None
                    continue
                path_start = None
            if op in {"Tj", "TJ", "'", '"'}:
                tag = f"PCDimensionSource{number}"
                tagged_ops[index][tag] = number
                output.extend((instruction("BMC", pikepdf.Name("/" + tag)), item, instruction("EMC")))
            else:
                output.append(item)
        page.Contents = pdf.make_stream(pikepdf.unparse_content_stream(output))
    if not selected:
        return {}
    buffer = BytesIO()
    try:
        pdf.save(buffer)
    finally:
        for index, contents in originals.items():
            pdf.pages[index].Contents = contents
    paints = {}
    with _pdfium_lock, pdfium.PdfDocument(buffer.getvalue()) as tagged:
        for index, objects in selected.items():
            tags = tagged_ops[index]
            by_number = {}
            model = {element.object_path[0]: element for element in document.pages[index].elements
                     if len(element.object_path) == 1}
            page = tagged[index]
            try:
                for address, obj in enumerate(page.get_objects(max_depth=1)):
                    for mark in _marked_names(obj):
                        if mark in tags:
                            by_number.setdefault(tags[mark], set()).add(address)
                    if address in objects:
                        expected = model[address]
                        kinds = {"path": raw.FPDF_PAGEOBJ_PATH, "text": raw.FPDF_PAGEOBJ_TEXT}
                        if obj.type != kinds[expected.kind] or any(
                            abs(actual - wanted) > .01 for actual, wanted in zip(obj.get_bounds(), expected.bounds)
                        ):
                            raise ValueError("PDF-Objektadressen der Bemaßung konnten nicht bestätigt werden.")
            finally:
                page.close()
            visible = {number for number, addresses in by_number.items() if addresses <= objects}
            mapped = set().union(*(by_number[number] for number in visible))
            if mapped != objects:
                raise ValueError("Bemaßung teilt sich PDF-Zeichenoperationen mit anderen Elementen.")
            paints[index] = visible
    return paints
