"""Detect an unambiguous sheet border independently of PDF layers."""

from collections import Counter, defaultdict
from dataclasses import replace
from functools import lru_cache
from itertools import product
from math import hypot
from pathlib import Path

import pikepdf

from .model import PathElement

FRAME_MARK = "PlanCheckSheetBorder"


def _solid_stroke(element):
    return (isinstance(element, PathElement) and len(element.object_path) == 1
            and element.stroked and not element.clip_paths and not element.style.fill_rule
            and element.style.dash_array == () and element.style.stroke_rgba is not None
            and element.style.stroke_rgba[-1] == 255)


def _straight_segments(element):
    if not _solid_stroke(element):
        return ()
    segments = []
    start = cursor = None
    for segment in element.segments:
        if segment.kind == "move":
            start = cursor = segment.points[0]
            continue
        if segment.kind != "line" or cursor is None:
            return ()
        end = segment.points[0]
        segments.append((cursor, end))
        if segment.closes_subpath:
            segments.append((end, start))
        cursor = start if segment.closes_subpath else end
    return segments


def _sides(element, bounds, epsilon):
    return _segment_sides(_straight_segments(element), bounds, epsilon)


def _segment_sides(segments, bounds, epsilon):
    sides = []
    for a, b in segments:
        dx, dy = abs(b[0] - a[0]), abs(b[1] - a[1])
        if max(dx, dy) <= epsilon:
            continue
        axis = int(dy > dx)
        fixed = (a[1 - axis] + b[1 - axis]) / 2
        low, high = bounds[1 - axis], bounds[3 - axis]
        span = high - low
        if min(dx, dy) > epsilon or not low < fixed < high:
            return ()
        side = int(fixed > (low + high) / 2)
        margin = min(fixed - low, high - fixed)
        if not 2 * epsilon < margin <= .15 * span:
            return ()
        lo, hi = sorted((a[axis], b[axis]))
        sides.append((axis, side, fixed, lo, hi))
    return sides


def detect_frame(page):
    """Return the complete stroke objects of the sheet border and its fold marks."""
    epsilon = .15 * 72 / (25.4 * page.user_unit)
    frame = _inner_frame(page, epsilon)
    if not frame:
        return ()
    return _complete_frame(page, frame, epsilon)


def _edge_groups(page, epsilon):
    buckets = defaultdict(list)
    source = {}
    for element in page.elements:
        sides = _sides(element, page.bounds, epsilon)
        if sides:
            source[element.object_path] = element, len(sides)
        for axis, side, fixed, lo, hi in sides:
            buckets[axis, side, round(fixed / epsilon)].append((lo, hi, fixed, element.object_path))

    return _joined_edges(page.bounds, buckets, epsilon), source


def _joined_edges(bounds, buckets, epsilon):
    edges = defaultdict(list)
    for (axis, side, _), parts in buckets.items():
        groups = []
        for part in sorted(parts):
            if groups and part[0] <= groups[-1][1] + epsilon:
                group = groups[-1]
                group[1] = max(group[1], part[1])
                group[3].append(part[3])
            else:
                groups.append([part[0], part[1], part[2], [part[3]]])
        span = bounds[axis + 2] - bounds[axis]
        edges[axis, side].extend(group for group in groups if group[1] - group[0] >= .76 * span)

    return edges


def _inner_frame(page, epsilon):
    edges, source = _edge_groups(page, epsilon)

    def joins(first, second):
        return abs(first[0] - second[2]) <= epsilon and abs(second[0] - first[2]) <= epsilon

    matches = {}
    for bottom, top, left, right in product(*(edges[key] for key in ((0, 0), (0, 1), (1, 0), (1, 1)))):
        if not (joins(bottom, left)
                and abs(bottom[1] - right[2]) <= epsilon and abs(right[0] - bottom[2]) <= epsilon
                and abs(top[0] - left[2]) <= epsilon and abs(left[1] - top[2]) <= epsilon
                and abs(top[1] - right[2]) <= epsilon and abs(right[1] - top[2]) <= epsilon):
            continue
        refs = Counter(ref for edge in (bottom, top, left, right) for ref in edge[3])
        paths = tuple(sorted(refs))
        if all(refs[ref] == source[ref][1] for ref in paths):
            matches[paths] = tuple(source[ref][0] for ref in paths)
    if len(matches) == 1:
        frame, = matches.values()
    elif len(matches) == 2:
        first, second = sorted(matches.values(), key=lambda group: _frame_area(_limits(group)))
        inside, outside = _limits(first), _limits(second)
        max_band = 30 * 72 / (25.4 * page.user_unit)
        if not all(epsilon < a - c <= max_band and epsilon < d - b <= max_band
                   for (a, b), (c, d) in zip(inside, outside)):
            return ()
        frame = first
    else:
        return ()
    return frame


def _complete_frame(page, frame, epsilon):
    outer, folds = _border_band(page, frame, epsilon)
    elements = {item.object_path: item for item in (*frame, *outer, *folds, *_fold_marks(page, frame, epsilon))}
    return tuple(elements.values())


def _limits(elements):
    points = [point for item in elements for segment in item.segments for point in segment.points]
    return [(min(p[axis] for p in points), max(p[axis] for p in points)) for axis in (0, 1)]


def _frame_area(limits):
    (left, right), (bottom, top) = limits
    return (right - left) * (top - bottom)


def _border_band(page, inner, epsilon):
    points_per_mm = 72 / (25.4 * page.user_unit)
    max_band = 30 * points_per_mm
    limits = _limits(inner)
    refs = {item.object_path for item in inner}
    outer, folds = [], []
    outside = {}
    for element in page.elements:
        if element.object_path in refs:
            continue
        pieces = [(a, b) for a, b in _straight_segments(element) if hypot(b[0] - a[0], b[1] - a[1]) > epsilon]
        if not pieces:
            continue
        roles = set()
        edges = []
        mark_spans = []
        for a, b in pieces:
            dx, dy = abs(b[0] - a[0]), abs(b[1] - a[1])
            axis = int(dy > dx)
            across = 1 - axis
            lo, hi = sorted((a[axis], b[axis]))
            fixed = (a[across] + b[across]) / 2
            if (min(dx, dy) <= epsilon
                    and lo <= limits[axis][0] + epsilon and hi >= limits[axis][1] - epsilon
                    and any(epsilon < sign * (fixed - edge) <= max_band
                            for sign, edge in zip((-1, 1), limits[across]))
                    and page.bounds[across] - epsilon <= fixed <= page.bounds[across + 2] + epsilon):
                roles.add("edge")
                edges.append((across, int(fixed > limits[across][1]), fixed))
            elif (hi - lo <= max_band and min(dx, dy) <= (hi - lo) / 2
                  and limits[across][0] + epsilon < min(a[across], b[across])
                  and max(a[across], b[across]) < limits[across][1] - epsilon
                  and ((page.bounds[axis] - epsilon <= lo < hi <= limits[axis][0] + epsilon)
                       or (limits[axis][1] - epsilon <= lo < hi <= page.bounds[axis + 2] + epsilon))):
                roles.add("fold")
                mark_spans.append((axis, int(lo >= limits[axis][1] - epsilon), lo, hi))
            else:
                break
        else:
            if "edge" in roles:
                outer.append(element)
                for axis, side, fixed in edges:
                    key = axis, side
                    previous = outside.get(key, fixed)
                    outside[key] = max(fixed, previous) if side else min(fixed, previous)
            else:
                folds.append((element, mark_spans))
    # A missing outer edge leaves the sheet edge as the limit of the margin.
    return outer, [element for element, spans in folds if all(
        hi <= outside.get((axis, side), page.bounds[axis + 2]) + epsilon if side
        else lo >= outside.get((axis, side), page.bounds[axis]) - epsilon
        for axis, side, lo, hi in spans
    )]


def _fold_marks(page, frame, epsilon):
    limits = _limits(frame)
    refs = {element.object_path for element in frame}
    layers = {element.layer_name for element in frame} | {None}
    marks = defaultdict(list)
    points_per_mm = 72 / (25.4 * page.user_unit)
    for element in page.elements:
        if (not _solid_stroke(element) or element.object_path in refs
                or element.layer_name not in layers or len(element.segments) != 2
                or element.segments[1].closes_subpath
                or tuple(segment.kind for segment in element.segments) != ("move", "line")):
            continue
        a, b = (segment.points[0] for segment in element.segments)
        dx, dy = (abs(u - v) for u, v in zip(a, b))
        if min(dx, dy) > epsilon:
            continue
        axis = int(dy > dx)
        fixed = (a[1 - axis] + b[1 - axis]) / 2
        lo, hi = sorted((a[axis], b[axis]))
        low, high = limits[1 - axis]
        if not low + epsilon < fixed < high - epsilon or not .3 <= (hi - lo) / points_per_mm <= 8:
            continue
        for side, edge in enumerate(limits[axis]):
            if abs(lo - edge) <= epsilon or abs(hi - edge) <= epsilon:
                inward = ((lo + hi) / 2 > edge) == (side == 0)
                marks[axis, side].append((fixed, hi - lo, inward, element))

    # Opposite marks with the same position and length distinguish folds from
    # short drafting strokes that happen to touch the frame.
    matched = {}
    for axis in (0, 1):
        for position, length, inward, element in marks[axis, 0]:
            for other_position, other_length, other_inward, opposite in marks[axis, 1]:
                if (inward == other_inward and abs(position - other_position) <= epsilon
                        and abs(length - other_length) <= epsilon
                        and element.style.stroke_rgba == opposite.style.stroke_rgba):
                    matched[element.object_path] = element
                    matched[opposite.object_path] = opposite
    return tuple(matched[ref] for ref in sorted(matched))


def frame_stream(elements, plan_mode):
    """Recreate opaque frame strokes outside all optional content and clips."""
    from .pdf_content import PLAN_GRAY, _gray, instruction

    commands = [instruction("q"), instruction("BMC", pikepdf.Name("/" + FRAME_MARK))]
    for element in elements:
        style = element.style
        matrix = element.transform
        width = (style.stroke_width or 0) * hypot(matrix.a, matrix.b)
        color = tuple(value / 255 for value in style.stroke_rgba[:3])
        if plan_mode == "gray":
            color = PLAN_GRAY
        elif plan_mode in {"black", "grayscale"}:
            shade = 0 if plan_mode == "black" else _gray("/DeviceRGB", color)
            color = (shade,) * 3
        commands.extend((instruction("RG", *color), instruction("w", width),
                         instruction("J", style.line_cap or 0), instruction("j", style.line_join or 0)))
        for segment in element.segments:
            commands.append(instruction("m" if segment.kind == "move" else "l", *segment.points[0]))
            if segment.closes_subpath:
                commands.append(instruction("h"))
        commands.append(instruction("S"))
    commands.extend((instruction("EMC"), instruction("Q")))
    return commands


def append_frame(pdf, page, elements, plan_mode="original"):
    from .pdf_content import instruction

    content = list(pikepdf.parse_content_stream(page)) if "/Contents" in page.obj else []
    commands = [instruction("q"), *content, instruction("Q"), *frame_stream(elements, plan_mode)]
    page.Contents = pdf.make_stream(pikepdf.unparse_content_stream(commands))


def detach_frames(pdf, source, *, preview=False):
    from .pdf_assets import grouped_paints
    from .pdf_content import instruction

    if preview:
        from .preview_strokes import detach_tagged
        if detach_tagged(pdf):
            return
    model = preview_frames(source) if preview else source_frames(source)
    frames = {i: page.elements for i, page in enumerate(model.pages) if page.elements}
    if not frames:
        return
    if preview:
        from .preview_strokes import rewrite_preview
        if rewrite_preview(pdf, frames):
            return
    paints = grouped_paints(pdf, model, frozenset(), frames=frames)
    for index, frame in frames.items():
        page = pdf.pages[index]
        operations = paints.get(index, {})
        commands = [instruction("q")]
        commands.extend(instruction("n") if number in operations else item
                        for number, item in enumerate(pikepdf.parse_content_stream(page)))
        commands.append(instruction("Q"))
        commands.extend(frame_stream(frame, "original"))
        page.Contents = pdf.make_stream(pikepdf.unparse_content_stream(commands))


def source_frames(source):
    path = Path(source)
    stat = path.stat()
    return _source_frames(path, stat.st_mtime_ns, stat.st_size, stat.st_ctime_ns, stat.st_dev, stat.st_ino)


@lru_cache(maxsize=8)
def _source_frames(path, modified, size, changed, device, inode):
    from .extract import analyze_pdf

    document = analyze_pdf(path, include_hidden_layers=True)
    return replace(document, pages=tuple(replace(page, elements=detect_frame(page)) for page in document.pages))


def frame_candidates(page, bounds, unit, layers, root_index=None, *, geometry_only=False):
    from ctypes import c_float, c_int
    import pypdfium2 as pdfium
    from pypdfium2 import raw
    from .extract import _clip_paths, _extract_element, _layer_info
    from .model import Affine

    # _sides accepts up to 15% inset. Allow a tolerance on both
    # ends for joins and fold marks touching the inner edge.
    inset = [.15 * (bounds[i + 2] - bounds[i]) + 3 * .15 * 72 / (25.4 * unit)
             for i in range(2)]
    parent = Affine()
    fill, stroke = c_int(), c_int()
    # Avoid allocating a PdfObject for every interior drawing operation.
    # Keep the original root index even for non-path objects.
    left, bottom, right, top = c_float(), c_float(), c_float(), c_float()
    x0, y0 = bounds[0] + inset[0], bounds[1] + inset[1]
    x1, y1 = bounds[2] - inset[0], bounds[3] - inset[1]
    count = raw.FPDFPage_CountObjects(page)
    if count < 0:
        raise ValueError("Unbekannte Objektzahl")
    if geometry_only:
        from .preview_native import candidates
        indices = candidates(page, raw, count, (x0, y0, x1, y1))
        if indices is not None:
            for address in indices:
                yield address, raw.FPDFPage_GetObject(page, address)
            return
    for address in range(count):
        handle = raw.FPDFPage_GetObject(page, address)
        if not handle:
            raise ValueError("Fehlendes Seitenobjekt")
        if raw.FPDFPageObj_GetType(handle) != raw.FPDF_PAGEOBJ_PATH:
            continue
        if not raw.FPDFPageObj_GetBounds(handle, left, bottom, right, top):
            raise ValueError("Unbekannte Objektgrenzen")
        if x0 < left.value <= right.value < x1 and y0 < bottom.value <= top.value < y1:
            continue
        if not raw.FPDFPath_GetDrawMode(handle, fill, stroke):
            raise ValueError("Unbekannter Zeichenmodus")
        if fill.value or not stroke.value:
            continue
        if geometry_only:
            yield address, handle
            continue
        obj = pdfium.PdfObject(handle, page=page, pdf=page.pdf)
        if _clip_paths(obj, parent):
            continue
        # Hidden marks can have a different effective layer with all
        # groups enabled. Reuse only a complete visible classification.
        known = root_index is not None and address < len(root_index.codes)
        visible, layer = root_index.names[root_index.codes[address]] if known else (False, None)
        if not visible:
            _, layer = _layer_info(obj, layers, set())
        item = _extract_element(obj, (address,), parent, False, [], (), None, layer)
        if _solid_stroke(item):
            yield item

def preview_frames(source):
    """Extract only possible sheet strokes, retaining original PDFium addresses."""
    import pypdfium2 as pdfium
    from .extract import _layout_layers, _pdfium_lock
    from .model import Document, Page

    try:
        from math import isfinite
        pages = []
        with pikepdf.open(source, attempt_recovery=False) as pdf, _pdfium_lock, pdfium.PdfDocument(source) as doc:
            layers, _ = _layout_layers(pdf)
            if layers is not None:
                layers = dict.fromkeys(layers, True)
            if len(pdf.pages) != len(doc):
                raise ValueError("Seitenzahl")
            for i, original in enumerate(pdf.pages):
                unit = float(original.obj.get("/UserUnit", 1))
                if not isfinite(unit) or unit <= 0:
                    raise ValueError("UserUnit")
                page = doc[i]
                try:
                    bounds = page.get_bbox()
                    model = Page(i+1, bounds, page.get_rotation(), unit,
                                 tuple(frame_candidates(page, bounds, unit, layers)), ())
                    pages.append(replace(model, elements=detect_frame(model)))
                finally:
                    page.close()
        return Document(tuple(pages))
    except (ValueError, pdfium.PdfiumError, pikepdf.PdfError):
        return source_frames(source)


def _straight_probe(handle, raw, matrix, x, y):
    """Match _straight_segments without allocating a Python model per stroke."""
    count = raw.FPDFPath_CountSegments(handle)
    if count < 0 or not raw.FPDFPageObj_GetMatrix(handle, matrix):
        raise ValueError("Ungültiger Rahmenpfad")
    a,b,c,d,e,f = matrix.a,matrix.b,matrix.c,matrix.d,matrix.e,matrix.f
    start = cursor = None
    lines = []
    for index in range(count):
        seg = raw.FPDFPath_GetPathSegment(handle, index)
        kind = raw.FPDFPathSegment_GetType(seg)
        if kind == raw.FPDF_SEGMENT_BEZIERTO:
            return ()
        if not raw.FPDFPathSegment_GetPoint(seg, x, y):
            raise ValueError("Pfadkoordinaten fehlen")
        u,v = x.value,y.value
        point = a*u+c*v+e,b*u+d*v+f
        if kind == raw.FPDF_SEGMENT_MOVETO:
            start = cursor = point
        elif kind == raw.FPDF_SEGMENT_LINETO and cursor is not None:
            lines.append((cursor, point))
            cursor = point
            if raw.FPDFPathSegment_GetClose(seg):
                lines.append((point, start))
                cursor = start
        else:
            raise ValueError("Unerwartetes Pfadsegment")
    return lines


def probe_frame(page, unit, layers):
    """Use a geometric superset to defer expensive clip, layer and style reads."""
    import pypdfium2 as pdfium
    from pypdfium2 import raw
    from .extract import _clip_paths, _extract_element, _layer_info
    from .model import Affine, Page

    bounds = page.get_bbox()
    epsilon = .15 * 72 / (25.4 * unit)
    from ctypes import c_float
    model = Page(1, bounds, page.get_rotation(), unit, (), ())
    buckets = defaultdict(list)
    boxes = []
    matrix, x, y = raw.FS_MATRIX(), c_float(), c_float()
    from .preview_native import line_reader
    read = line_reader(raw)
    for address, handle in frame_candidates(page, bounds, unit, layers, geometry_only=True):
        lines = read(handle) if read else None
        if lines is None:
            lines = _straight_probe(handle, raw, matrix, x, y)
        if not lines:
            continue
        # Save only endpoint extrema. No borrowed handles survive this iteration.
        xx = [p[0] for line in lines for p in line]
        yy = [p[1] for line in lines for p in line]
        boxes.append((address, min(xx), min(yy), max(xx), max(yy)))
        for axis, side, fixed, lo, hi in _segment_sides(lines, bounds, epsilon):
            buckets[axis, side, round(fixed / epsilon)].append((lo, hi, fixed, (address,)))
    edges = _joined_edges(bounds, buckets, epsilon)
    # Removing dashed, clipped or transparent paths can only shorten or
    # split a connected run, never bring a shorter run above the threshold.
    possible = {ref for groups in edges.values() for group in groups for ref in group[3]}
    verified = {}
    parent = Affine()

    def verify(path):
        handle = raw.FPDFPage_GetObject(page, path[0])
        obj = pdfium.PdfObject(handle, page=page, pdf=page.pdf)
        if not _clip_paths(obj, parent):
            _, layer = _layer_info(obj, layers, set())
            item = _extract_element(obj, path, parent, False, [], (), None, layer)
            if _solid_stroke(item):
                verified[path] = item

    for path in sorted(possible):
        verify(path)
    frame = _inner_frame(replace(model, elements=tuple(verified.values())), epsilon)
    if not frame:
        return ()
    (left, right), (bottom, top) = _limits(frame)
    # Neither outer edges nor folds can lie strictly inside the frame.
    for address, x0, y0, x1, y1 in boxes:
        if ((address,) not in possible and
                (x0 <= left + epsilon or x1 >= right - epsilon
                 or y0 <= bottom + epsilon or y1 >= top - epsilon)):
            verify((address,))
    actual = tuple(verified[k] for k in sorted(verified))
    return _complete_frame(replace(model, elements=actual), frame, epsilon)
