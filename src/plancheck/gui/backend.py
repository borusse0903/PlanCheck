"""Adapter für PDFium und die PlanCheck-Engine. Aufrufe laufen im Worker."""

from dataclasses import dataclass, replace
from math import isfinite, sqrt
import os
from pathlib import Path
from shutil import copyfile
from tempfile import NamedTemporaryFile, TemporaryDirectory

import pikepdf
import pypdfium2
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF

from ..compare import ComparisonOptions
from ..extract import _pdfium_lock
from ..pdf_export import (
    DEFAULT_NEW_COLOR, DEFAULT_OLD_COLOR, PdfExportOptions, export_pdf_result, protect_pdf_inputs,
)
from ..pdf_layers import UNASSIGNED_LAYER, LayerId, PdfLayer, read_layers, write_without_layers
from ..plan_frame import source_frames

from .picking import DimensionAnnotationSelection, LineSelection, ObjectGroupSelection, highlight_object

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
    has_frame: bool = False


def inspect_plan(path):
    with pikepdf.open(path) as document:
        scales = tuple(float(page.obj.get("/UserUnit", 1)) for page in document.pages)
        layers = read_layers(document, include_unassigned=True)
    return PlanInfo(page_sizes(path, scales), layers, any(page.elements for page in source_frames(path).pages))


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


def render_region(path, index, size, region, scale, *, grayscale=False, selected=None):
    x, y, width, height = region
    scale = min(scale, sqrt(PREVIEW_PIXEL_BUDGET / (width * height)), 16)
    crop = (x, size.height - y - height, size.width - x - width, y)
    crop = tuple(max(0.0, value) for value in crop)
    with _pdfium_lock, pypdfium2.PdfDocument(path) as document:
        page = document[index]
        try:
            line = selected if isinstance(selected, LineSelection) else None
            quad = None
            if isinstance(selected, DimensionAnnotationSelection):
                quad = selected.quad
            elif isinstance(selected, ObjectGroupSelection):
                for ref in selected.object_paths:
                    highlight_object(page, ref)
            elif selected and line is None:
                quad = highlight_object(page, selected)
            bitmap = page.render(scale=scale, crop=crop)
            try:
                pixels = bitmap.to_pil()
                if grayscale and (not selected or line is not None):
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
                    position = bitmap.get_posconv(page)
                    painter = QPainter(image)
                    pen = QPen(QColor("#e60000"), 2)
                    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                    painter.setPen(pen)
                    for a, b in line.segments:
                        start, end = QPointF(*position.to_bitmap(*a)), QPointF(*position.to_bitmap(*b))
                        if start == end:
                            painter.drawPoint(start)
                        else:
                            painter.drawLine(start, end)
                    painter.end()
                if quad:
                    position = bitmap.get_posconv(page)
                    polygon = QPolygonF([QPointF(*position.to_bitmap(*point)) for point in quad])
                    painter = QPainter(image)
                    painter.setPen(QPen(QColor("#e60000"), 2))
                    painter.setBrush(QColor(230, 0, 0, 55))
                    painter.drawPolygon(polygon)
                    painter.end()
                return image
            finally:
                bitmap.close()
        finally:
            page.close()


@dataclass(frozen=True)
class Preferences:
    excluded: frozenset[str] = (ComparisonOptions().exclude - {"hatch"}) | {"image", "area", "text"}
    hidden: frozenset[str] = frozenset()
    plan_mode: str = "original"
    new_color: str = DEFAULT_NEW_COLOR
    old_color: str = DEFAULT_OLD_COLOR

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
