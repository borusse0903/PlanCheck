"""Adapter für PDFium und die PlanCheck-Engine. Aufrufe laufen im Worker."""

from collections import Counter
from dataclasses import dataclass, replace
from functools import lru_cache
from itertools import groupby, repeat
from math import ceil, isfinite, sqrt
import os
from pathlib import Path
from shutil import copyfile
from tempfile import NamedTemporaryFile, TemporaryDirectory

import pikepdf
import pypdfium2
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPolygonF, QTransform

from ..compare import ComparisonOptions
from ..extract import _marked_names, _pdfium_lock
from ..pdf_export import (
    DEFAULT_NEW_COLOR, DEFAULT_OLD_COLOR, PdfExportOptions, export_pdf_result, protect_pdf_inputs,
)
from ..pdf_patterns import tagged_tiling_patterns
from ..pdf_layers import UNASSIGNED_LAYER, LayerId, PdfLayer, read_layers, write_without_layers

from .picking import (
    DimensionAnnotationSelection, LineSelection, NativeDimensionInkSelection, NativeHatchSelection,
    ObjectGroupSelection, highlight_object,
)

DEFAULT_MARK_COLOR = "#E60000"
PREVIEW_PIXEL_BUDGET = 3_200_000


@dataclass(frozen=True)
class PageSize:
    width: float
    height: float
    user_unit: float


@dataclass(frozen=True)
class PlanInfo:
    sizes: tuple[PageSize, ...]
    layers: tuple[PdfLayer, ...]


def inspect_plan(path):
    with pikepdf.open(path) as document:
        scales = tuple(float(page.obj.get("/UserUnit", 1)) for page in document.pages)
        layers = read_layers(document, include_unassigned=True)
    return PlanInfo(page_sizes(path, scales), layers)


def page_sizes(path, scales=None):
    if scales is None:
        with pikepdf.open(path) as document:
            scales = tuple(float(page.obj.get("/UserUnit", 1)) for page in document.pages)
    with _pdfium_lock, pypdfium2.PdfDocument(path) as document:
        if not len(document):
            raise ValueError("Das PDF enthält keine Seiten.")
        if len(document) != len(scales):
            raise ValueError("pikepdf und PDFium erkennen unterschiedliche Seitenzahlen")
        if any(not isfinite(scale) or scale <= 0 for scale in scales):
            raise ValueError("Ungültige /UserUnit in der PDF-Datei.")
        return tuple(PageSize(*document.get_page_size(index), scale) for index, scale in enumerate(scales))


def render_overview(path, index, size, *, grayscale=False, selected=None, session=None, mark_color=DEFAULT_MARK_COLOR):
    return render_region(path, index, size, (0., 0., size.width, size.height),
                         min(4., 960 / max(size.width, size.height)), grayscale=grayscale, selected=selected,
                         session=session, mark_color=mark_color)


def render_region(path, index, size, region, scale, *, grayscale=False, selected=None, session=None, mark_color=DEFAULT_MARK_COLOR):
    x, y, width, height = region
    scale = min(scale, sqrt(PREVIEW_PIXEL_BUDGET / (width * height)), 16)
    crop = (x, size.height - y - height, size.width - x - width, y)
    crop = tuple(max(0.0, value) for value in crop)
    return _render_regions(path, index, (crop,), scale, grayscale, selected, session, mark_color, size.user_unit)[0]


def render_tiles(path, index, size, boxes, scale, *, grayscale=False, selected=None, session=None, mark_color=DEFAULT_MARK_COLOR):
    """Render pixel-aligned boxes from a shared full-page raster grid."""
    width, height = ceil(size.width * scale), ceil(size.height * scale)
    # PDFium rounds crop margins up. Subtract a fraction of a pixel to
    # keep exact integer-grid margins stable through points conversion.
    def crop(box):
        x0, y0, x1, y1 = box
        return tuple(max(0., margin-.25)/scale for margin in (x0, height-y1, width-x1, y0))

    left, top = min(b[0] for b in boxes), min(b[1] for b in boxes)
    right, bottom = max(b[2] for b in boxes), max(b[3] for b in boxes)
    if len(boxes) > 1 and (right-left)*(bottom-top) <= PREVIEW_PIXEL_BUDGET:
        image, = _render_regions(path, index, (crop((left, top, right, bottom)),), scale, grayscale, selected, session, mark_color, size.user_unit)
        return tuple(image.copy(x0-left, y0-top, x1-x0, y1-y0) for x0,y0,x1,y1 in boxes)
    return _render_regions(path, index, tuple(map(crop, boxes)), scale, grayscale, selected, session, mark_color, size.user_unit)



@lru_cache(maxsize=3)
def _highlighted_hatch(path, index, object_paths, modified, size, rgb):
    with pikepdf.open(path) as source:
        tagged, patterns = tagged_tiling_patterns(source)
    if tagged is None:
        return None
    with _pdfium_lock, pypdfium2.PdfDocument(tagged) as document:
        page = document[index]
        try:
            def tags(form=None, prefix=()):
                if len(prefix) >= 32:
                    return
                for number, obj in enumerate(page.get_objects(max_depth=1, form=form)):
                    address = (*prefix, number)
                    if obj.type == pypdfium2.raw.FPDF_PAGEOBJ_FORM:
                        yield from tags(obj, address)
                    else:
                        yield from ((address, name) for name in _marked_names(obj) if name in patterns)

            addresses = dict(tags())
            occurrences = Counter(addresses.values())
            highlights = frozenset(addresses[ref] for ref in object_paths
                                   if ref in addresses and occurrences[addresses[ref]] == 1)
        finally:
            page.close()
    if not highlights:
        return None
    with pikepdf.open(path) as source:
        highlighted, _ = tagged_tiling_patterns(source, highlights=highlights, highlight_rgb=rgb)
    return highlighted


class TileSession:
    """One immutable, unmarked page per active canvas. Access under the PDFium lock."""

    def __init__(self):
        self.document = self.page = self.key = None
        self.retired = False
        self.cancel = None

    def _release(self):
        if self.document is not None:
            if self.page is not None:
                self.page.close()
            self.document.close()
            self.document = self.page = self.key = None

    def close(self):
        with _pdfium_lock:
            self._release()

    def acquire(self, path, index):
        from .frame_base import generation

        key = generation(path), index
        if key != self.key:
            self._release()
            if key[0][3] > 32 * 1024**2:
                return None
            # The worker owns bytes, never a persistent OS file handle.
            data = key[0][0].read_bytes()
            if generation(path) != key[0]:
                raise RuntimeError("Dokument wurde während des Lesens geändert.")
            self.document = pypdfium2.PdfDocument(data)
            try:
                self.page = self.document[index]
                self.key = key
            except Exception:
                self._release()
                raise
        return self.page


def _render_regions(path, index, crops, scale, grayscale, selected, session, mark_color, user_unit):
    if session is not None and selected is None:
        with _pdfium_lock:
            if session.retired:
                raise InterruptedError("Vorschau ersetzt")
            try:
                page = session.acquire(path, index)
                if page is not None:
                    return tuple(_render_bitmap(page, crop, scale, grayscale, None, None, None, session)
                                 for crop in crops)
            finally:
                if session.retired:
                    session._release()
    rgb = QColor(mark_color).getRgb()[:3]
    source = path
    if isinstance(selected, NativeHatchSelection):
        info = Path(path).stat()
        source = _highlighted_hatch(path, index, selected.object_paths, info.st_mtime_ns, info.st_size, rgb) or path
    with _pdfium_lock, pypdfium2.PdfDocument(source) as document:
        page = document[index]
        try:
            line, quad = _prepare_preview_marks(page, selected, rgb)
            return tuple(_render_bitmap(page, crop, scale, grayscale, line, quad, selected, rgb=rgb)
                         for crop in crops)
        finally:
            page.close()


def _prepare_preview_marks(page, selected, rgb):
    line = selected if isinstance(selected, LineSelection) else None
    quad = None
    if isinstance(selected, DimensionAnnotationSelection):
        quad = selected.quad
    elif isinstance(selected, NativeDimensionInkSelection):
        for ref in selected.text_paths:
            highlight_object(page, ref, rgb)
    elif isinstance(selected, ObjectGroupSelection):
        for ref in selected.object_paths:
            highlight_object(page, ref, rgb)
    elif selected and line is None and not isinstance(selected, NativeHatchSelection):
        quad = highlight_object(page, selected, rgb)
    return line, quad


def _draw_selected_lines(image, position, line, rgb):
    x, y = position.to_page(0, 0)
    xx, xy = position.to_page(image.width(), 0)
    yx, yy = position.to_page(0, image.height())
    bitmap_to_page = QTransform(
        (xx - x) / image.width(), (xy - y) / image.width(),
        (yx - x) / image.height(), (yy - y) / image.height(), x, y,
    )
    page_to_bitmap, _ = bitmap_to_page.inverted()
    caps = (Qt.PenCapStyle.FlatCap, Qt.PenCapStyle.RoundCap, Qt.PenCapStyle.SquareCap)
    joins = (Qt.PenJoinStyle.SvgMiterJoin, Qt.PenJoinStyle.RoundJoin, Qt.PenJoinStyle.BevelJoin)
    paints = line.stroke_paints or repeat((0., 1, 0))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setWorldTransform(page_to_bitmap)
    for (width, cap, join), group in groupby(zip(line.segments, paints), key=lambda entry: entry[1]):
        pen = QPen(QColor(*rgb))
        pen.setWidthF(width)
        pen.setCapStyle(caps[cap])
        pen.setJoinStyle(joins[join])
        painter.setPen(pen)
        path = QPainterPath()
        previous = None
        for (start, end), _ in group:
            if start == end:
                painter.drawPoint(QPointF(*start))
                continue
            if start != previous:
                path.moveTo(QPointF(*start))
            path.lineTo(QPointF(*end))
            previous = end
        painter.drawPath(path)
    painter.end()


def _interruptible_bitmap(page, crop, scale, session):
    """Match unmarked PdfPage.render defaults in pinned pypdfium2 5.15.2."""
    import pypdfium2.internal as internal
    import pypdfium2.raw as raw

    def obsolete(_):
        return session.retired or session.cancel.is_set()

    if obsolete(None):
        raise InterruptedError
    w, h = ceil(page.get_width() * scale), ceil(page.get_height() * scale)
    left, bottom, right, top = (ceil(c * scale) for c in crop)
    width, height = w - left - right, h - top - bottom
    if width <= 0 or height <= 0:
        raise ValueError("Invalid tile dimensions")
    pause = raw.IFSDK_PAUSE(version=1)
    internal.set_callback(pause, "NeedToPauseNow", obsolete)
    bitmap = pypdfium2.PdfBitmap.new_native(width, height, raw.FPDFBitmap_BGR)
    try:
        bitmap.fill_rect((255, 255, 255, 255), 0, 0, width, height)
        status = raw.FPDF_RenderPageBitmap_Start(
            bitmap, page, -left, -top, w, h, 0, raw.FPDF_ANNOT, pause)
        try:
            while status == raw.FPDF_RENDER_TOBECONTINUED:
                if obsolete(None):
                    raise InterruptedError
                status = raw.FPDF_RenderPage_Continue(page, pause)
            if status != raw.FPDF_RENDER_DONE:
                raise RuntimeError("PDFium rendering failed")
        finally:
            raw.FPDF_RenderPage_Close(page)
        return bitmap
    except BaseException:
        bitmap.close()
        raise


def _render_bitmap(page, crop, scale, grayscale, line, quad, selected, session=None, rgb=(230, 0, 0)):
    if session is not None and session.cancel is not None and not page.formenv:
        bitmap = _interruptible_bitmap(page, crop, scale, session)
    else:
        bitmap = page.render(scale=scale, crop=crop)
    try:
        if bitmap.mode == "BGR" and not grayscale and selected is None:
            # Detach before the native buffer is closed.
            return QImage(bitmap.buffer, bitmap.width, bitmap.height, bitmap.stride,
                          QImage.Format.Format_BGR888).copy()
        pixels = bitmap.to_pil()
        if grayscale and (not selected or (line is not None
                                            and not isinstance(line, NativeDimensionInkSelection))):
            pixels = pixels.convert("L")
            if line is None:
                return QImage(pixels.tobytes(), pixels.width, pixels.height, pixels.width,
                              QImage.Format.Format_Grayscale8).copy()
        pixels = pixels.convert("RGB")
        image = QImage(
            pixels.tobytes(), pixels.width, pixels.height, pixels.width * 3,
            QImage.Format.Format_RGB888,
        ).copy()
        if line is not None:
            _draw_selected_lines(image, bitmap.get_posconv(page), line, rgb)
        if quad:
            position = bitmap.get_posconv(page)
            polygon = QPolygonF([QPointF(*position.to_bitmap(*point)) for point in quad])
            painter = QPainter(image)
            painter.setPen(QPen(QColor(*rgb), 2))
            painter.setBrush(QColor(*rgb, 55))
            painter.drawPolygon(polygon)
            painter.end()
        return image
    finally:
        bitmap.close()


@dataclass(frozen=True)
class Preferences:
    excluded: frozenset[str] = (ComparisonOptions().exclude - {"hatch"}) | {"image", "area", "text", "axis"}
    hidden: frozenset[str] = frozenset()
    plan_mode: str = "original"
    new_color: str = DEFAULT_NEW_COLOR
    old_color: str = DEFAULT_OLD_COLOR
    mark_color: str = DEFAULT_MARK_COLOR

    def comparison(self):
        return ComparisonOptions(exclude=self.excluded,
                                 experimental_dimensions=os.getenv("PLANCHECK_EXPERIMENTAL_DIMENSIONS") == "1")

    def export(self):
        return PdfExportOptions(self.new_color, self.old_color, self.plan_mode, self.hidden)

@dataclass(frozen=True)
class LayerSelection:
    excluded: frozenset[str | None] = frozenset()
    removed_before: frozenset[LayerId] = frozenset()
    removed_after: frozenset[LayerId] = frozenset()


def build_result(before, after, destination, prefs, *, show_new=True, show_old=True, details=True,
                 layers=LayerSelection()):
    destination = Path(destination)
    export = replace(prefs.export(), show_new_marks=show_new, show_old_marks=show_old)
    if layers == LayerSelection():
        report = export_pdf_result(
            before, after, destination, prefs.comparison(), export, collect_comparisons=details,
        )
        return report, page_sizes(destination)
    protect_pdf_inputs(destination, before, after)
    with TemporaryDirectory(prefix="layer-", dir=destination.parent) as directory:
        work = Path(directory)
        cache = {}

        def copy_without(source, ids):
            key = source, ids
            if key not in cache:
                cache[key] = write_without_layers(source, work / f"{len(cache)}.pdf", ids)
            return cache[key]

        def comparison_input(source, removed):
            if not layers.excluded:
                return copy_without(source, removed)
            with pikepdf.open(source) as pdf:
                excluded = {layer.key for layer in read_layers(pdf) if layer.filter_key in layers.excluded}
            if None in layers.excluded:
                excluded.add(UNASSIGNED_LAYER)
            return copy_without(source, removed | excluded)

        base = copy_without(after, layers.removed_after)
        report = export_pdf_result(
            comparison_input(before, layers.removed_before),
            comparison_input(after, layers.removed_after),
            destination, prefs.comparison(), export,
            collect_comparisons=details, output_base=base,
        )
    return report, page_sizes(destination)


def save_result(source, destination, inputs):
    destination = Path(destination)
    protect_pdf_inputs(destination, *inputs, source)
    with NamedTemporaryFile(dir=destination.parent, suffix=".pdf", delete=False) as temporary:
        staging = Path(temporary.name)
    try:
        copyfile(source, staging)
        os.replace(staging, destination)
    finally:
        staging.unlink(missing_ok=True)
