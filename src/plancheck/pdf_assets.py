"""Gezielter Zugriff auf referenzierte PDFium-Objekte für die Ergebniszeichnung."""

from dataclasses import dataclass

import pypdfium2 as pdfium
from pypdfium2 import raw
from shapely.geometry import Polygon

from .extract import _pdfium_lock, _read_segments
from .model import Affine
from .normalize import _sheet_transform


@dataclass
class ReplayAssets:
    clips: dict
    images: dict


def _object_clips(obj, transform, warnings):
    handle = raw.FPDFPageObj_GetClipPath(obj)
    paths = []
    for index in range(max(0, raw.FPDFClipPath_CountPaths(handle))):
        segments = tuple(_read_segments(
            raw.FPDFClipPath_CountPathSegments(handle, index),
            lambda part: raw.FPDFClipPath_GetPathSegment(handle, index, part),
            transform,
        ))
        if not segments:
            paths.append(())
            continue
        # PDFium exposes the points but not the clip winding rule. For a simple
        # linear contour, the two PDF winding rules give the same result.
        points = [segment.points[0] for segment in segments if segment.kind != "cubic"]
        if (
            sum(segment.kind == "move" for segment in segments) != 1
            or len(points) != len(segments)
            or len(points) < 3
            or not Polygon(points).is_valid
        ):
            warnings.add("Komplexer Clip-Pfad einer Änderungsmarkierung nicht übernommen")
            continue
        paths.append(segments)
    return tuple(paths)


def _read_image(obj):
    bitmap = obj.get_bitmap()
    try:
        image = bitmap.to_pil().convert("RGBA")
        return image.size, image.convert("RGB").tobytes(), image.getchannel("A").tobytes()
    finally:
        bitmap.close()


def read_assets(path, model, requested, image_requests, warnings):
    result = ReplayAssets({}, {})
    if not requested:
        return result
    with _pdfium_lock, pdfium.PdfDocument(path) as document:
        for page_index, object_paths in requested.items():
            page = document[page_index]
            page_warnings = set()
            try:
                prefixes = {ref[:length] for ref in object_paths for length in range(1, len(ref) + 1)}
                if not prefixes:
                    continue
                pending = set(object_paths)

                def walk(form, prefix, parent, ancestor_clips):
                    objects = page.get_objects(max_depth=1, form=form, level=len(prefix))
                    for index, obj in enumerate(objects):
                        ref = (*prefix, index)
                        if ref not in prefixes:
                            continue
                        try:
                            clips = ancestor_clips + _object_clips(obj, parent, page_warnings)
                            if obj.type == raw.FPDF_PAGEOBJ_FORM:
                                matrix = parent.compose(Affine(*obj.get_matrix().get()))
                                walk(obj, ref, matrix, clips)
                                continue
                            result.clips[page_index, ref] = clips
                            pending.remove(ref)
                            if ref in image_requests.get(page_index, ()) and obj.type == raw.FPDF_PAGEOBJ_IMAGE:
                                result.images[page_index, ref] = _read_image(obj)
                        except (pdfium.PdfiumError, OSError, ValueError) as error:
                            page_warnings.add(f"{ref}: Vektor- oder Bildressource nicht übernommen: {error}")

                walk(None, (), _sheet_transform(model.pages[page_index]), ())
                if pending:
                    page_warnings.add(f"{len(pending)} Objektpfade für Clipping nicht aufgelöst")
            finally:
                page.close()
            warnings.extend(f"Seite {page_index + 1}: {item}" for item in sorted(page_warnings))
    return result
