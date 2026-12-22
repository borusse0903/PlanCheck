"""Vektorbasiertes Änderungsblatt aus Vergleich und neuer Originalseite."""

from dataclasses import dataclass, replace
from itertools import zip_longest
from math import dist
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from typing import Literal

import pikepdf
from shapely import from_wkt
from shapely.geometry import LineString, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

from .compare import ComparisonOptions, PageComparison, _analyze_pair, _compare_page, _same_straight_carrier
from .extract import analyze_pdf
from .normalize import KINDS, Kind, _sheet_transform
from .pdf_assets import grouped_paints, read_assets
from .pdf_content import ContentEditor
from .plan_frame import append_frame, detect_frame, source_frames

DEFAULT_NEW_COLOR = "#E60000"
DEFAULT_OLD_COLOR = "#FFC000"

_HEX_COLOR = re.compile(r"#[0-9a-fA-F]{6}\Z")
_OLD = {"removed", "moved", "geometry_changed", "properties_changed"}
_NEW = {"added", "moved", "geometry_changed", "properties_changed"}
_HALO_MM = 0.18
_PLAN_MODES = ("original", "black", "gray", "grayscale")


@dataclass(frozen=True)
class PdfExportOptions:
    new_color: str = DEFAULT_NEW_COLOR
    old_color: str = DEFAULT_OLD_COLOR
    plan_mode: Literal["original", "black", "gray", "grayscale"] = "original"
    hide_excluded: frozenset[Kind] = frozenset()
    show_new_marks: bool = True
    show_old_marks: bool = True

    def __post_init__(self):
        for value in (self.new_color, self.old_color):
            if not _HEX_COLOR.fullmatch(value):
                raise ValueError("Änderungsfarben müssen im Format #RRGGBB angegeben werden")
        if self.plan_mode not in _PLAN_MODES:
            raise ValueError("Unbekannter Planfarbmodus")
        if set(self.hide_excluded) - set(KINDS):
            raise ValueError("Unbekannter Elementtyp im Ausgabefilter")
        object.__setattr__(self, "hide_excluded", frozenset(self.hide_excluded))


@dataclass(frozen=True)
class PdfExportReport:
    pages: int
    marked_changes: int
    uncertain_changes: int
    warnings: tuple[str, ...]
    page_comparisons: tuple[PageComparison, ...] = ()


def protect_pdf_inputs(destination, *sources):
    for value in sources:
        source = Path(value)
        if source.resolve() == destination.resolve() or (
            destination.exists() and source.samefile(destination)
        ):
            raise ValueError("Eingabe und Ausgabe müssen verschiedene Dateien sein")


def _number(value):
    value = f"{value:.10f}".rstrip("0").rstrip(".")
    return "0" if value in {"", "-0"} else value


def _command(operator, *values):
    return " ".join([*map(_number, values), operator])


def _color(value):
    return tuple(int(value[start:start + 2], 16) / 255 for start in (1, 3, 5))


def _basis(quad):
    a, b, _, d = quad
    return b[0] - a[0], b[1] - a[1], d[0] - a[0], d[1] - a[1], *a


def _vector(item):
    if item.vector:
        return [
            _command(op, *(value for point in points for value in point))
            for op, points in item.vector
        ]
    points = item.quad or tuple(item.geometry.coords)
    geometry = [_command("m", *points[0]), *(_command("l", *point) for point in points[1:])]
    if item.quad:
        geometry.append("h")
    return geometry


def _stroke_width(item):
    # Zero is a PDF hairline. Only synthetic frames need a fallback width.
    width = item.properties.get("stroke_width_mm")
    return width if width is not None and item.kind in {"line", "curve"} else 0.30


def _draw_mark_outline(item, color, *, halo=False):
    spans = item.properties.get("stroke_spans_mm")
    if spans:
        commands = []
        for start, end, style in spans:
            points = (item.geometry.interpolate(start), item.geometry.interpolate(end))
            section = replace(item, geometry=LineString(points), properties=dict(style))
            commands.extend(_draw_mark_outline(section, color, halo=halo))
        return commands
    width = _stroke_width(item) + (2 * _HALO_MM if halo else 0)
    path = _vector(item)
    commands = ["q", _command("RG", *color), _command("w", width)]
    if item.kind in {"line", "curve"}:
        props = item.properties
        commands += [_command("J", props.get("line_cap") or 0), _command("j", props.get("line_join") or 0)]
        dash = props.get("dash_array_mm")
        if dash and sum(dash) > 0:
            # The normalization only reverses dash metadata for single lines.
            if item.dash_reversed:
                path = [_command("m", *item.geometry.coords[-1]), _command("l", *item.geometry.coords[0])]
            phase = props.get("dash_phase_mm") or 0
            commands.append(f"[{' '.join(map(_number, dash))}] {_number(phase)} d")
    return [*commands, *path, "S", "Q"]


def _old_text(item, color):
    text = item.properties["text"].encode("cp1252", errors="replace")
    if not text:
        return []
    a, b, c, d, x, y = _basis(item.quad)
    correction = max(1, len(text)) * 0.53
    return [
        "q", _command("rg", *color), "BT", "/PCFont 1 Tf",
        _command("Tm", a / correction, b / correction, c, d, x, y),
        f"<{text.hex()}> Tj", "ET", "Q",
    ]


def _image_stream(pdf, asset):
    (width, height), pixels, alpha = asset
    image = pdf.make_stream(pixels)
    image.Type = pikepdf.Name.XObject
    image.Subtype = pikepdf.Name.Image
    image.Width = width
    image.Height = height
    image.BitsPerComponent = 8
    image.ColorSpace = pikepdf.Name.DeviceRGB
    if any(value != 255 for value in alpha):
        mask = pdf.make_stream(alpha)
        mask.Type = pikepdf.Name.XObject
        mask.Subtype = pikepdf.Name.Image
        mask.Width = width
        mask.Height = height
        mask.BitsPerComponent = 8
        mask.ColorSpace = pikepdf.Name.DeviceGray
        image.SMask = mask
    return image


def _page_resources(page):
    old = page.resources
    copy = pikepdf.Dictionary(old)
    if "/XObject" in copy:
        copy.XObject = pikepdf.Dictionary(copy.XObject)
    page.Resources = copy


def _clip_commands(clips):
    operators = {"move": "m", "line": "l", "cubic": "c"}
    commands = []
    for contour in clips:
        for segment in contour:
            commands.append(_command(
                operators[segment.kind], *(value for point in segment.points for value in point),
            ))
            if segment.closes_subpath:
                commands.append("h")
        # A move with no closed area implements an empty PDF clipping region.
        if not contour:
            commands.append("0 0 m")
        commands.extend(["W", "n"])
    return commands


def _end_section_clip(item, sections):
    # Clip the original stroke so dash phase, individual marks and stroke
    # spans survive. Leave room for the cap only at the line's outer ends.
    a, b = item.geometry.coords
    width = max([_stroke_width(item), *(
        dict(style).get("stroke_width_mm") or 0
        for _, _, style in item.properties.get("stroke_spans_mm", ())
    )]) + 1
    commands = []
    for p, q in sections:
        ux, uy = ((q[0] - p[0]) / dist(p, q), (q[1] - p[1]) / dist(p, q))
        start = width if dist(p, a) < 1e-6 else 0
        end = width if dist(q, b) < 1e-6 else 0
        points = (
            (p[0] - start * ux - width * uy, p[1] - start * uy + width * ux),
            (q[0] + end * ux - width * uy, q[1] + end * uy + width * ux),
            (q[0] + end * ux + width * uy, q[1] + end * uy - width * ux),
            (p[0] - start * ux + width * uy, p[1] - start * uy - width * ux),
        )
        commands.extend([_command("m", *points[0]), *(_command("l", *point) for point in points[1:]), "h"])
    return [*commands, "W", "n"]


def _region_path(geometry):
    if geometry.geom_type == "Polygon":
        for ring in (geometry.exterior, *geometry.interiors):
            points = ring.coords
            yield _command("m", *points[0])
            yield from (_command("l", *point) for point in points[1:-1])
            yield "h"
    elif hasattr(geometry, "geoms"):
        for part in geometry.geoms:
            yield from _region_path(part)


def _change_layer(pdf, old):
    name = "- | Entfallen" if old else "+ | Hinzugekommen"
    layer = pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.OCG, Name=pikepdf.String(name)))
    if "/OCProperties" not in pdf.Root:
        pdf.Root.OCProperties = pikepdf.Dictionary(OCGs=pikepdf.Array(), D=pikepdf.Dictionary())
    properties = pdf.Root.OCProperties
    if "/D" not in properties:
        properties.D = pikepdf.Dictionary()
    defaults = properties.D
    if "/Order" not in defaults:
        defaults.Order = pikepdf.Array(properties.OCGs)
    if "/ON" not in defaults:
        defaults.ON = pikepdf.Array()
    properties.OCGs.append(layer)
    defaults.Order.append(layer)
    defaults.ON.append(layer)
    return layer


def _protect_adjacent_ink(item, tree, retained):
    """Remove only the part of a line marker that extends beyond the source stroke."""
    if item.kind != "line" or len(item.geometry.coords) != 2 or not item.geometry.length:
        return []
    radius = _stroke_width(item) / 2
    width = max(item.properties.get("stroke_width_mm") or 0, *(
        dict(style).get("stroke_width_mm") or 0
        for _, _, style in item.properties.get("stroke_spans_mm", ())
    ), 0)
    cap = {0: "flat", 1: "round", 2: "square"}.get(item.properties.get("line_cap"), "flat")
    stroke = item.geometry.buffer(width / 2, cap_style=cap)
    marker = item.geometry.buffer(radius, cap_style=cap)
    halo = item.geometry.buffer(radius + _HALO_MM, cap_style=cap)
    window = box(*item.geometry.buffer(radius + 1).bounds)
    clipped = []
    for index in tree.query(window):
        other, half_width = retained[index]
        # Extend protection to the halo for neighbouring lines. At actual
        # crossings keep the original colour clip and allow the white border.
        envelope = marker if item.geometry.intersects(other) else halo
        if envelope.distance(other) >= half_width:
            continue
        ink = other.buffer(half_width, cap_style="flat")
        # Avoid coincident antialiased clip and halo edges on adjacent ink.
        overlap = marker.intersection(ink) if envelope is marker else ink
        # True crossings and coincident ink still carry the change color.
        excess = overlap.difference(stroke)
        if not excess.is_empty:
            clipped.append(excess)
    if not clipped:
        return []
    return [*_region_path(window.difference(unary_union(clipped))), "W* n"]


def _tint_without_boundary_ink(geometry, tree, retained):
    """Keep the original stroke visible where a hatch tint meets an unchanged edge."""
    boundary = geometry.boundary.buffer(.002)
    strokes = [
        line.buffer(width, cap_style="flat")
        for index in tree.query(boundary)
        for line, width in (retained[index],)
        if boundary.intersection(line).length > .01
    ]
    return geometry.difference(unary_union(strokes)) if strokes else geometry


def _append_overlay(pdf, page, page_model, index, marks, mark_regions, retained, old_assets, new_assets, options, warnings, layers):
    if not marks and not mark_regions:
        return
    old_color, new_color = _color(options.old_color), _color(options.new_color)
    resources = pikepdf.Dictionary(
        ExtGState=pikepdf.Dictionary(
            PCTint=pikepdf.Dictionary(ca=0.28, CA=1),
        ),
        Font=pikepdf.Dictionary(
            PCFont=pikepdf.Dictionary(
                Type=pikepdf.Name.Font, Subtype=pikepdf.Name.Type1,
                BaseFont=pikepdf.Name.Helvetica, Encoding=pikepdf.Name.WinAnsiEncoding,
            )
        ),
        XObject=pikepdf.Dictionary(),
        Properties=pikepdf.Dictionary(),
    )
    content = []

    def paint(old, commands):
        name = "/PCRemoved" if old else "/PCAdded"
        if old not in layers:
            layers[old] = _change_layer(pdf, old)
        resources.Properties[name] = layers[old]
        content.extend([f"/OC {name} BDC", *commands, "EMC"])

    retained_index = STRtree([line for line, _ in retained])
    prepared = []
    for old, item, replay_old, sections in marks:
        assets = old_assets if old else new_assets
        variants = {assets.clips.get((index, ref), ()) for ref in item.object_paths}
        if len(variants) == 1:
            clip = _clip_commands(next(iter(variants)))
        else:
            warnings.append(f"Seite {index + 1}: Verbundene Linie mit unterschiedlichen Clip-Pfaden")
            clip = []
        if sections is not None:
            clip.extend(_end_section_clip(item, sections))
        prepared.append((old, item, replay_old, clip))

    # All white strokes go below both change colours, even across PDF layers.
    # Share the source clips and adjacent-ink protection with the colour pass.
    outlines = []
    for old, item, _, clip in prepared:
        protect = _protect_adjacent_ink(item, retained_index, retained)
        prefix = ["q", *clip, *protect]
        outlines.append((old, item, prefix))
        white = _draw_mark_outline(item, (1, 1, 1), halo=True)
        paint(old, [*prefix, *white, "Q"])

    for old, item, replay_old, clip in prepared:
        if not old or not replay_old:
            continue
        if item.kind == "text":
            paint(old, ["q", *clip, *_old_text(item, old_color), "Q"])
        if item.kind == "image":
            asset = old_assets.images.get((index, item.object_paths[0]))
            if asset is not None:
                name = f"/PCImage{len(resources.XObject)}"
                resources.XObject[name] = _image_stream(pdf, asset)
                paint(old, ["q", *clip, "/PCTint gs", _command("cm", *_basis(item.quad)), f"{name} Do", "Q"])

    # Paint filled highlights first and every outline later, including old outlines.
    for old, geometry, translucent in mark_regions:
        color = old_color if old else new_color
        tint = ["/PCTint gs"] if translucent else []
        if translucent:
            geometry = _tint_without_boundary_ink(geometry, retained_index, retained)
        paint(old, ["q", _command("rg", *color), *tint, *_region_path(geometry), "f*", "Q"])
    for old, item, _, clip in prepared:
        if item.kind == "area":
            color = old_color if old else new_color
            paint(old, ["q", *clip, _command("rg", *color), "/PCTint gs", *_vector(item),
                        "f*" if item.fill_rule == "evenodd" else "f", "Q"])
    for old, item, prefix in outlines:
        color = old_color if old else new_color
        paint(old, [*prefix, *_draw_mark_outline(item, color), "Q"])
    if not content:
        return

    matrix = _sheet_transform(page_model).inverse()
    left, bottom, right, top = page_model.bounds
    overlay = pdf.make_stream((
        _command("cm", matrix.a, matrix.b, matrix.c, matrix.d, matrix.e, matrix.f) +
        "\n" + "\n".join(content) + "\n"
    ).encode("ascii"))
    overlay.Type = pikepdf.Name.XObject
    overlay.Subtype = pikepdf.Name.Form
    overlay.BBox = pikepdf.Array([left, bottom, right, top])
    overlay.Resources = resources
    _page_resources(page)
    name = page.add_resource(overlay, pikepdf.Name.XObject, prefix="PCOverlay")
    page.contents_add(b"q\n", prepend=True)
    page.contents_add(f"\nn Q q\n{name} Do\nQ\n".encode("ascii"))


def _replay_old(item, opposite):
    if opposite is None or item.kind not in {"text", "image"}:
        return True
    key = "text" if item.kind == "text" else "pixel_digest"
    identical_content = item.properties[key] == opposite.properties[key]
    return not (identical_content and all(
        dist(a, b) <= 1e-6 for a, b in zip(item.quad, opposite.quad)
    ))


def _blank_from_old(output, old):
    page = output.add_blank_page()
    for key in ("/MediaBox", "/CropBox", "/BleedBox", "/TrimBox", "/ArtBox"):
        if key in old:
            page.obj[key] = pikepdf.Array(old.obj[key])
    for key in ("/Rotate", "/UserUnit"):
        if key in old:
            page.obj[key] = old.obj[key]
    return page


def export_pdf_result(
    before, after, destination, comparison=None, options=None, *, collect_comparisons=False,
    output_base=None,
) -> PdfExportReport:
    """Save a new PDF, keeping the source files untouched."""
    destination = Path(destination)
    base = after if output_base is None else output_base
    protect_pdf_inputs(destination, before, after, base)
    comparison = comparison or ComparisonOptions()
    options = options or PdfExportOptions()
    if options.hide_excluded - comparison.exclude:
        raise ValueError("Ausgeblendete Typen müssen auch vom Vergleich ausgeschlossen sein")
    old_document, new_document = _analyze_pair(before, after, comparison)
    warnings = []
    jobs = []
    comparisons = []
    old_requests, new_requests, image_requests = {}, {}, {}
    marked = uncertain = 0
    for index, (old_page, new_page) in enumerate(zip_longest(old_document.pages, new_document.pages)):
        report, old_primitives, new_primitives = _compare_page(old_page, new_page, comparison)
        if collect_comparisons:
            comparisons.append(report)
        old_marks, new_marks = [], []
        mark_regions = []
        retained = []
        for change in report.changes:
            if change.category == "unchanged" and "line" not in options.hide_excluded:
                old, new = old_primitives[change.before_id], new_primitives[change.after_id]
                width = new.properties.get("stroke_width_mm") or 0
                color = new.properties.get("stroke_rgba")
                if width and color and color[:3] == (0, 0, 0) and color[3] == 255 and _same_straight_carrier(old, new):
                    retained.append((new.geometry, width / 2))
            if change.category == "uncertain":
                uncertain += 1
                continue
            if change.category not in _OLD | _NEW:
                continue
            old = old_primitives[change.before_id] if change.category in _OLD else None
            new = new_primitives[change.after_id] if change.category in _NEW else None
            is_hatch = (old or new).kind == "hatch"
            if is_hatch or change.before_region_wkt is not None or change.after_region_wkt is not None:
                regions = []
                for is_old, item, region, show in (
                    (True, old, change.before_region_wkt, options.show_old_marks),
                    (False, new, change.after_region_wkt, options.show_new_marks),
                ):
                    if item is not None and region != "" and show:
                        geometry = item.comparison_geometry if region is None else from_wkt(region)
                        regions.append((is_old, geometry, is_hatch))
                marked += bool(regions)
                mark_regions.extend(regions)
                continue
            show_old = old is not None and change.before_sections_mm != () and options.show_old_marks
            show_new = new is not None and change.after_sections_mm != () and options.show_new_marks
            marked += int(show_old or show_new)
            if show_old:
                replay = _replay_old(old, new)
                if old.kind == "axis":
                    old_marks.extend((True, member, member.kind == "text", None)
                                     for member in old.axis_members)
                else:
                    old_marks.append((True, old, replay, change.before_sections_mm))
                old_requests.setdefault(index, set()).update(old.object_paths)
                if replay and old.kind == "image":
                    image_requests.setdefault(index, set()).add(old.object_paths[0])
            if show_new:
                if new.kind == "axis":
                    new_marks.extend((False, member, False, None) for member in new.axis_members)
                else:
                    new_marks.append((False, new, False, change.after_sections_mm))
                new_requests.setdefault(index, set()).update(new.object_paths)
        warnings.extend(f"Seite {index + 1}, Alt: {value}" for value in report.before_warnings)
        warnings.extend(f"Seite {index + 1}, Neu: {value}" for value in report.after_warnings)
        jobs.append((new_page or old_page, old_marks + new_marks, mark_regions, retained))

    old_assets = read_assets(before, old_document, old_requests, image_requests, warnings)
    new_assets = read_assets(after, new_document, new_requests, {}, warnings)

    def old_frame(index):
        model = old_document.pages[index]
        if model.frame_paths:
            return source_frames(before).pages[index].elements
        return detect_frame(model) if model.frame_paths is None else ()

    with pikepdf.open(base) as output, pikepdf.open(before) as old_pdf:
        editor = ContentEditor(output, options.plan_mode, options.hide_excluded)
        paints = {}
        grouped_kinds = frozenset(
            kind for kind, affected in (("dimension", {"dimension", "line", "text"}), ("hatch", {"hatch", "line"}),
                                        ("curve", {"line", "curve"}), ("axis", {"axis", "line", "curve", "area", "text"}))
            if affected & options.hide_excluded
        )
        output_document = new_document if base == after else analyze_pdf(base)
        if "/OCProperties" in output.Root:
            frames = {index: page.elements for index, page in enumerate(source_frames(base).pages) if page.elements}
        else:
            frames = {index: frame for index, page in enumerate(output_document.pages) if (frame := detect_frame(page))}
        if grouped_kinds or frames:
            paints = grouped_paints(output, output_document, grouped_kinds, frames=frames)
        new_count = len(output.pages)
        if new_count != len(new_document.pages):
            raise ValueError("Die Ausgabegrundlage hat eine andere Seitenanzahl als Plan B.")
        change_layers = {}
        for index, (model, marks, mark_regions, retained) in enumerate(jobs):
            if index < new_count:
                page = output.pages[index]
                editor.rewrite_page(page, paints.get(index))
                frame = frames.get(index)
                if not frame and index < len(old_document.pages):
                    old_model = old_document.pages[index]
                    if (old_model.bounds, old_model.rotation, old_model.user_unit) == (
                            model.bounds, model.rotation, model.user_unit):
                        frame = old_frame(index)
            else:
                page = _blank_from_old(output, old_pdf.pages[index])
                frame = old_frame(index)
            _append_overlay(output, page, model, index, marks, mark_regions, retained, old_assets, new_assets,
                            options, warnings, change_layers)
            if frame:
                append_frame(output, page, frame, options.plan_mode)
        warnings.extend(sorted(editor.warnings))
        with NamedTemporaryFile(dir=destination.parent, suffix=".pdf", delete=False) as temporary:
            tmp = Path(temporary.name)
        try:
            output.save(tmp, min_version="1.6")
            os.replace(tmp, destination)
        finally:
            tmp.unlink(missing_ok=True)
    return PdfExportReport(len(jobs), marked, uncertain, tuple(warnings), tuple(comparisons))
