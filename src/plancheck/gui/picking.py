"""PDFium hit testing in the coordinate system of the displayed page."""

from ctypes import c_double, c_float, c_int
from dataclasses import dataclass
from functools import lru_cache
from io import BytesIO
from math import hypot
from pathlib import Path

import pikepdf
import pypdfium2 as pdfium
from pypdfium2 import raw
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QPainterPath, QPolygonF

from shapely.geometry import LineString, Point

from ..extract import analyze_pdf, _clip_paths, _color, _mark_string, _pdfium_lock, _segments
from ..model import Affine, PathElement
from ..normalize import normalize_page, _sheet_transform
from ..pdf_content import instruction
from ..pdf_layers import read_layers
from ..plan_frame import detect_frame


def _path(segments):
    path = QPainterPath()
    for segment in segments:
        points = tuple(QPointF(x, y) for x, y in segment.points)
        if segment.kind == "move":
            path.moveTo(*points)
        elif segment.kind == "line":
            path.lineTo(*points)
        else:
            path.cubicTo(*points)
        if segment.closes_subpath:
            path.closeSubpath()
    return path


def _tag_object_layers(pdf, page):
    visited = set()

    def rewrite(owner, resources):
        objects = resources.get("/XObject", {})
        properties = pikepdf.Dictionary(resources.get("/Properties", {}))
        output = []
        changed = False
        for item in pikepdf.parse_content_stream(owner):
            if str(item.operator) == "Do":
                node = objects.get(str(item.operands[0]))
                if node is not None:
                    if node.get("/Subtype") == pikepdf.Name.Form and node.objgen not in visited:
                        visited.add(node.objgen)
                        rewrite(node, node.get("/Resources", resources))
                    layer = node.get("/OC")
                    if layer is not None and layer.get("/Type") == pikepdf.Name.OCG:
                        number = len(properties)
                        while f"/PCPick{number}" in properties:
                            number += 1
                        name = f"/PCPick{number}"
                        properties[name] = layer
                        output.extend((instruction("BDC", pikepdf.Name.OC, pikepdf.Name(name)),
                                       item, instruction("EMC")))
                        changed = True
                        continue
            output.append(item)
        if changed:
            updated = pikepdf.Dictionary(resources)
            updated.Properties = properties
            if isinstance(owner, pikepdf.Page):
                owner.Contents = pdf.make_stream(pikepdf.unparse_content_stream(output))
            else:
                owner.write(pikepdf.unparse_content_stream(output))
            owner.Resources = updated

    if "/Contents" in page.obj:
        rewrite(page, page.resources)


def _layer_name(obj, inherited, layers):
    local = None
    for index in reversed(range(raw.FPDFPageObj_CountMarks(obj))):
        mark = raw.FPDFPageObj_GetMark(obj, index)
        if _mark_string(raw.FPDFPageObjMark_GetName, mark) == "OC":
            tag = _mark_string(raw.FPDFPageObjMark_GetParamStringValue, mark, b"Name")
            if tag in layers:
                name, visible = layers[tag]
                if not visible:
                    return False, inherited
                if local is None:
                    local = name
    return True, inherited if local is None else local


def _hit(page, form, parent, prefix, point, tolerance, layers, inherited=None):
    if len(prefix) >= 32:
        return None
    best = None
    for index, obj in reversed(list(enumerate(page.get_objects(max_depth=1, form=form)))):
        left, bottom, right, top = parent.bounds(obj.get_bounds())
        if not (left - tolerance <= point.x() <= right + tolerance
                and bottom - tolerance <= point.y() <= top + tolerance):
            continue
        visible, name = _layer_name(obj, inherited, layers)
        if not visible or any(not _path(clip).contains(point) for clip in _clip_paths(obj, parent) if clip):
            continue
        path = (*prefix, index)
        transform = parent.compose(Affine(*obj.get_matrix().get()))
        if obj.type == raw.FPDF_PAGEOBJ_FORM:
            found = _hit(page, obj, transform, path, point, tolerance, layers, name)
            if found is None:
                continue
        elif obj.type == raw.FPDF_PAGEOBJ_PATH:
            segments = tuple(_segments(obj, transform))
            geometry = _path(segments)
            fill, stroke, width = c_int(), c_int(), c_float()
            if not raw.FPDFPath_GetDrawMode(obj, fill, stroke):
                continue
            geometry.setFillRule(Qt.FillRule.WindingFill if fill.value == raw.FPDF_FILLMODE_WINDING
                                 else Qt.FillRule.OddEvenFill)
            if stroke.value:
                raw.FPDFPageObj_GetStrokeWidth(obj, width)
                radius = width.value / 2 * max(hypot(transform.a, transform.b), hypot(transform.c, transform.d))
                distance = _stroke_distance(geometry, segments, point, raw.FPDFPageObj_GetLineCap(obj))
                if distance <= radius + tolerance:
                    found = (False, max(0.0, distance - radius), distance, path, name, radius + tolerance)
                elif fill.value and geometry.contains(point):
                    found = (True, 0.0, 0.0, path, name, None)
                else:
                    continue
            elif fill.value and geometry.contains(point):
                found = (True, 0.0, 0.0, path, name, None)
            else:
                continue
        elif obj.type in (raw.FPDF_PAGEOBJ_TEXT, raw.FPDF_PAGEOBJ_IMAGE):
            if obj.type == raw.FPDF_PAGEOBJ_TEXT and raw.FPDFTextObj_GetTextRenderMode(obj) in (3, 7):
                continue
            quad = QPolygonF([QPointF(*parent.apply(vertex)) for vertex in obj.get_quad_points()])
            if not quad.containsPoint(point, Qt.FillRule.OddEvenFill):
                continue
            found = (False, 0.0, 0.0, path, name, None)
        else:
            continue
        # Fill interiors are a fallback. Keep paint order on equal hits,
        # except that competing strokes are ranked by centerline distance.
        if (best is None or found[:2] < best[:2]
                or (found[:2] == best[:2] and found[5] is not None and best[5] is not None
                    and found[2] < best[2])):
            best = found
    return best


def _stroke_distance(geometry, segments, point, cap):
    target = Point(point.x(), point.y())
    distances = [
        LineString([(vertex.x(), vertex.y()) for vertex in polygon]).distance(target)
        for polygon in geometry.toSubpathPolygons() if len(polygon) > 1
    ]
    if cap == 1 and segments:
        dot = segments[0].points[0]
        if all(vertex == dot for segment in segments for vertex in segment.points):
            distances.append(target.distance(Point(dot)))
    return min(distances, default=float("inf"))


@dataclass(frozen=True)
class LineSelection:
    segments: tuple[tuple[tuple[float, float], tuple[float, float]], ...]


@dataclass(frozen=True)
class ObjectGroupSelection:
    object_paths: tuple[tuple[int, ...], ...]


@dataclass(frozen=True)
class FrameSelection(ObjectGroupSelection):
    pass


@lru_cache(maxsize=4)
def _group_selections(source, index, modified, size):
    page, = analyze_pdf(source, page_index=index).pages
    sheet_to_pdf = _sheet_transform(page).inverse()
    primitives, _ = normalize_page(page, frozenset({"line", "curve", "dimension", "hatch", "text"}), .1)
    compound_paths = {
        element.object_path for element in page.elements
        if isinstance(element, PathElement)
        and element.style.dash_array == ()
        and sum(segment.kind != "move" for segment in element.segments) > 1
    }
    lines, objects = {}, {}
    frame = detect_frame(page)
    if frame:
        refs = tuple(element.object_path for element in frame)
        selection = FrameSelection(refs)
        objects.update((ref, selection) for ref in refs)
    for item in primitives:
        if item.kind == "hatch" and item.partial_object_paths:
            points = [point[0] for _, point in item.vector]
            pieces = zip(points[::2], points[1::2])
        elif item.kind in {"dimension", "hatch"} or (item.kind == "text" and len(item.object_paths) > 1):
            selection = ObjectGroupSelection(item.object_paths)
            objects.update((ref, selection) for ref in item.object_paths)
            continue
        elif item.kind == "curve" and (len(item.object_paths) > 1
                                     or compound_paths.intersection(item.object_paths)
                                     or item.properties.get("circle")):
            points = tuple(item.geometry.coords)
            pieces = zip(points, points[1:])
        elif item.kind != "line":
            continue
        elif (not item.pattern_inferred and len(item.object_paths) < 2
              and not compound_paths.intersection(item.object_paths)):
            continue
        elif item.pattern_inferred:
            points = [point[0] for _, point in item.vector]
            pieces = zip(points[::2], points[1::2])
        else:
            geometry = item.comparison_geometry
            parts = (geometry,) if geometry.geom_type == "LineString" else geometry.geoms
            pieces = ((a, b) for part in parts for a, b in zip(part.coords, list(part.coords)[1:]))
        selection = LineSelection(tuple((sheet_to_pdf.apply(a), sheet_to_pdf.apply(b)) for a, b in pieces))
        for ref in item.object_paths:
            lines.setdefault(ref, []).append(selection)
    return lines, objects


def pick_element(source, index, position, tolerance):
    source = Path(source)
    layers = {}
    tagged_source = source
    with pikepdf.open(source) as structure:
        for number, layer in enumerate(read_layers(structure)):
            # PDFium's mark getter can lose non-ASCII PDF string characters.
            tag = f"PCPick{number}"
            structure.get_object(layer.key).Name = pikepdf.String(tag)
            layers[tag] = (layer.name, layer.visible)
        if layers:
            _tag_object_layers(structure, structure.pages[index])
            buffer = BytesIO()
            structure.save(buffer)
            tagged_source = buffer.getvalue()
    with _pdfium_lock, pdfium.PdfDocument(tagged_source) as document:
        page = document[index]
        try:
            x, y = c_double(), c_double()
            steps = 100_000
            if not raw.FPDF_DeviceToPage(page, 0, 0, steps, steps, 0,
                                         round(position[0] * steps), round(position[1] * steps), x, y):
                return None
            hit = _hit(page, None, Affine(), (), QPointF(x.value, y.value), tolerance, layers)
        finally:
            page.close()
    if hit is None:
        return None
    _, _, _, path, layer, stroke_limit = hit
    stat = source.stat()
    lines, objects = _group_selections(source, index, stat.st_mtime_ns, stat.st_size)
    if stroke_limit is not None:
        groups = lines.get(path, ())
        if groups:
            point = Point(x.value, y.value)
            distances = [(min(LineString(segment).distance(point) for segment in group.segments), group)
                         for group in groups]
            distances.sort(key=lambda pair: pair[0])
            distance, group = distances[0]
            if distance <= stroke_limit:
                return group, layer
    if path in objects:
        selection = objects[path]
        return selection, None if isinstance(selection, FrameSelection) else layer
    return path, layer


def highlight_object(page, object_path):
    """Change paint on the live PDFium object, or return an image quad for the preview overlay."""
    form = None
    parent = Affine()
    for depth, index in enumerate(object_path):
        count = raw.FPDFPage_CountObjects(page) if form is None else raw.FPDFFormObj_CountObjects(form)
        if index >= count:
            return None
        obj = raw.FPDFPage_GetObject(page, index) if form is None else raw.FPDFFormObj_GetObject(form, index)
        if not obj:
            return None
        kind = raw.FPDFPageObj_GetType(obj)
        if depth + 1 < len(object_path):
            if kind != raw.FPDF_PAGEOBJ_FORM:
                return None
            matrix = raw.FS_MATRIX()
            if not raw.FPDFPageObj_GetMatrix(obj, matrix):
                return None
            parent = parent.compose(Affine(matrix.a, matrix.b, matrix.c, matrix.d, matrix.e, matrix.f))
            form = obj
    if kind == raw.FPDF_PAGEOBJ_IMAGE:
        quad = raw.FS_QUADPOINTSF()
        if raw.FPDFPageObj_GetRotatedBounds(obj, quad):
            return [parent.apply((getattr(quad, f"x{i}"), getattr(quad, f"y{i}"))) for i in range(1, 5)]
    if kind in (raw.FPDF_PAGEOBJ_PATH, raw.FPDF_PAGEOBJ_TEXT):
        for getter, setter in (
            (raw.FPDFPageObj_GetStrokeColor, raw.FPDFPageObj_SetStrokeColor),
            (raw.FPDFPageObj_GetFillColor, raw.FPDFPageObj_SetFillColor),
        ):
            color = _color(getter, obj)
            if color is not None:
                setter(obj, 230, 0, 0, color[3])
    return None
