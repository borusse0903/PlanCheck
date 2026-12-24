"""Objektanalyse mit PDFium und Auslesen der Seiteneinheit mit pikepdf."""

from array import array
from ctypes import c_float, c_int, c_uint, c_ulong
from dataclasses import replace
from hashlib import sha256
from math import isfinite
from pathlib import Path
import re
from threading import Lock
from time import monotonic
from contextlib import nullcontext

import pikepdf
import pypdfium2 as pdfium
from pypdfium2 import raw

from .model import (
    Affine, Color, DimensionAnnotation, Document, ImageElement, Page, PathElement, Segment, Style,
    TextElement, bounds_of,
)

from .pdf_patterns import tagged_tiling_patterns
from .plan_frame import detect_frame

_pdfium_lock = Lock()
UNRESOLVED_LAYER_VISIBILITY = "PDF-Ebenensichtbarkeit für eine komplexe Markierung nicht aufgelöst"

_PATH_COMMANDS = {
    raw.FPDF_SEGMENT_MOVETO: ("move", 1),
    raw.FPDF_SEGMENT_LINETO: ("line", 1),
    raw.FPDF_SEGMENT_BEZIERTO: ("cubic", 3),
}
_FILL_RULES = {
    raw.FPDF_FILLMODE_ALTERNATE: "evenodd",
    raw.FPDF_FILLMODE_WINDING: "nonzero",
}


def _read_segments(count, get_segment, transform):
    if count < 0:
        raise ValueError("Pfadsegmente konnten nicht gelesen werden")
    index = 0
    while index < count:
        first = get_segment(index)
        segment_type = raw.FPDFPathSegment_GetType(first)
        command = _PATH_COMMANDS.get(segment_type)
        if command is None or index + command[1] > count:
            raise ValueError(f"Unbekanntes oder unvollständiges Pfadsegment {index}")
        kind, length = command
        points = []
        for offset in range(length):
            segment = get_segment(index + offset) if offset else first
            if offset and raw.FPDFPathSegment_GetType(segment) != segment_type:
                raise ValueError(f"Ungültige Bézierkurve bei Segment {index}")
            x, y = c_float(), c_float()
            if not raw.FPDFPathSegment_GetPoint(segment, x, y):
                raise ValueError(f"Koordinaten für Segment {index + offset} fehlen")
            points.append(transform.apply((x.value, y.value)))
        yield Segment(kind, tuple(points), bool(raw.FPDFPathSegment_GetClose(segment)))
        index += length


def _segments(obj, transform):
    return _read_segments(
        raw.FPDFPath_CountSegments(obj), lambda index: raw.FPDFPath_GetPathSegment(obj, index), transform,
    )


def _color(getter, obj) -> Color | None:
    r, g, b, a = c_uint(), c_uint(), c_uint(), c_uint()
    if getter(obj, r, g, b, a):
        return r.value, g.value, b.value, a.value
    return None


def _stroke_properties(obj):
    width, phase = c_float(), c_float()
    count = raw.FPDFPageObj_GetDashCount(obj)
    dash = None
    if count == 0:
        dash = ()
    elif count > 0:
        values = (c_float * count)()
        if raw.FPDFPageObj_GetDashArray(obj, values, count):
            dash = tuple(values)
    cap = raw.FPDFPageObj_GetLineCap(obj)
    join = raw.FPDFPageObj_GetLineJoin(obj)
    return {
        "stroke_rgba": _color(raw.FPDFPageObj_GetStrokeColor, obj),
        "stroke_width": width.value if raw.FPDFPageObj_GetStrokeWidth(obj, width) else None,
        "dash_array": dash,
        "dash_phase": phase.value if raw.FPDFPageObj_GetDashPhase(obj, phase) else None,
        "line_cap": cap if cap >= 0 else None,
        "line_join": join if join >= 0 else None,
    }


def _image_digest(obj):
    bitmap = obj.get_bitmap()
    try:
        # RGBA removes format and row padding differences from the fingerprint.
        return sha256(bitmap.to_pil().convert("RGBA").tobytes()).hexdigest()
    finally:
        bitmap.close()


def _clip_paths(obj, matrix):
    handle = raw.FPDFPageObj_GetClipPath(obj)
    return tuple(
        tuple(_read_segments(
            raw.FPDFClipPath_CountPathSegments(handle, index),
            lambda segment: raw.FPDFClipPath_GetPathSegment(handle, index, segment),
            matrix,
        ))
        for index in range(max(0, raw.FPDFClipPath_CountPaths(handle)))
    )


def _object_text(obj):
    """Get most labels in a single call, retrying oversized strings."""
    buf = (raw.FPDF_WCHAR * 128)()
    size = raw.FPDFTextObj_GetText(obj, obj.textpage, buf, 256)
    if not size or size >= 256 or size % 2:
        return obj.extract()
    return bytes(buf)[:size - 2].decode("utf-16-le")


def _extract_element(obj, path, parent, image_digests, warnings, clips, patterns, layer_name):
    transform = parent.compose(Affine(*obj.get_matrix().get()))
    if obj.type == raw.FPDF_PAGEOBJ_PATH:
        fill, stroke = c_int(), c_int()
        if not raw.FPDFPath_GetDrawMode(obj, fill, stroke):
            raise ValueError("Zeichenmodus konnte nicht gelesen werden")
        rule = _FILL_RULES.get(fill.value)
        style = Style(
            fill_rule=rule,
            fill_rgba=_color(raw.FPDFPageObj_GetFillColor, obj) if rule else None,
            **(_stroke_properties(obj) if stroke.value else {}),
        )
        pattern = next((patterns[name] for name in _marked_names(obj) if name in patterns), None) if patterns else None
        signature, pattern_cell, pattern_origin, pattern_preview_digest = pattern or (None, None, None, None)
        return PathElement(
            object_path=path, transform=transform, bounds=parent.bounds(obj.get_bounds()),
            segments=tuple(_segments(obj, transform)), stroked=bool(stroke.value), style=style,
            clip_paths=clips, tiling_pattern=signature, pattern_cell=pattern_cell,
            pattern_origin=pattern_origin, pattern_preview_digest=pattern_preview_digest, layer_name=layer_name,
        )

    quad = tuple(parent.apply(point) for point in obj.get_quad_points())
    common = dict(object_path=path, transform=transform, bounds=bounds_of(quad), quad=quad, clip_paths=clips, layer_name=layer_name)
    if obj.type == raw.FPDF_PAGEOBJ_IMAGE:
        digest = None
        if image_digests:
            try:
                digest = _image_digest(obj)
            except (pdfium.PdfiumError, OSError, ValueError) as error:
                warnings.append(f"{path}: Bilddaten konnten nicht dekodiert werden: {error}")
        return ImageElement(
            **common, pixel_size=obj.get_px_size(), filters=tuple(obj.get_filters()),
            pixel_digest=digest,
        )

    mode = raw.FPDFTextObj_GetTextRenderMode(obj)
    filled = mode in (0, 2, 4, 6)
    stroked = mode in (1, 2, 5, 6)
    style = Style(
        fill_rgba=_color(raw.FPDFPageObj_GetFillColor, obj) if filled else None,
        **(_stroke_properties(obj) if stroked else {}),
    )
    font = obj.get_font()
    try:
        # Subset tags can change on every print without changing the font face.
        name = re.sub(r"^[A-Z]{6}\+", "", font.get_base_name()) if font.raw else None
    finally:
        font.close()
    return TextElement(
        **common, text=_object_text(obj), font_size=obj.get_font_size(),
        render_mode=mode if mode >= 0 else None, style=style, font_name=name,
    )


def _layout_layers(structure):
    properties = structure.Root.get("/OCProperties")
    if properties is None:
        return None, ()
    defaults = properties.get("/D", pikepdf.Dictionary())
    on = {item.objgen for item in defaults.get("/ON", ())}
    off = {item.objgen for item in defaults.get("/OFF", ())}
    default_on = defaults.get("/BaseState") != pikepdf.Name.OFF
    layers = {}
    for item in properties.get("/OCGs", ()):
        name = str(item.get("/Name", ""))
        active = (default_on or item.objgen in on) and item.objgen not in off
        layers[name] = active if name and name not in layers else None
    notes = ()
    if defaults.get("/AS"):
        notes = ("Automatische PDF-Ebenenregeln /AS nicht ausgewertet",)
    return layers, notes


def _mark_string(getter, *args):
    size = c_ulong()
    buffer = (raw.FPDF_WCHAR * 64)()
    if not getter(*args, buffer, 128, size) or not size.value:
        return None
    if size.value > 128:
        buffer = (raw.FPDF_WCHAR * ((size.value + 1) // 2))()
        if not getter(*args, buffer, size.value, size):
            return None
    return bytes(buffer)[:size.value].decode("utf-16-le", errors="replace").rstrip("\x00")


def _marked_names(obj):
    for index in range(raw.FPDFPageObj_CountMarks(obj)):
        mark = raw.FPDFPageObj_GetMark(obj, index)
        yield _mark_string(raw.FPDFPageObjMark_GetName, mark)


def _layer_info(obj, layers, details):
    if layers is None:
        return True, None
    selected = None
    for index in range(raw.FPDFPageObj_CountMarks(obj)):
        mark = raw.FPDFPageObj_GetMark(obj, index)
        if _mark_string(raw.FPDFPageObjMark_GetName, mark) != "OC":
            continue
        name = _mark_string(raw.FPDFPageObjMark_GetParamStringValue, mark, b"Name")
        visible = layers.get(name)
        if visible is False:
            return False, None
        if visible is None:
            details.add(UNRESOLVED_LAYER_VISIBILITY)
        if name:
            selected = name
    return True, selected


# Only enabled in the single-threaded selection process. Never retain
# native pointers. Keep one tagged input plus compact root visibility codes.
_worker_index = None


class RootLayers:
    def __init__(self):
        self.codes = array("i")
        self.names = []
        self.ids = {}
        self.notes = set()

    def batch(self, page, count, layers):
        first = len(self.codes)
        n = min(count-first, 8192)
        if n <= 0:
            return
        if layers is None:
            runs = [(0, n, None)]
        else:
            from .preview_native import layer_runs
            runs = layer_runs(page, first, n, raw)
        for start, stop, name in runs or ():
            visible = True if name is None else layers.get(name)
            if visible is None:
                self.notes.add(UNRESOLVED_LAYER_VISIBILITY)
            result = (False, None) if visible is False else (True, name)
            if result not in self.ids:
                self.ids[result] = len(self.names)
                self.names.append(result)
            self.codes.extend(array("i", [self.ids[result]]) * (stop-start))

    def lookup(self, index, obj, layers, details):
        if index < len(self.codes):
            details.update(self.notes)
            return self.names[self.codes[index]]
        result = _layer_info(obj, layers, self.notes)
        details.update(self.notes)
        if index == len(self.codes):
            if result not in self.ids:
                self.ids[result] = len(self.names)
                self.names.append(result)
            self.codes.append(self.ids[result])
        return result


def _root_objects(page, textpage, layers, details, index_cache, partition, train_layer):
    count = raw.FPDFPage_CountObjects(page)
    if count < 0:
        raise pdfium.PdfiumError("Fehlende Objektzahl")
    for address in range(count):
        if address == len(index_cache.codes) and address % 8192 == 0:
            index_cache.batch(page, count, layers)
        obj = raw.FPDFPage_GetObject(page, address)
        if not obj:
            raise pdfium.PdfiumError("Fehlendes Objekt")
        visible, layer = index_cache.lookup(address, obj, layers, details)
        if not visible or (train_layer is not None and layer != train_layer):
            continue
        if partition and layer and layer != partition and raw.FPDFPageObj_GetType(obj) != raw.FPDF_PAGEOBJ_FORM:
            continue
        yield address, pdfium.PdfObject(obj, page=page, pdf=page.pdf, textpage=textpage), layer


def _walk(
    page, textpage, max_form_depth, warnings, image_digests, include_clips, layers, layer_details,
    form=None, prefix=(), parent=Affine(), inherited_clips=(), patterns=None, inherited_layer=None, train_layer=None, partition=None, root_index=None,
):
    if root_index is None:
        objects = page.get_objects(max_depth=1, form=form, level=len(prefix), textpage=textpage)
        stream = ((i, obj, None) for i, obj in enumerate(objects))
    else:
        stream = _root_objects(page, textpage, layers, layer_details, root_index, partition, train_layer)
    previous_clips = ()
    for index, obj, cached in stream:
        path = (*prefix, index)
        try:
            visible, layer_name = ((True, cached) if root_index is not None else _layer_info(obj, layers, layer_details))
            layer_name = layer_name or inherited_layer
            if not visible:
                continue
            if partition and layer_name and layer_name != partition and obj.type != raw.FPDF_PAGEOBJ_FORM:
                continue
            if train_layer is not None and (layer_name != train_layer or
                    obj.type not in (raw.FPDF_PAGEOBJ_PATH, raw.FPDF_PAGEOBJ_TEXT)):
                continue
            clips = inherited_clips
            if include_clips:
                try:
                    clips += _clip_paths(obj, parent)
                    # Adjacent objects often repeat the same immutable clip.
                    # Share only after transforming into the same page space.
                    if clips == previous_clips:
                        clips = previous_clips
                    else:
                        previous_clips = clips
                except ValueError as error:
                    warnings.append(f"{path}: Clip-Pfad unvollständig: {error}")
            if obj.type == raw.FPDF_PAGEOBJ_FORM:
                if len(prefix) >= max_form_depth:
                    warnings.append(f"{path}: Maximale Form-Tiefe erreicht")
                    continue
                transform = parent.compose(Affine(*obj.get_matrix().get()))
                yield from _walk(
                    page, textpage, max_form_depth, warnings, image_digests, include_clips,
                    layers, layer_details, obj, path, transform, clips, patterns, layer_name, partition=partition,
                )
            elif obj.type in (raw.FPDF_PAGEOBJ_PATH, raw.FPDF_PAGEOBJ_TEXT, raw.FPDF_PAGEOBJ_IMAGE):
                yield _extract_element(obj, path, parent, image_digests, warnings, clips, patterns, layer_name)
            else:
                warnings.append(f"{path}: Nicht unterstützter PDFium-Objekttyp {obj.type}")
        except (pdfium.PdfiumError, ValueError) as error:
            warnings.append(f"{path}: {error}")


def _frame_elements(page, elements, layers, patterns, clips):
    """Frame detection only accepts unclipped, top-level solid paths.

    Visible paths already have full provenance. Decode only missing ones,
    including OCG-hidden paths. Keep original PDF paint order.
    """
    visible = {e.object_path: e for e in elements if isinstance(e, PathElement)
               and len(e.object_path) == 1} if clips else {}
    enabled = dict.fromkeys(layers, True)
    for i in range(raw.FPDFPage_CountObjects(page)):
        ref = (i,)
        if ref in visible:
            yield visible[ref]
            continue
        handle = raw.FPDFPage_GetObject(page, i)
        if not handle or raw.FPDFPageObj_GetType(handle) != raw.FPDF_PAGEOBJ_PATH:
            continue
        obj = pdfium.PdfObject(handle, page=page, pdf=page.pdf)
        try:
            try:
                mask = _clip_paths(obj, Affine())
            except ValueError:
                mask = ()
            if not mask:
                _, layer = _layer_info(obj, enabled, set())
                yield _extract_element(obj, ref, Affine(), False, [], (), patterns, layer)
        except (pdfium.PdfiumError, ValueError):
            continue


def _read_dimension_annotations(page):
    annotations = page.obj.get("/Annots")
    if not isinstance(annotations, pikepdf.Array):
        return
    for annotation in annotations:
        if (not isinstance(annotation, pikepdf.Dictionary)
                or annotation.get("/Subtype") != pikepdf.Name.Line
                or annotation.get("/IT") != pikepdf.Name.LineDimension):
            continue
        flags = annotation.get("/F", 0)
        if not isinstance(flags, int) or flags & (
            raw.FPDF_ANNOT_FLAG_INVISIBLE | raw.FPDF_ANNOT_FLAG_HIDDEN | raw.FPDF_ANNOT_FLAG_NOVIEW
        ) or "/OC" in annotation:
            continue
        line = annotation.get("/L")
        if not isinstance(line, pikepdf.Array) or len(line) != 4:
            continue
        try:
            x0, y0, x1, y1 = map(float, line)
        except (ValueError, TypeError, OverflowError):
            continue
        if all(map(isfinite, (x0, y0, x1, y1))) and (x0, y0) != (x1, y1):
            contents = annotation.get("/Contents")
            yield DimensionAnnotation(((x0, y0), (x1, y1)),
                                      str(contents) if isinstance(contents, pikepdf.String) else "")


def _analysis_steps(
    source: str | Path, *, password: str | None = None, max_form_depth: int = 32,
    image_digests: bool = False, include_clips: bool = True, page_index: int | None = None,
    include_hidden_layers: bool = False, _train_layer: str | None = None, _claim_ref=None, _serial=False,
):
    """Analysiert alle Seiten in unrotierten PDF-Seitenkoordinaten."""
    if max_form_depth < 0:
        raise ValueError("max_form_depth muss mindestens 0 sein")
    path = Path(source)
    pages = []
    with pikepdf.open(path, password=password or "", attempt_recovery=False) as structure:
        layers, layer_notes = _layout_layers(structure)
        if include_hidden_layers and layers is not None:
            layers = {name: True for name in layers}
        root_index = None
        if _worker_index is not None and page_index is not None and not password and not include_hidden_layers:
            stat = path.stat()
            key = path.resolve(), page_index, stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns
            if key not in _worker_index:
                _worker_index.clear()
                tagged, patterns = tagged_tiling_patterns(structure, serial=True)
                if (not tagged or len(tagged) <= 64 * 1024**2) and len(patterns) <= 100000:
                    _worker_index[key] = tagged, patterns, RootLayers()
            if key in _worker_index:
                tagged, patterns, root_index = _worker_index[key]
        else:
            tagged, patterns = tagged_tiling_patterns(structure)
        with (nullcontext() if _serial else _pdfium_lock), pdfium.PdfDocument(tagged or path, password=password) as document:
            if len(structure.pages) != len(document):
                raise ValueError("pikepdf und PDFium erkennen unterschiedliche Seitenzahlen")
            indices = range(len(structure.pages)) if page_index is None else (page_index,)
            for index in indices:
                structural_page = structure.pages[index]
                unit = float(structural_page.obj.get("/UserUnit", 1))
                if not isfinite(unit) or unit <= 0:
                    raise ValueError(f"Ungültige /UserUnit auf Seite {index + 1}")
                page = document[index]
                try:
                    textpage = page.get_textpage()
                    warnings = []
                    layer_details = set(layer_notes)
                    partition = None
                    if _claim_ref is not None:
                        obj = raw.FPDFPage_GetObject(page, _claim_ref[0])
                        if not obj:
                            raise ValueError("Fehlender Gruppenanker")
                        active, partition = _layer_info(obj, layers, layer_details)
                        if not active or not partition:
                            return Document(())
                    objects = _walk(
                        page, textpage, max_form_depth, warnings, image_digests, include_clips, layers, layer_details,
                        patterns=patterns, train_layer=_train_layer, partition=partition, root_index=root_index,
                    )
                    if _serial:
                        # Only the single-threaded selection child may suspend
                        # here. No native call or shared PDF lock spans a yield.
                        batch = []
                        deadline = monotonic() + .035
                        for element in objects:
                            batch.append(element)
                            if len(batch) % 32 == 0 and monotonic() >= deadline:
                                yield None
                                deadline = monotonic() + .035
                        elements = tuple(batch)
                        del batch
                    else:
                        elements = tuple(objects)
                    warnings.extend(sorted(layer_details))
                    model = Page(
                        index + 1, page.get_bbox(), page.get_rotation(), unit,
                        elements, tuple(warnings),
                        dimension_annotations=tuple(_read_dimension_annotations(structural_page)),
                    )
                    if partition:
                        from .plan_frame import frame_candidates
                        candidates = frame_candidates(page, model.bounds, unit, dict.fromkeys(layers, True), root_index)
                        frame = detect_frame(replace(model, elements=tuple(candidates)))
                        model = replace(model, frame_paths=tuple(e.object_path for e in frame))
                    elif _train_layer is None and layers and any(active is False for active in layers.values()):
                        # A frame may have one edge on a layer that is off by default.
                        all_elements = tuple(_frame_elements(page, elements, layers, patterns, include_clips))
                        frame = detect_frame(replace(model, elements=all_elements))
                        model = replace(model, frame_paths=tuple(element.object_path for element in frame))
                    pages.append(model)
                finally:
                    page.close()
    return Document(tuple(pages))

def analyze_pdf(
    source: str | Path, *, password: str | None = None, max_form_depth: int = 32,
    image_digests: bool = False, include_clips: bool = True, page_index: int | None = None,
    include_hidden_layers: bool = False, _train_layer: str | None = None, _claim_ref=None,
) -> Document:
    """Analysiert alle Seiten in unrotierten PDF-Seitenkoordinaten."""
    steps = _analysis_steps(source, password=password, max_form_depth=max_form_depth,
                            image_digests=image_digests, include_clips=include_clips,
                            page_index=page_index, include_hidden_layers=include_hidden_layers,
                            _train_layer=_train_layer, _claim_ref=_claim_ref)
    try:
        next(steps)
    except StopIteration as done:
        return done.value
    raise AssertionError("Unexpected suspension outside serial worker")
