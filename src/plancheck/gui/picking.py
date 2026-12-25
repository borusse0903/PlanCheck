"""PDFium hit testing in the coordinate system of the displayed page."""

from array import array
from contextlib import contextmanager
from ctypes import c_double, c_float, c_int, c_ubyte, c_void_p, cast
from dataclasses import dataclass, field, replace
from decimal import Decimal
from functools import lru_cache
from io import BytesIO
from itertools import chain
from math import ceil, floor, hypot, isfinite
from pathlib import Path
from threading import Lock

import pikepdf
import pypdfium2 as pdfium
from pypdfium2 import raw
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QPainterPath, QPolygonF

from shapely.geometry import LineString, MultiPoint, Point

from .arc_picking import chord_arcs
from ..axes import axis_groups
from ..axis_trains import trains
from .dimension_ocr import check_drawn_dimension
from .dimension_picking import drawn_dimensions
from .dimension_values import LabelEvidence, check_measurements
from .hatch_picking import HatchIndex
from .pattern_picking import PatternIndex

from ..extract import analyze_pdf, _clip_paths, _color, _mark_string, _pdfium_lock, _segments
from ..model import Affine, PathElement, TextElement
from ..normalize import normalization_stages, _sheet_transform, _styles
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

    def needs_marks(resources, seen):
        for node in resources.get("/XObject", {}).values():
            if node.get("/OC") is not None:
                return True
            if node.get("/Subtype") == pikepdf.Name.Form and node.objgen not in seen:
                seen.add(node.objgen)
                if needs_marks(node.get("/Resources", resources), seen):
                    return True
        return False

    if "/Contents" in page.obj and needs_marks(page.resources, set()):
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


def _cells(left, bottom, right, top):
    # Keep page-spanning objects in a separate list to bound duplication.
    xs = range(floor(left / 32), floor(right / 32) + 1)
    ys = range(floor(bottom / 32), floor(top / 32) + 1)
    if len(xs) * len(ys) > 32:
        return None
    return ((x, y) for x in xs for y in ys)


def _nearby(page, form, point, tolerance, grid, parent=Affine()):
    if grid is None:
        yield from reversed(list(enumerate(page.get_objects(max_depth=1, form=form))))
        return
    # Only integer indices survive closing PDFium. Build under _pdfium_lock.
    if form is None:
        count = raw.FPDFPage_CountObjects(page)
        owner, get = page, raw.FPDFPage_GetObject
    else:
        count = raw.FPDFFormObj_CountObjects(form)
        owner, get = form, raw.FPDFFormObj_GetObject
    if count < 0:
        raise pdfium.PdfiumError("Objektanzahl fehlt")
    if grid.get("count") != count:
        scale = grid.get("mm_per_unit")
        grid.clear()
        if scale is not None:
            grid["mm_per_unit"] = scale
        from ..preview_native import root_boxes
        boxes = root_boxes(page, count, raw) if form is None else None
        if boxes is not None:
            grid["boxes"] = boxes
        bounds = [c_float() for _ in range(4)]
        for index in range(count if boxes is None else 0):
            obj = get(owner, index)
            if not obj:
                raise pdfium.PdfiumError("Seitenobjekt fehlt")
            cells = None
            if raw.FPDFPageObj_GetBounds(obj, *bounds):
                values = [v.value for v in bounds]
                if all(map(isfinite, values)):
                    if form is not None:
                        values = parent.bounds(values)
                    if all(map(isfinite, values)):
                        cells = _cells(*values)
            for cell in cells if cells is not None else (None,):
                if cell not in grid:
                    grid[cell] = array("I")
                grid[cell].append(index)
        grid["count"] = count
    x, y = point.x(), point.y()
    cells = _cells(x - tolerance, y - tolerance, x + tolerance, y + tolerance)
    if cells is None:
        indices = reversed(range(count))
    else:
        if "boxes" in grid:
            import numpy as np
            corners = list(cells)
            if not corners:
                return
            (left, bottom), (right, top) = corners[0], corners[-1]
            boxes, wide = grid["boxes"]
            x0, y0, x1, y1 = boxes.T
            mask = wide | ((x0 <= right) & (x1 >= left) & (y0 <= top) & (y1 >= bottom))
            for index in np.flatnonzero(mask)[::-1].tolist():
                yield index, pdfium.PdfObject(get(owner, index), page=page, pdf=page.pdf)
            return
        nearby = set(grid.get(None, ()))
        for cell in cells:
            nearby.update(grid.get(cell, ()))
        indices = sorted(nearby, reverse=True)
    for index in indices:
        yield index, pdfium.PdfObject(get(owner, index), page=page, pdf=page.pdf, container=form)


def _hit(page, form, parent, prefix, point, tolerance, layers, inherited=None, candidates=None, grid=None):
    if len(prefix) >= 32:
        return None
    best = None
    for index, obj in _nearby(page, form, point, tolerance, grid, parent):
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
            # A reused form can appear with a different parent transform.
            child = grid.setdefault(path, {}) if grid is not None else None
            found = _hit(page, obj, transform, path, point, tolerance, layers, name, candidates, child)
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
        if candidates is not None and obj.type != raw.FPDF_PAGEOBJ_FORM:
            if obj.type == raw.FPDF_PAGEOBJ_TEXT:
                candidates.append((found, obj))
            elif obj.type == raw.FPDF_PAGEOBJ_PATH and (found[0] or found[2] <= .05):
                candidates.append((found, None))
                if found[0] and not prefix and grid is not None:
                    # Both axis classifiers accept filled paths only as terminal
                    # dots up to 0.3 mm. Keep them in the normal hit ordering.
                    span = max(right-left, top-bottom)
                    if span * grid.get("mm_per_unit", 0) > .300001:
                        grid.setdefault("background", set()).add(path)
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
    if cap == 1:
        start = None
        for segment in segments:
            if segment.kind == "move":
                start = segment.points[0]
            elif start is not None:
                if all(vertex == start for vertex in segment.points):
                    distances.append(target.distance(Point(start)))
                start = segment.points[-1]
    return min(distances, default=float("inf"))


@dataclass(frozen=True)
class DimensionAnnotationSelection:
    bounds: tuple[float, float, float, float]

    @property
    def quad(self):
        left, bottom, right, top = self.bounds
        return ((left, bottom), (right, bottom), (right, top), (left, top))


def _dimension_annotations(page):
    annotations = page.obj.get("/Annots")
    if not isinstance(annotations, pikepdf.Array):
        return
    for annotation in reversed(annotations):
        if (not isinstance(annotation, pikepdf.Dictionary)
                or annotation.get("/Subtype") != pikepdf.Name.Line
                or annotation.get("/IT") != pikepdf.Name.LineDimension):
            continue
        flags = annotation.get("/F", 0)
        if isinstance(flags, int) and flags & (
            raw.FPDF_ANNOT_FLAG_INVISIBLE | raw.FPDF_ANNOT_FLAG_HIDDEN | raw.FPDF_ANNOT_FLAG_NOVIEW
        ):
            continue
        rect = annotation.get("/Rect")
        if (isinstance(rect, pikepdf.Array) and len(rect) == 4
                and all(isinstance(value, (int, float, Decimal)) for value in rect)):
            x0, y0, x1, y1 = map(float, rect)
            if all(map(isfinite, (x0, y0, x1, y1))) and x0 != x1 and y0 != y1:
                yield DimensionAnnotationSelection((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))


@dataclass(frozen=True)
class LineSelection:
    segments: tuple[tuple[tuple[float, float], tuple[float, float]], ...]
    stroke_paints: tuple[tuple[float, int, int], ...] = field(default=(), kw_only=True)


def _stroke_paint(segment, source):
    a, b = segment
    direction = b[0] - a[0], b[1] - a[1]
    style = source.style
    width = _styles(style, source, 1, direction).get("stroke_width_mm")
    return width or 0., style.line_cap or 0, style.line_join or 0


def _selection_paint(segment, refs, paths):
    source = next((paths[ref] for ref in refs if ref in paths), None)
    return (0., 0, 0) if source is None else _stroke_paint(segment, source)


@dataclass(frozen=True)
class ArcSelection(LineSelection):
    pass


@dataclass(frozen=True)
class PatternSelection(LineSelection):
    object_paths: tuple[tuple[int, ...], ...]


@dataclass(frozen=True)
class DrawnDimensionSelection(LineSelection):
    stations: tuple[float, ...]
    measurement_checks: tuple = ()


@dataclass(frozen=True)
class _LegacyPatternSelection(LineSelection):
    pass


@dataclass(frozen=True)
class _HatchStripSelection(LineSelection):
    pass


@dataclass(frozen=True)
class ObjectGroupSelection:
    object_paths: tuple[tuple[int, ...], ...]


@dataclass(frozen=True)
class NativeHatchSelection:
    object_paths: tuple[tuple[int, ...], ...]


@dataclass(frozen=True)
class AxisSelection(ObjectGroupSelection):
    pass


@dataclass(frozen=True)
class NativeDimensionSelection(ObjectGroupSelection):
    measurement_checks: tuple = ()


@dataclass(frozen=True)
class NativeDimensionInkSelection(LineSelection):
    text_paths: tuple[tuple[int, ...], ...]
    measurement_checks: tuple = ()


@dataclass(frozen=True)
class FrameSelection(ObjectGroupSelection):
    pass


@dataclass(frozen=True)
class VectorLabelSelection(ObjectGroupSelection):
    pass


def _vector_label_selections(page, sheet):
    # Some CAD exporters draw lettering as consecutive, short pen strokes.
    # Require a narrow row with multiple shaped paths before selecting it as a label.
    run = []
    left = bottom = right = top = 0.0
    shaped_paths = 0
    previous = None
    for element in chain(page.elements, (None,)):
        candidate = (
            isinstance(element, PathElement) and element.stroked
            and element.style.fill_rule is None and element.style.dash_array == ()
            and element.style.line_cap == 1 and element.style.stroke_rgba
            and element.style.stroke_rgba[-1] > 0
        )
        if candidate:
            x0, y0, x1, y1 = sheet.bounds(element.bounds)
            candidate = x1 - x0 <= 5 and y1 - y0 <= 5
        follows = (
            candidate and run and element.object_path[:-1] == previous.object_path[:-1]
            and element.object_path[-1] == previous.object_path[-1] + 1
            and element.layer_name == previous.layer_name and element.style == previous.style
            and element.clip_paths == previous.clip_paths and element.transform == previous.transform
            and right - 2 <= x0 <= right + .9
            and min(top, y1) >= max(bottom, y0) - .35
            and max(top, y1) - min(bottom, y0) <= 5
        )
        if not follows:
            if len(run) >= 5 and shaped_paths >= 2 and right - left >= 2 * (top - bottom):
                yield VectorLabelSelection(tuple(run))
            run = []
            shaped_paths = 0
        if not candidate:
            continue
        if run:
            left, bottom, right, top = min(left, x0), min(bottom, y0), max(right, x1), max(top, y1)
        else:
            left, bottom, right, top = x0, y0, x1, y1
        run.append(element.object_path)
        previous = element
        if len(element.segments) >= 4:
            points = [sheet.apply(point) for segment in element.segments for point in segment.points]
            if MultiPoint(points).convex_hull.area >= .15:
                shaped_paths += 1


def _native_dimension_selection(item, texts, sheet, paths):
    coordinates = tuple(item.geometry.coords)
    a, b = coordinates[0], coordinates[-1]
    length = hypot(b[0]-a[0], b[1]-a[1])
    if not length:
        return ObjectGroupSelection(item.object_paths)
    ux, uy = (b[0]-a[0])/length, (b[1]-a[1])/length

    def along(point):
        return (point[0]-a[0])*ux + (point[1]-a[1])*uy

    stations = tuple(map(along, coordinates))
    if item.dimension_members:
        inverse = sheet.inverse()
        members = [member for member in item.dimension_members if member.kind == "line"]
        segments = tuple(tuple(map(inverse.apply, member.geometry.coords)) for member in members)
        evidence = []
        for section, refs in enumerate(item.dimension_label_refs):
            if not refs or any(ref not in texts for ref in refs):
                continue
            sources = [texts[ref] for ref in refs]
            centers = []
            for source in sources:
                x0, y0, x1, y1 = sheet.bounds(source.bounds)
                centers.append(along(((x0+x1)/2, (y0+y1)/2)))
            evidence.append(LabelEvidence("".join(source.text.strip() for source in sources),
                                          center=(min(centers)+max(centers))/2,
                                          section_hint=section, source_pdf_text=True))
        return NativeDimensionInkSelection(
            segments, tuple(ref for refs in item.dimension_label_refs for ref in refs),
            check_measurements(stations, evidence),
            stroke_paints=tuple(_selection_paint(segment, member.object_paths, paths)
                                for segment, member in zip(segments, members)),
        )
    evidence = []
    for ref in item.object_paths:
        element = texts.get(ref)
        if element is None:
            continue
        x0, y0, x1, y1 = sheet.bounds(element.bounds)
        center = along(((x0+x1)/2, (y0+y1)/2))
        matches = [i for i, (left, right) in enumerate(zip(stations, stations[1:]))
                   if left < center < right]
        if len(matches) == 1:
            evidence.append(LabelEvidence(element.text, center=center, section_hint=matches[0],
                                          source_pdf_text=True))
    # A legacy text label may be represented by several PDF glyph objects.
    # Only assess unfragmented labels whose stations are uniquely known.
    if len(evidence) == len(stations)-1 and len({label.section_hint for label in evidence}) == len(evidence):
        return NativeDimensionSelection(item.object_paths, check_measurements(stations, evidence))
    return ObjectGroupSelection(item.object_paths)


def _early_labels(groups, texts, frame):
    """Only train labels that cannot be legacy dimension numbers or units."""
    labels = {}
    for members in groups:
        for ref in members:
            if ref in texts and ref not in frame:
                # Legacy dimension_groups only admits m and c as letters.
                # Geometric dimension ink does not override train labels.
                if any(c.isalpha() and c not in "mc" for c in texts[ref].text):
                    labels[ref] = AxisSelection(members)
    return labels


# Set only in the serial worker entry point. Comparison and export use
# independent data, and no document cache survives the worker process.
_strokes = None


class _SelectionPage:
    """Defer normalization for direct, uncontested named axis labels."""

    def __init__(self, page):
        self.lock = Lock()
        sheet = _sheet_transform(page)
        texts = {e.object_path: e for e in page.elements if isinstance(e, TextElement)}
        paths = {e.object_path: e for e in page.elements if isinstance(e, PathElement)}
        groups = tuple(trains(paths, texts, sheet))
        frame = tuple(detect_frame(page) or ())
        self.labels = _early_labels(groups, texts, {e.object_path for e in frame})
        self.pending = (page, sheet, texts, paths, groups, frame)
        self.result = None
        self.stages = None
        self.partial = None
        self.settled = {}

    def _claims(self, pause=False):
        if self.stages is not None or self.pending is None:
            return
        page, sheet, texts, paths, _, frame = self.pending
        stages, self.partial = self.partial, None
        if stages is None:
            if page.frame_paths is None:
                page = replace(page, frame_paths=tuple(e.object_path for e in frame))
            stages = normalization_stages(page, frozenset({"line", "curve", "dimension", "hatch", "text"}),
                                          .1, geometric_dimensions=True, preserve_hatch_segments=True,
                                          reusable=_strokes, cooperative=pause)
        while (claims := next(stages)) is None:
            if pause:
                self.partial = stages
                return "normalizing"
        settled = {}
        for item in claims:
            selection = _native_dimension_selection(item, texts, sheet, paths)
            if isinstance(selection, NativeDimensionSelection):
                for ref in item.object_paths:
                    if ref not in paths or paths[ref].tiling_pattern is None:
                        settled[ref] = selection
        self.settled = settled
        self.stages = stages

    def prepare_claims(self, pause=False):
        with self.lock:
            return self._claims(pause)

    def dimension(self, ref):
        with self.lock:
            self._claims()
            return self.settled.get(ref)

    def complete(self):
        with self.lock:
            if self.pending is not None:
                self._claims()
                stages, self.stages = self.stages, None
                primitives, _ = next(stages)
                stages.close()
                self.result = _complete_selection(*self.pending, primitives)
                self.pending = None
                self.settled.clear()
            return self.result


# Populated only by the serial worker. A foreground fallback takes
# ownership of the same cursor instead of starting extraction twice.
_scans = {}


def _advance_scan(key):
    from ..extract import _analysis_steps
    if key not in _scans:
        if len(_scans) >= 2:
            _scans.pop(next(iter(_scans))).close()
        _scans[key] = _analysis_steps(key[0], page_index=key[1], _serial=True)
    try:
        next(_scans[key])
    except StopIteration as done:
        _scans.pop(key)
        return done.value
    except Exception:
        _scans.pop(key).close()
        raise
    return None


_slicing = False


class ScanPending(Exception):
    """The cache must not publish incomplete pages."""


def extract_slice(source, index):
    global _slicing
    _slicing = True
    try:
        return _selection_page(source, index)
    except ScanPending:
        return None
    finally:
        _slicing = False


@lru_cache(maxsize=2)
def _group_selections(source, index, modified, size, changed, device, inode):
    key = source, index, modified, size, changed, device, inode
    if _slicing:
        document = _advance_scan(key)
        if document is None:
            raise ScanPending
    elif key in _scans:
        document = None
        while document is None:
            document = _advance_scan(key)
    else:
        document = analyze_pdf(source, page_index=index)
    page, = document.pages
    return _SelectionPage(page)


def _complete_selection(page, sheet, texts, paths, groups, frame, primitives):
    sheet_to_pdf = sheet.inverse()
    compound_paths = {
        element.object_path for element in page.elements
        if isinstance(element, PathElement)
        and element.style.dash_array == ()
        and sum(segment.kind != "move" for segment in element.segments) > 1
    }
    lines, objects, dimensions = {}, {}, {}
    if frame:
        refs = tuple(element.object_path for element in frame)
        selection = FrameSelection(refs)
        objects.update((ref, selection) for ref in refs)
    for item in primitives:
        if item.kind == "dimension" and item.dimension_members:
            selection = _native_dimension_selection(item, texts, sheet, paths)
            a, *_, b = item.geometry.coords
            baseline = LineString(tuple(map(sheet_to_pdf.apply, (a, b))))
            ink = {}
            for member in item.dimension_members:
                if member.kind == "line":
                    segment = LineString(tuple(map(sheet_to_pdf.apply, member.geometry.coords)))
                    for ref in member.object_paths:
                        ink.setdefault(ref, []).append(segment)
            for ref, segments in ink.items():
                dimensions.setdefault(ref, []).append((selection, segments, baseline, None))
            objects.update((ref, selection) for ref in selection.text_paths)
            continue
        if item.kind == "hatch" and item.partial_object_paths:
            points = [point[0] for _, point in item.vector]
            pieces = zip(points[::2], points[1::2])
        elif item.kind in {"dimension", "hatch"} or (item.kind == "text" and len(item.object_paths) > 1):
            selection = (_native_dimension_selection(item, texts, sheet, paths) if item.kind == "dimension"
                         else ObjectGroupSelection(item.object_paths))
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
        if item.kind == "hatch":
            selection_type = _HatchStripSelection
        else:
            selection_type = _LegacyPatternSelection if item.pattern_inferred else LineSelection
        segments = tuple((sheet_to_pdf.apply(a), sheet_to_pdf.apply(b)) for a, b in pieces)
        paints = tuple(_selection_paint(segment, item.object_paths, paths) for segment in segments)
        selection = selection_type(segments, stroke_paints=paints)
        for ref in item.object_paths:
            lines.setdefault(ref, []).append(selection)
    for selection in _vector_label_selections(page, sheet):
        if not any(ref in objects for ref in selection.object_paths):
            objects.update((ref, selection) for ref in selection.object_paths)
    axes = dict(axis_groups(paths, texts, sheet))
    for ref, members in axes.items():
        objects.setdefault(ref, AxisSelection(members))
    # This classifier is preview-only. Comparison and export use axis_groups.
    for members in groups:
        selection = AxisSelection(members)
        for ref in members:
            if not isinstance(objects.get(ref), (FrameSelection, NativeDimensionSelection)):
                axes[ref] = members
                objects[ref] = selection
    for element in page.elements:
        if isinstance(element, PathElement) and element.object_path not in objects:
            arcs = []
            for pieces in chord_arcs(element, sheet):
                segments = tuple((sheet_to_pdf.apply(a), sheet_to_pdf.apply(b)) for a, b in pieces)
                arcs.append(ArcSelection(segments, stroke_paints=tuple(_stroke_paint(segment, element)
                                                                       for segment in segments)))
            if arcs:
                lines.setdefault(element.object_path, [])[:0] = arcs
    for group in drawn_dimensions(page, sheet, detailed_labels=True):
        segments = tuple((sheet_to_pdf.apply(mark.start), sheet_to_pdf.apply(mark.end)) for mark in group.segments)
        paints = tuple(_stroke_paint(segment, paths[mark.ref]) for segment, mark in zip(segments, group.segments))
        selection = DrawnDimensionSelection(segments, group.stations, stroke_paints=paints)
        axis = group.axis
        origin = group.baselines[0].start
        coordinate = origin[0] * axis[0] + origin[1] * axis[1]
        baseline = LineString([sheet_to_pdf.apply(tuple(value + (station-coordinate)*direction
                                                       for value, direction in zip(origin, axis)))
                               for station in (group.stations[0], group.stations[-1])])
        by_ref = {}
        for mark, segment in zip(group.segments, segments):
            by_ref.setdefault(mark.ref, []).append(LineString(segment))
        for ref, ink in by_ref.items():
            dimensions.setdefault(ref, []).append((selection, ink, baseline, group))
    native_faces = {item.object_paths[0]: item.comparison_geometry for item in primitives
                    if item.kind == "hatch" and "tiling_pattern" in item.properties and len(item.object_paths) == 1}
    hatches = HatchIndex(page, sheet, native_faces, frozenset(axes))
    return lines, objects, PatternIndex(page, sheet), hatches, sheet_to_pdf, dimensions, paths


def _selection_page(source, index):
    source = Path(source)
    stat = source.stat()
    return _group_selections(source.resolve(), index, stat.st_mtime_ns, stat.st_size, stat.st_ctime_ns,
                             stat.st_dev, stat.st_ino)


def prepare_selection(source, index):
    return _selection_page(source, index).complete()


def _clear_text_pixel(page, obj, x, y):
    """Prove local transparency in a bounded bitmap of the actual text object."""
    if obj.level or raw.FPDFTextObj_GetTextRenderMode(obj) != 0:
        return False
    left, bottom, right, top = obj.get_bounds()
    scale = 32
    width, height = (right - left) * scale, (top - bottom) * scale
    if not (0 < width <= 8192 and 0 < height <= 8192 and width * height <= 2000000):
        return False
    handle = raw.FPDFTextObj_GetRenderedBitmap(page.pdf, page, obj, scale)
    if not handle:
        return False
    try:
        cols = raw.FPDFBitmap_GetWidth(handle)
        rows = raw.FPDFBitmap_GetHeight(handle)
        stride = raw.FPDFBitmap_GetStride(handle)
        buffer = raw.FPDFBitmap_GetBuffer(handle)
        if (not buffer or raw.FPDFBitmap_GetFormat(handle) != raw.FPDFBitmap_BGRA
                or abs(cols - width) > 2 or abs(rows - height) > 2 or stride < cols * 4):
            return False
        u = floor(x * scale) - floor(left * scale)
        v = ceil(top * scale) - ceil(y * scale)
        if not (0 <= u < cols and 0 <= v < rows):
            return False
        pixels = (c_ubyte * (stride * rows)).from_address(buffer)
        # Reject empty rasters and guard against rounding at glyph edges.
        return any(memoryview(pixels).cast("B")[3::4]) and not any(
            pixels[j * stride + i * 4 + 3]
            for j in range(max(0, v - 3), min(rows, v + 4))
            for i in range(max(0, u - 3), min(cols, u + 4)))
    finally:
        raw.FPDFBitmap_Destroy(handle)


def _text_clearance(page, obj, x, y):
    """True for gaps, False for glyph cores, None for edges needing a raster check."""
    text = page.get_textpage()
    try:
        box = []
        handle = cast(obj.raw, c_void_p).value
        for n in range(text.count_chars()):
            if cast(raw.FPDFText_GetTextObject(text, n), c_void_p).value == handle:
                box.append(text.get_charbox(n))
        # Keep the central half of every glyph selectable, including counters.
        if not box or any(abs(2*x-a-c) <= (c-a)/2 and abs(2*y-b-d) <= (d-b)/2
                          for a, b, c, d in box):
            return False
        if any(a - 0.03 <= x <= c + 0.03 and b - 0.03 <= y <= d + 0.03 for a, b, c, d in box):
            return None
        return (
            any(c < x and b - 0.03 <= y <= d + 0.03 for a, b, c, d in box)
            and any(a > x and b - 0.03 <= y <= d + 0.03 for a, b, c, d in box)
            or any(d < y and a - 0.03 <= x <= c + 0.03 for a, b, c, d in box)
            and any(b > y and a - 0.03 <= x <= c + 0.03 for a, b, c, d in box)
        ) or None
    finally:
        text.close()


def _axis_hit(hit, candidates, objects):
    """Give unambiguous centreline ink and terminal fills priority over tolerance hits."""
    direct = [h for h, obj in candidates if obj is None and isinstance(objects.get(h[3]), AxisSelection)]
    if not direct:
        return hit
    fills = [h for h in direct if h[0]]
    choices = fills or direct
    if all(objects[h[3]] == objects[choices[0][3]] for h in choices):
        return min(choices, key=lambda h: h[2])
    return hit


@lru_cache(maxsize=1)
def _pick_source(source, index, modified, size, changed, device, inode):
    """Reuse tagged content only for the current page and file generation."""
    layers = {}
    tagged_source = source
    with pikepdf.open(source) as structure:
        scale = float(structure.pages[index].obj.get("/UserUnit", 1)) * 25.4 / 72
        dimensions = tuple(_dimension_annotations(structure.pages[index]))
        for number, layer in enumerate(read_layers(structure)):
            # PDFium's mark getter can lose non-ASCII PDF string characters.
            tag = f"PCPick{number}"
            structure.get_object(layer.key).Name = pikepdf.String(tag)
            layers[tag] = (layer.name, layer.visible)
        if layers:
            _tag_object_layers(structure, structure.pages[index])
            buffer = BytesIO()
            structure.save(buffer, compress_streams=False)
            tagged_source = buffer.getvalue()
    return tagged_source, layers, dimensions, {"mm_per_unit": scale}


class PickSession:
    """One live PDFium page owned exclusively by the serial selection worker."""

    prepared = None
    extracted = None

    def __init__(self):
        self.document = self.page = self.grid = None

    def close(self):
        if self.document is not None:
            self.document.close()
            self.document = self.page = self.grid = None

    def get(self, source, index, grid):
        # The cached grid is unique to the file generation AND page index.
        if self.grid is not grid:
            self.close()
            self.document = pdfium.PdfDocument(source)
            try:
                self.page = self.document[index]
            except Exception:
                self.close()
                raise
            self.grid = grid
        return self.page


@contextmanager
def _pick_page(source, index, grid, session):
    with _pdfium_lock:
        # Do not keep an untagged file locked on Windows or retain an
        # unbounded in-memory PDF. Large sources use the one-shot path.
        retain = session is not None and isinstance(source, bytes) and len(source) <= 64 * 1024**2
        if session is not None and not retain:
            session.close()
        owner = session if retain else PickSession()
        try:
            yield owner.get(source, index, grid)
        except Exception:
            owner.close()
            raise
        finally:
            if not retain:
                owner.close()


def _named_label(page, obj):
    text = page.get_textpage()
    try:
        buf = (raw.FPDF_WCHAR * 32)()
        size = raw.FPDFTextObj_GetText(obj, text, buf, 64)
        if not 2 < size < 64 or size % 2:
            return False
        value = bytes(buf)[:size-2].decode("utf-16-le", errors="replace").strip()
        return len(value) <= 10 and any(c.isalpha() and c not in "mc" for c in value)
    finally:
        text.close()


def _train_labels(source, index, layer):
    # trains() partitions exactly by (parent object path, effective layer).
    # Read the complete root partition so that even distant heads are present.
    page, = analyze_pdf(source, page_index=index, _train_layer=layer).pages
    texts = {e.object_path: e for e in page.elements if isinstance(e, TextElement)}
    paths = {e.object_path: e for e in page.elements if isinstance(e, PathElement)}
    # Frame detection admits only PathElement, never the clicked text.
    return _early_labels(trains(paths, texts, _sheet_transform(page)), texts, set())


def _partition_selections(source, index, ref, pending=None):
    """Only accept exclusive claims for a complete named layer plus unassigned ink."""
    if pending is None:
        document = analyze_pdf(source, page_index=index, _claim_ref=ref)
        if not document.pages:
            return {}
        page, = document.pages
    else:
        # The serial worker already owns the immutable, transformed page.
        # Share its elements, including nested and unassigned competitors.
        original, _, texts, paths, _, frame = pending
        anchor = paths.get(ref) or texts.get(ref)
        if anchor is None or not anchor.layer_name:
            return {}
        elements = tuple(e for e in original.elements
                         if not e.layer_name or e.layer_name == anchor.layer_name)
        page = replace(original, elements=elements,
                       frame_paths=tuple(e.object_path for e in frame))
    layer = next((e.layer_name for e in page.elements if e.object_path == ref), None)
    if not layer:
        return {}
    sheet = _sheet_transform(page)
    texts = {e.object_path: e for e in page.elements if isinstance(e, TextElement)}
    paths = {e.object_path: e for e in page.elements if isinstance(e, PathElement)}
    contested = set(page.frame_paths or ())
    stages = normalization_stages(page, frozenset({"line", "curve", "dimension", "hatch", "text"}),
                                  .1, preserve_hatch_segments=True, isolated_layer=layer,
                                  reusable=_strokes, contested=contested)
    try:
        result = {}
        for item in next(stages):
            selection = _native_dimension_selection(item, texts, sheet, paths)
            if isinstance(selection, NativeDimensionSelection):
                for member in item.object_paths:
                    if member not in paths or paths[member].tiling_pattern is None:
                        result[member] = selection
        # Only interior train strokes can bypass full visible-frame detection.
        # Frame and fold marks remain within the candidate border band.
        left, bottom, right, top = page.bounds
        pad = 3 * .15 * 72 / (25.4 * page.user_unit)
        dx, dy = .15 * (right-left) + pad, .15 * (top-bottom) + pad
        for members in trains(paths, texts, sheet):
            axis = AxisSelection(members)
            for member in members:
                # A train label may also be a dimension number. Only use
                # text free of all candidate claims and anonymous carriers.
                label = texts.get(member)
                if (label is not None and label.layer_name == layer and len(member) == 1
                        and member not in contested and member not in result):
                    result[member] = axis
                stroke = paths.get(member)
                if (stroke is None or stroke.layer_name != layer or member in contested
                        or stroke.tiling_pattern is not None or len(member) != 1):
                    continue
                x, y, u, v = stroke.bounds
                if left+dx < x <= u < right-dx and bottom+dy < y <= v < top-dy:
                    result[member] = axis
        return result
    finally:
        stages.close()


def pick_element(source, index, position, tolerance, *, session=None):
    source = Path(source)
    stat = source.stat()
    tagged_source, layers, dimensions, grid = _pick_source(
        source.resolve(), index, stat.st_mtime_ns, stat.st_size, stat.st_ctime_ns,
        stat.st_dev, stat.st_ino)
    with _pick_page(tagged_source, index, grid, session) as page:
        x, y = c_double(), c_double()
        steps = 100_000
        if not raw.FPDF_DeviceToPage(page, 0, 0, steps, steps, 0,
                                     round(position[0] * steps), round(position[1] * steps), x, y):
            return None
        # Annotations are painted above the page content.
        for selection in dimensions:
            left, bottom, right, top = selection.bounds
            if left <= x.value <= right and bottom <= y.value <= top:
                return selection, None
        candidates = []
        pixel_only = False
        hit = _hit(page, None, Affine(), (), QPointF(x.value, y.value), tolerance, layers,
                   candidates=candidates, grid=grid)
        direct_label = next((obj for h, obj in candidates if h == hit and obj is not None), None)
        local_label = (session is not None and hit is not None and hit[4] and len(hit[3]) == 1
                       and direct_label is not None and not grid.get("grouped")
                       and all(h == hit or h[0] for h, _ in candidates)
                       and _named_label(page, direct_label))
        # Inspect the live text object before closing the page. Group
        # preparation must stay outside the non-reentrant PDFium lock.
        if hit is not None and len(candidates) > 1:
            for h, obj in candidates:
                if h == hit and obj is not None:
                    # A background fill is a fallback, not a second stroke.
                    # A glyph gap may expose only one direct centreline.
                    candidates = [(part, text) for part, text in candidates if not part[0]]
                    if len(candidates) != 2 or sum(text is not None for _, text in candidates) != 1:
                        candidates.clear()
                    else:
                        gap = _text_clearance(page, obj, x.value, y.value)
                        pixel_only = gap is None
                        if gap is False or (pixel_only and not _clear_text_pixel(page, obj, x.value, y.value)):
                            candidates.clear()
                    break
    if hit is None:
        return None
    cold = (session is not None and not grid.get("grouped")
            and session.prepared != (source.resolve(), index, stat.st_dev, stat.st_ino,
                                      stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns))
    if local_label and cold:
        if grid.get("label_layer") != hit[4]:
            grid["labels"] = _train_labels(source, index, hit[4])
            grid["label_layer"] = hit[4]
        if hit[3] in grid["labels"]:
            return grid["labels"][hit[3]], hit[4]
    if (cold and hit[4] and len(hit[3]) == 1 and not local_label
            and all(h == hit or (h[0] and h[3] in grid.get("background", ()))
                    for h, _ in candidates)):
        if ("local_selections" not in grid or
                (direct_label is not None and grid.get("partition_layer") != hit[4])):
            grid["partition_layer"] = hit[4]
            try:
                pending = None
                if session.extracted is not None:
                    stamp, number, weak = session.extracted
                    state = weak()
                    if (state is not None and number == index and
                            stamp == (source.resolve(), stat.st_dev, stat.st_ino, stat.st_size,
                                      stat.st_mtime_ns, stat.st_ctime_ns)):
                        pending = state.pending
                grid["local_selections"] = _partition_selections(source, index, hit[3], pending)
            except (ValueError, pdfium.PdfiumError, pikepdf.PdfError):
                grid["local_selections"] = {}
        if hit[3] in grid["local_selections"]:
            return grid["local_selections"][hit[3]], hit[4]
    state = _selection_page(source, index)
    grid["grouped"] = True
    if len(candidates) <= 1 and hit[3] in state.labels:
        return state.labels[hit[3]], hit[4]
    # The legacy recognizer owns all ink in each claimed object path.
    # An additional axis hit can still change precedence at a crossing.
    if len(candidates) <= 1 and state.pending is not None:
        dimension = state.dimension(hit[3])
        if dimension is not None:
            return dimension, hit[4]
    lines, objects, patterns, hatches, inverse, dimensions, paths = state.complete()
    if pixel_only and isinstance(objects.get(hit[3]), (NativeDimensionSelection, AxisSelection)):
        candidates.clear()
    if len(candidates) > 1:
        hit = _axis_hit(hit, candidates, objects)
    _, _, _, path, layer, stroke_limit = hit
    source_path = paths.get(path)
    if source_path is not None and source_path.tiling_pattern is not None:
        return NativeHatchSelection(hatches.pick_native(path)), layer
    if stroke_limit is not None and (path not in objects or isinstance(objects[path], VectorLabelSelection)):
        point = Point(x.value, y.value)
        nearby = [(min(line.distance(point) for line in ink), baseline.distance(point), selection, group)
                  for selection, ink, baseline, group in dimensions.get(path, ())]
        nearby = sorted((entry for entry in nearby if entry[0] <= stroke_limit), key=lambda entry: entry[:2])
        if nearby and (len(nearby) == 1 or nearby[1][0] - nearby[0][0] > .03
                       or nearby[1][1] - nearby[0][1] > .08):
            _, _, selection, group = nearby[0]
            if group is not None:
                selection = replace(selection, measurement_checks=check_drawn_dimension(group))
            return selection, layer
    if path in objects and isinstance(objects[path], (AxisSelection, VectorLabelSelection)):
        return objects[path], layer
    if stroke_limit is not None:
        groups = lines.get(path, ())
        group = None
        if groups:
            point = Point(x.value, y.value)
            distances = [(min(LineString(segment).distance(point) for segment in group.segments), group)
                         for group in groups]
            distances.sort(key=lambda pair: pair[0])
            distance, group = distances[0]
            if distance > stroke_limit:
                group = None
        if (group is not None and len(group.segments) > 1
                and not isinstance(group, (_LegacyPatternSelection, _HatchStripSelection))):
            return group, layer
        if path not in objects:
            marks = hatches.pick(path, (x.value, y.value), stroke_limit)
            if isinstance(group, _HatchStripSelection) and len(marks) < len(group.segments):
                return group, layer
            if not marks:
                marks = patterns.pick(path, (x.value, y.value), stroke_limit)
            if marks:
                segments = tuple((inverse.apply(mark.start), inverse.apply(mark.end)) for mark in marks)
                return PatternSelection(
                    segments, tuple(mark.ref for mark in marks),
                    stroke_paints=tuple(_stroke_paint(segment, paths[mark.ref])
                                        for segment, mark in zip(segments, marks)),
                ), layer
        if group is not None:
            return group, layer
    if path in objects:
        selection = objects[path]
        return selection, None if isinstance(selection, FrameSelection) else layer
    return path, layer


def highlight_object(page, object_path, rgb=(230, 0, 0)):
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
                setter(obj, *rgb, color[3])
    return None
