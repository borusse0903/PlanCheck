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


def grouped_paints(pdf, document, kinds, *, frames=None):
    """Map recognized page-level groups to their PDF paint instructions."""
    from collections import Counter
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
    frames = frames or {}
    for index, model in enumerate(document.pages):
        inspected = kinds | {"line", "area"} if "curve" in kinds else kinds
        if "hatch" in kinds:
            inspected |= {"line", "curve", "area"}
        primitives = normalize_page(model, inspected, 0.1, ignore_colors=True)[0] if kinds else ()
        other_refs = {ref for item in primitives if item.kind != "hatch" for ref in item.object_paths}
        groups = {
            ref[0]: group.kind for group in primitives for ref in group.object_paths
            if (group.kind == "dimension" or (group.kind == "hatch" and group.fill_rule is None)
                or (group.kind == "axis" and all(len(path) == 1 for path in group.object_paths)))
            if ref not in group.partial_object_paths or ref not in other_refs
        }
        groups.update((item.object_path[0], "frame") for item in frames.get(index, ()))
        if "curve" in kinds:
            counts = Counter(ref for item in primitives for ref in item.object_paths)
            for group in primitives:
                if (group.kind == "curve" and any(op == "l" for op, _ in group.vector)
                        and (group.properties.get("circle") or group.properties.get("revision_cloud"))
                        and all(len(ref) == 1 and counts[ref] == 1 for ref in group.object_paths)):
                    groups.update((ref[0], "curve") for ref in group.object_paths)
        if not groups:
            continue
        selected[index] = groups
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
                    tag = f"PCGroupSource{number}"
                    tagged_ops[index][tag] = number
                    output.insert(path_start, instruction("BMC", pikepdf.Name("/" + tag)))
                    output.extend((item, instruction("EMC")))
                    path_start = None
                    continue
                path_start = None
            if op in {"Tj", "TJ", "'", '"'}:
                tag = f"PCGroupSource{number}"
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
            model.update((element.object_path[0], element) for element in frames.get(index, ()))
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
                            raise ValueError("PDF-Objektadressen der Elementgruppe konnten nicht bestätigt werden.")
            finally:
                page.close()
            page_paints = {}
            for kind in set(objects.values()):
                addresses = {address for address, group in objects.items() if group == kind}
                operations = {number for number, refs in by_number.items() if refs <= addresses}
                mapped = set().union(*(by_number[number] for number in operations))
                if mapped != addresses:
                    raise ValueError("Eine Elementgruppe teilt sich PDF-Zeichenoperationen mit anderen Elementen.")
                page_paints.update((number, kind) for number in operations)
            paints[index] = page_paints
    return paints
