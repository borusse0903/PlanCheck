"""Adapter für PDFium und die PlanCheck-Engine. Aufrufe laufen im Worker."""

from collections import Counter
from dataclasses import dataclass, replace
from math import sqrt
import os
from pathlib import Path
from shutil import copyfile
from tempfile import NamedTemporaryFile

import pikepdf
import pypdfium2
from PySide6.QtGui import QImage

from ..compare import ComparisonOptions
from ..extract import _pdfium_lock, analyze_pdf
from ..pdf_export import PdfExportOptions, export_pdf_result, protect_pdf_inputs

PREVIEW_PIXEL_BUDGET = 3_200_000


@dataclass(frozen=True)
class PageSize:
    width: float
    height: float
    user_unit: float


@dataclass(frozen=True)
class PlanInfo:
    sizes: tuple[PageSize, ...]
    counts: dict


def inspect_plan(path):
    document = analyze_pdf(path, include_clips=False)
    scales = tuple(page.user_unit for page in document.pages)
    sizes = page_sizes(path, scales)
    counts = Counter()
    for page in document.pages:
        for element in page.elements:
            if element.kind != "path":
                counts[element.kind] += 1
                continue
            if element.style.fill_rule:
                counts["area"] += 1
            if element.stroked:
                counts["line"] += int(any(segment.kind == "line" for segment in element.segments))
                counts["curve"] += int(any(segment.kind == "cubic" for segment in element.segments))
    return PlanInfo(sizes, dict(counts))


def page_sizes(path, scales=None):
    if scales is None:
        with pikepdf.open(path) as document:
            scales = tuple(float(page.obj.get("/UserUnit", 1)) for page in document.pages)
    with _pdfium_lock, pypdfium2.PdfDocument(path) as document:
        if not len(document):
            raise ValueError("Das PDF enthält keine Seiten.")
        return tuple(PageSize(*document.get_page_size(index), scale) for index, scale in enumerate(scales))


def render_region(path, index, size, region, scale):
    x, y, width, height = region
    scale = min(scale, sqrt(PREVIEW_PIXEL_BUDGET / (width * height)), 16)
    crop = (x, size.height - y - height, size.width - x - width, y)
    crop = tuple(max(0.0, value) for value in crop)
    with _pdfium_lock, pypdfium2.PdfDocument(path) as document:
        page = document[index]
        try:
            bitmap = page.render(scale=scale, crop=crop)
            try:
                pixels = bitmap.to_pil().convert("RGB")
                return QImage(
                    pixels.tobytes(), pixels.width, pixels.height, pixels.width * 3,
                    QImage.Format.Format_RGB888,
                ).copy()
            finally:
                bitmap.close()
        finally:
            page.close()


@dataclass(frozen=True)
class Preferences:
    excluded: frozenset[str] = frozenset()
    hidden: frozenset[str] = frozenset()
    plan_mode: str = "original"
    new_color: str = "#D32F2F"
    old_color: str = "#B69200"

    def comparison(self):
        return ComparisonOptions(exclude=self.excluded)

    def export(self):
        return PdfExportOptions(self.new_color, self.old_color, self.plan_mode, self.hidden)

    def with_type(self, kind, excluded, hide=False):
        return replace(
            self,
            excluded=(self.excluded | {kind}) if excluded else (self.excluded - {kind}),
            hidden=(self.hidden | {kind}) if excluded and hide else (self.hidden - {kind}),
        )


def build_result(before, after, destination, prefs, *, show_new=True, show_old=True, details=True):
    export = replace(prefs.export(), show_new_marks=show_new, show_old_marks=show_old)
    report = export_pdf_result(
        before, after, destination, prefs.comparison(), export, collect_comparisons=details,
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
