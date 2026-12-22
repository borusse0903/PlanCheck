from itertools import combinations
import subprocess
import sys

import pikepdf
import pypdfium2
import pytest

from plancheck import ComparisonOptions, PdfExportOptions, analyze_pdf, export_pdf_result
from plancheck.normalize import KINDS, normalize_page

RED = (230, 0, 0)
GOLD = (255, 192, 0)
WHITE = (255, 255, 255)


def make_pdf(path, content, *, image=False, book=None):
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(200, 160))
        page.Resources = pikepdf.Dictionary(
            Font=pikepdf.Dictionary(
                F1=pikepdf.Dictionary(
                    Type=pikepdf.Name.Font, Subtype=pikepdf.Name.Type1,
                    BaseFont=pikepdf.Name.Courier,
                ),
            )
        )
        if image:
            stream = pdf.make_stream(bytes([20, 190, 230]))
            stream.Type = pikepdf.Name.XObject
            stream.Subtype = pikepdf.Name.Image
            stream.Width = stream.Height = 1
            stream.BitsPerComponent = 8
            stream.ColorSpace = pikepdf.Name.DeviceRGB
            page.Resources.XObject = pikepdf.Dictionary(Im=stream)
        page.Contents = pdf.make_stream(content)
        if book:
            book(pdf, page)
        pdf.save(path)
    return path


def render(path, scale=4, index=0):
    with pypdfium2.PdfDocument(path) as pdf:
        page = pdf[index]
        try:
            bitmap = page.render(scale=scale)
            try:
                return bitmap.to_pil().convert("RGB")
            finally:
                bitmap.close()
        finally:
            page.close()


def pixels(image):
    if hasattr(image, "get_flattened_data"):
        return image.get_flattened_data()
    return image.getdata()


def neighborhood(image, x, y, color, *, scale=4, width=4):
    cx, cy = int(x * scale), image.height - 1 - int(y * scale)
    region = image.crop((cx - width, cy - width, cx + width + 1, cy + width + 1))
    return any(max(abs(a - b) for a, b in zip(pixel, color)) <= 4 for pixel in pixels(region))


def test_plan_frame_survives_layer_and_line_filters_without_being_compared(tmp_path):
    from plancheck import compare_pdfs
    from plancheck.pdf_layers import UNASSIGNED_LAYER, read_layers, write_layer_preview, write_without_layers

    def install_layer(pdf, page):
        layer = pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.OCG, Name=pikepdf.String("Zeichnung")))
        page.Resources.Properties = pikepdf.Dictionary(Drawing=layer)
        pdf.Root.OCProperties = pikepdf.Dictionary(OCGs=pikepdf.Array([layer]), D=pikepdf.Dictionary())

    drawing = b"50 50 100 65 re S 90 10 m 90 16 l S"
    before = make_pdf(tmp_path / "old-frame.pdf",
                      b"5 10 190 140 re S 75 10 m 75 16 l S 75 150 m 75 144 l S " + drawing)
    after = make_pdf(tmp_path / "new-frame.pdf",
                     b"/OC /Drawing BDC 15 10 170 140 re S "
                     b"70 10 m 70 16 l S 70 150 m 70 144 l S "
                     b"15 80 m 9 80 l S 185 80 m 191 80 l S " + drawing + b" EMC",
                     book=install_layer)
    page, = compare_pdfs(before, after).pages
    assert len(page.changes) == 5
    assert {change.category for change in page.changes} == {"unchanged"}
    with pikepdf.open(after) as pdf:
        layer, = read_layers(pdf)

    preview = tmp_path / "preview-frame.pdf"
    write_layer_preview(after, preview, {layer.key: False, UNASSIGNED_LAYER: False}, plan_mode="gray")
    assert neighborhood(render(preview), 15, 70, (187, 187, 190), width=1)
    assert neighborhood(render(preview), 70, 14, (187, 187, 190), width=1)
    assert neighborhood(render(preview), 189, 80, (187, 187, 190), width=1)
    assert neighborhood(render(preview), 90, 14, WHITE, width=1)
    assert neighborhood(render(preview), 50, 70, WHITE, width=1)

    base = tmp_path / "without-layer.pdf"
    write_without_layers(after, base, {layer.key})
    output = tmp_path / "export-frame.pdf"
    comparison = ComparisonOptions(exclude={"line"})
    options = PdfExportOptions(hide_excluded={"line"})
    for source in (after, base):
        report = export_pdf_result(before, after, output, comparison, options, output_base=source)
        assert report.marked_changes == 0
        image = render(output)
        assert neighborhood(image, 15, 70, (0, 0, 0), width=1)
        assert neighborhood(image, 70, 14, (0, 0, 0), width=1)
        assert neighborhood(image, 189, 80, (0, 0, 0), width=1)
        assert neighborhood(image, 50, 70, WHITE, width=1)
    frameless = make_pdf(tmp_path / "frameless.pdf", b"")
    export_pdf_result(before, frameless, output, comparison, options)
    assert neighborhood(render(output), 5, 70, (0, 0, 0), width=1)


def test_double_plan_frame_survives_missing_outer_side_and_compound_fold_marks(tmp_path):
    from plancheck import compare_pdfs
    from plancheck.plan_frame import source_frames

    inner = b"10 5 185 150 re S "
    folds = b"60 0 m 60 5 l 100 160 m 99 155 l 0 80 m 5 80 l S "
    drawing = b"50 50 m 100 50 l S "
    before = make_pdf(tmp_path / "old.pdf", inner + folds + drawing + b"0 0 200 160 re S")
    after = make_pdf(tmp_path / "new.pdf", inner + folds + drawing + b"0 0 m 0 160 l 200 160 l 200 0 l S")
    assert len(source_frames(after).pages[0].elements) == 3
    page, = compare_pdfs(before, after).pages
    change, = page.changes
    assert change.category == "unchanged"
    output = tmp_path / "output.pdf"
    options = PdfExportOptions(hide_excluded={"line"})
    report = export_pdf_result(before, after, output, ComparisonOptions(exclude={"line"}), options)
    assert report.marked_changes == 0
    image = render(output)
    assert neighborhood(image, 60, 2, (0, 0, 0), width=1)
    assert neighborhood(image, 10, 70, (0, 0, 0), width=1)
    assert neighborhood(image, 80, 50, WHITE, width=1)


def test_change_colors_and_coincident_layers(tmp_path):
    from plancheck.pdf_layers import read_layers, write_layer_preview

    before = make_pdf(tmp_path / "old.pdf", b"""
        2 w 10 20 m 40 20 l S
        10 45 m 42 45 l S
        10 70 m 44 70 l S
        10 95 m 46 95 l S
        10 120 m 48 120 l S
        q .3 .3 .8 rg 85 58 38 26 re f Q
    """)
    after = make_pdf(tmp_path / "new.pdf", b"""
        2 w 10 20 m 40 20 l S
        13 50 m 45 50 l S
        10 70 m 47 70 l S
        q 0 0 1 RG 10 95 m 46 95 l S Q
        10 145 m 50 145 l S
        q .2 .6 .2 rg 85 58 38 26 re f Q
        q .6 .6 .6 rg 7 46 45 7 re f Q
    """)
    source_bytes = before.read_bytes(), after.read_bytes()
    output = tmp_path / "out.pdf"
    report = export_pdf_result(before, after, output, ComparisonOptions(max_move_mm=3))
    assert report.uncertain_changes == 0
    assert report.marked_changes == 5
    assert (before.read_bytes(), after.read_bytes()) == source_bytes
    image = render(output)
    for x, y, color in (
        (20, 20, (0, 0, 0)), (20, 45, GOLD), (20, 50, RED),
        (20, 70, (0, 0, 0)), (45.5, 70, RED),
        (20, 95, (0, 0, 255)), (20, 120, GOLD), (20, 145, RED),
        (100, 64, (51, 153, 51)), (100, 57, WHITE),
    ):
        assert neighborhood(image, x, y, color), (x, y, color)
    with pikepdf.open(output) as pdf:
        layers = {layer.name: layer.key for layer in read_layers(pdf)}
        assert set(layers) == {"- | Entfallen", "+ | Hinzugekommen"}
        assert not any(
            obj.get("/Subtype") == pikepdf.Name.Image
            for obj in pdf.objects if isinstance(obj, pikepdf.Stream)
        )
    for name, hidden, retained in (
        ("- | Entfallen", (20, 120, GOLD), (20, 145, RED)),
        ("+ | Hinzugekommen", (20, 145, RED), (20, 120, GOLD)),
    ):
        preview = tmp_path / "filtered.pdf"
        write_layer_preview(output, preview, {layers[name]: False})
        filtered = render(preview)
        assert not neighborhood(filtered, *hidden)
        assert neighborhood(filtered, *retained)
        assert neighborhood(filtered, 20, 20, (0, 0, 0))


def test_recolored_vector_text_uses_original_ink_without_change_marks(tmp_path):
    before = make_pdf(tmp_path / "before.pdf", b"BT /F1 12 Tf 30 60 Td (Wand) Tj ET")
    after = make_pdf(tmp_path / "after.pdf", b"1 0 0 rg BT /F1 12 Tf 30 60 Td (Wand) Tj ET")
    output = tmp_path / "out.pdf"
    assert export_pdf_result(before, after, output).marked_changes == 0
    assert render(output).tobytes() == render(after).tobytes()


@pytest.mark.parametrize(("old_line", "new_line", "old_marks", "new_marks"), [
    ((30, 55), (30, 125), (), (100,)),
    ((125, 30), (55, 30), (100,), ()),
    ((10, 65), (20, 130), (15,), (100,)),
    ((30, 55), (10, 125), (), (20, 100)),
])
def test_only_changed_line_ends_are_marked(tmp_path, old_line, new_line, old_marks, new_marks):
    def line(path, points):
        start, end = points
        return make_pdf(path, f"0 0 1 RG 2 w {start} 70 m {end} 70 l S".encode())

    before = line(tmp_path / "before.pdf", old_line)
    after = line(tmp_path / "after.pdf", new_line)
    output = tmp_path / "out.pdf"
    report = export_pdf_result(before, after, output, collect_comparisons=True)
    change, = report.page_comparisons[0].changes
    assert change.category == "geometry_changed"
    assert len(change.before_sections_mm) == len(old_marks)
    assert len(change.after_sections_mm) == len(new_marks)
    image = render(output)
    assert neighborhood(image, 40, 70, (0, 0, 255))
    assert not neighborhood(image, 40, 70, RED)
    assert not neighborhood(image, 40, 70, GOLD)
    assert all(neighborhood(image, x, 70, GOLD) for x in old_marks)
    assert all(neighborhood(image, x, 70, RED) for x in new_marks)


def test_changed_line_halo_preserves_adjacent_unchanged_ink(tmp_path):
    before = make_pdf(tmp_path / "before.pdf", b".6 w 50 20 m 50 120 l S 51 20 m 51 120 l S")
    after = make_pdf(tmp_path / "after.pdf", b"1 w 50 20 m 50 120 l S .6 w 51 20 m 51 120 l S")
    dest = tmp_path / "out.pdf"
    export_pdf_result(before, after, dest)
    scale = 16
    image = render(dest, scale=scale)
    y = image.height - 1 - 70 * scale
    assert image.getpixel((51 * scale, y)) == (0, 0, 0)
    assert image.getpixel((50 * scale, y)) == RED
    assert image.getpixel((49 * scale, y)) == WHITE


@pytest.mark.parametrize(("end", "at_edge"), [(49.5, (0, 0, 0)), (60, RED)])
def test_line_marker_keeps_real_crossing_but_clips_overhanging_end(tmp_path, end, at_edge):
    from plancheck.gui.backend import Preferences, build_result, render_region, save_result

    retained = b"1 w 50 20 m 50 120 l S "
    before = make_pdf(tmp_path / "before.pdf", retained)
    after = make_pdf(tmp_path / "after.pdf", retained + f".4 w 20 70 m {end} 70 l S".encode())
    preview = tmp_path / "preview.pdf"
    report, sizes = build_result(before, after, preview, Preferences())
    assert report.marked_changes == 1
    dest = tmp_path / "out.pdf"
    save_result(preview, dest, (before, after))
    for path in (preview, dest):
        image = render_region(path, 0, sizes[0], (44, 87, 12, 6), 16)
        assert image.pixelColor(96, 48).getRgb()[:3] == at_edge
        assert image.pixelColor(64, 48).getRgb()[:3] == RED
        assert image.pixelColor(96, 65).getRgb()[:3] == (0, 0, 0)


def test_coincident_strokes_keep_each_original_width(tmp_path):
    before = make_pdf(tmp_path / "before.pdf", b".6 w 50 20 m 50 120 l S")
    after = make_pdf(tmp_path / "after.pdf", b"1 w 50 20 m 50 120 l S")
    dest = tmp_path / "out.pdf"
    export_pdf_result(before, after, dest)
    image = render(dest, scale=16)
    assert neighborhood(image, 50, 70, RED, scale=16, width=1)
    assert not neighborhood(image, 49.2, 70, GOLD, scale=16, width=2)
    assert sum(image.getpixel((x, 90 * 16)) == RED for x in range(770, 830)) == 16
    export_pdf_result(before, after, dest, options=PdfExportOptions(show_new_marks=False))
    image = render(dest, scale=16)
    assert neighborhood(image, 50, 70, GOLD, scale=16, width=1)
    assert not neighborhood(image, 49.5, 70, GOLD, scale=16, width=1)


@pytest.mark.parametrize("shorten", [False, True])
def test_split_edge_marks_only_the_changed_end_next_to_a_moved_edge(tmp_path, shorten):
    short = make_pdf(tmp_path / "short.pdf", b"1 w 50 20 m 50 90 l S 80 20 m 80 90 l S")
    long = make_pdf(tmp_path / "long.pdf", b"1 w 50 20 m 50 65 l S 50 65 m 50 120 l S 85 20 m 85 90 l S")
    before, after = (long, short) if shorten else (short, long)
    dest = tmp_path / "out.pdf"
    report = export_pdf_result(before, after, dest, collect_comparisons=True)
    page, = report.page_comparisons
    assert {change.category for change in page.changes} == {"geometry_changed", "moved"}
    image = render(dest, scale=8)
    assert neighborhood(image, 50, 50, (0, 0, 0), scale=8)
    assert not neighborhood(image, 50, 50, RED, scale=8)
    assert not neighborhood(image, 50, 50, GOLD, scale=8)
    assert neighborhood(image, 50, 105, GOLD if shorten else RED, scale=8)
    assert neighborhood(image, 85 if shorten else 80, 55, GOLD, scale=8)
    assert neighborhood(image, 80 if shorten else 85, 55, RED, scale=8)


def test_elongated_edge_reassigned_to_another_layer_marks_only_extension(tmp_path):
    def make_edge(path, layer_name, end):
        def install_layer(pdf, page):
            layer = pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.OCG, Name=pikepdf.String(layer_name)))
            page.Resources.Properties = pikepdf.Dictionary(Edge=layer)
            pdf.Root.OCProperties = pikepdf.Dictionary(OCGs=pikepdf.Array([layer]), D=pikepdf.Dictionary())

        return make_pdf(path, (f"/OC /Edge BDC 2 w 65 20 m 65 {end} l S EMC "
                               f"1 w 65 {end} m 65 135 l S").encode(), book=install_layer)

    before = make_edge(tmp_path / "before.pdf", "Stützen", 75)
    after = make_edge(tmp_path / "after.pdf", "Wände", 95)
    output = tmp_path / "out.pdf"
    report = export_pdf_result(before, after, output, collect_comparisons=True)
    change, = (change for change in report.page_comparisons[0].changes if change.after_sections_mm)
    assert change.before_sections_mm == () and len(change.after_sections_mm) == 1
    assert report.marked_changes == 1
    image = render(output)
    assert neighborhood(image, 65, 55, (0, 0, 0))
    assert neighborhood(image, 65, 85, RED)
    assert GOLD not in pixels(image)


def test_short_paint_tail_and_overdraw_do_not_recolor_shared_carrier(tmp_path):
    common = b"1 w 10 70 m 140 70 l S"
    before = make_pdf(tmp_path / "before.pdf", common + b" .5 w 140 70 m 141 70 l S")
    after = make_pdf(tmp_path / "after.pdf", common + b" 25 70 m 75 70 l S")
    output = tmp_path / "out.pdf"
    report = export_pdf_result(before, after, output)
    assert report.marked_changes == report.uncertain_changes == 0
    assert render(output).tobytes() == render(after).tobytes()


def test_short_thicker_end_does_not_recolor_the_identical_continuation(tmp_path):
    def install_layer(pdf, page):
        layer = pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.OCG, Name="Wand"))
        page.Resources.Properties = pikepdf.Dictionary(W=layer)
        pdf.Root.OCProperties = pikepdf.Dictionary(OCGs=pikepdf.Array([layer]), D=pikepdf.Dictionary())

    before = make_pdf(tmp_path / "before.pdf", b"1 w 20 70 m 140 70 l S")
    after = make_pdf(tmp_path / "after.pdf", b"/OC /W BDC 2 w 20 70 m 25 70 l S EMC 1 w 25 70 m 140 70 l S",
                     book=install_layer)
    output = tmp_path / "out.pdf"
    report = export_pdf_result(before, after, output)
    assert report.marked_changes == 1 and report.uncertain_changes == 0
    image = render(output)
    assert neighborhood(image, 22, 70, RED)
    assert neighborhood(image, 90, 70, (0, 0, 0))
    assert GOLD not in pixels(image)


def test_shortening_dashed_line_keeps_phase_and_respects_filters(tmp_path):
    before = make_pdf(tmp_path / "before.pdf", b"[5 5] 0 d 2 w 110 60 m 10 60 l S")
    after = make_pdf(tmp_path / "after.pdf", b"[5 5] 0 d 2 w 50 60 m 10 60 l S")
    output = tmp_path / "out.pdf"
    export_pdf_result(before, after, output, options=PdfExportOptions(show_new_marks=False))
    image = render(output)
    assert neighborhood(image, 62, 60, WHITE, width=1)
    assert neighborhood(image, 68, 60, GOLD, width=1)
    assert not neighborhood(image, 38, 60, GOLD)
    report = export_pdf_result(before, after, output, options=PdfExportOptions(show_old_marks=False))
    assert report.marked_changes == 0
    assert not neighborhood(render(output), 68, 60, GOLD)


def test_only_visible_line_extension_is_marked(tmp_path):
    before = make_pdf(tmp_path / "before.pdf", b"q 10 40 45 40 re W n 2 w 20 60 m 150 60 l S Q")
    after = make_pdf(tmp_path / "after.pdf", b"q 10 40 85 40 re W n 2 w 20 60 m 150 60 l S Q")
    output = tmp_path / "out.pdf"
    export_pdf_result(before, after, output)
    image = render(output)
    assert neighborhood(image, 40, 60, (0, 0, 0))
    assert not neighborhood(image, 40, 60, RED)
    assert neighborhood(image, 80, 60, RED)
    assert neighborhood(image, 100, 60, WHITE)


def test_circle_chords_follow_curve_filter(tmp_path):
    from math import cos, sin, tau

    points = [(50 + 20 * cos(tau * i / 16), 50 + 20 * sin(tau * i / 16)) for i in range(16)]
    strokes = "".join(f"{a} {b} m {c} {d} l S\n"
                      for (a, b), (c, d) in zip(points, points[1:] + points[:1]))
    path = make_pdf(tmp_path / "circle.pdf", f"1 w\n{strokes}15 50 m 30 50 l S".encode())
    page, = analyze_pdf(path).pages
    items, _ = normalize_page(page, frozenset({"line", "curve"}), .1)
    circle, leader = items
    assert circle.kind == "curve" and circle.properties["circle"]
    assert len(circle.object_paths) == 16 and leader.kind == "line"
    output = tmp_path / "out.pdf"
    export_pdf_result(path, path, output, ComparisonOptions(exclude={"curve"}),
                      PdfExportOptions(hide_excluded={"curve"}))
    image = render(output)
    assert neighborhood(image, 50, 70, WHITE, width=1)
    assert neighborhood(image, 20, 50, (0, 0, 0), width=1)


def test_four_bezier_arcs_form_one_circle(tmp_path):
    source = make_pdf(tmp_path / "arcs.pdf", b"""
        70 50 m 70 61.0457 61.0457 70 50 70 c S
        30 50 m 30 61.0457 38.9543 70 50 70 c S
        30 50 m 30 38.9543 38.9543 30 50 30 c S
        50 30 m 61.0457 30 70 38.9543 70 50 c S
    """)
    page, = analyze_pdf(source).pages
    items, _ = normalize_page(page, frozenset({"curve"}), .1)
    circle, = items
    assert circle.properties["circle"]
    assert len(circle.object_paths) == 4
    assert sum(op == "c" for op, _ in circle.vector) == 4


def test_framed_diagonal_hatch_and_unclipped_internal_stroke(tmp_path):
    frame = b"1 w 20 60 30 10 re S\n"
    diagonals = "".join(f"{x} 55 m {x+20} 75 l S\n" for x in range(10, 40, 5))
    content = frame + (f".4 w q 20 60 30 10 re W n\n{diagonals}Q\n"
                       "41 64 m 47 64 l S\n70 60 30 10 re S").encode()
    source = make_pdf(tmp_path / "legend.pdf", content)
    page, = analyze_pdf(source).pages
    groups, _ = normalize_page(page, frozenset({"hatch"}), .1)
    hatch, = groups
    assert len(hatch.object_paths) == 7
    output = tmp_path / "hidden.pdf"
    export_pdf_result(source, source, output, options=PdfExportOptions(hide_excluded={"hatch"}))
    image = render(output)
    assert neighborhood(image, 44, 64, WHITE, width=1)
    assert neighborhood(image, 20, 65, (0, 0, 0), width=1)


def clipped_test_wall(tmp_path, name, end=80, pitch=4, *, shared_path=False):
    clip = f"q 20 20 {end - 20} 12 re W n"
    strokes = [f"{x} 12 m {x + 25} 37 l" for x in range(10, end, pitch)]
    if shared_path:
        frame = f"20 32 m 20 20 l {end} 20 l {end} 32 l S"
        ink = f"20 32 m {end} 32 l {' '.join(strokes)} S"
    else:
        frame = f"20 20 {end - 20} 12 re S"
        ink = " S ".join(strokes) + " S"
    return make_pdf(tmp_path / name, f".6 w {frame} {clip} {ink} Q".encode())


@pytest.mark.parametrize("exclude", [frozenset(), frozenset({"hatch"})])
@pytest.mark.parametrize("shorten", [False, True])
@pytest.mark.parametrize("shared_path", [False, True])
def test_clipped_hatch_frame_marks_only_the_changed_wall_end(tmp_path, exclude, shorten, shared_path):
    short = clipped_test_wall(tmp_path, "short.pdf", shared_path=shared_path)
    long = clipped_test_wall(tmp_path, "long.pdf", 92, shared_path=shared_path)
    before, after = (long, short) if shorten else (short, long)
    dest = tmp_path / "marked.pdf"
    report = export_pdf_result(before, after, dest, ComparisonOptions(exclude=exclude),
                               collect_comparisons=True)
    page, = report.page_comparisons
    assert sum(e.kind == "hatch" for e in page.after_elements) == int("hatch" not in exclude)
    image = render(dest, scale=12)
    color = GOLD if shorten else RED
    for y in (20, 32):
        assert neighborhood(image, 86, y, color, scale=12)
        assert neighborhood(image, 45, y, (0, 0, 0), scale=12)
        assert not neighborhood(image, 45, y, RED, scale=12)
        assert not neighborhood(image, 45, y, GOLD, scale=12)
    if exclude:
        assert not neighborhood(image, 86, 26, color, scale=12)


@pytest.mark.parametrize("shared_path", [False, True])
def test_clipped_hatch_pitch_change_leaves_frame_unchanged_when_excluded(tmp_path, shared_path):
    before = clipped_test_wall(tmp_path, "dense.pdf", shared_path=shared_path)
    after = clipped_test_wall(tmp_path, "sparse.pdf", pitch=7, shared_path=shared_path)
    options = ComparisonOptions(exclude=frozenset())
    included = export_pdf_result(before, after, tmp_path / "included.pdf", options,
                                 collect_comparisons=True)
    page, = included.page_comparisons
    changed = [change for change in page.changes if change.category != "unchanged"]
    assert len(changed) == 1
    assert page.after_elements[changed[0].after_id].kind == "hatch"
    excluded = export_pdf_result(before, after, tmp_path / "excluded.pdf", ComparisonOptions())
    assert excluded.marked_changes == 0


@pytest.mark.parametrize("exclude", [frozenset(), frozenset({"hatch"})])
@pytest.mark.parametrize("native", [False, True])
def test_narrow_clipped_transverse_hatch_keeps_contour_and_foreign_stroke(tmp_path, exclude, native):
    def pattern(pdf, page):
        cell = pdf.make_stream(b".14 w 0 1 m 2 1 l S")
        cell.Type = pikepdf.Name.Pattern
        cell.PatternType = cell.PaintType = cell.TilingType = 1
        cell.BBox = pikepdf.Array([0, 0, 2, 4])
        cell.XStep, cell.YStep = 2, 4
        cell.Matrix = pikepdf.Array([1, 0, 0, 1, 49, 20])
        cell.Resources = pikepdf.Dictionary()
        page.Resources.Pattern = pikepdf.Dictionary(P=cell)

    def plan(name, pitch, foreign_end, tiling=False):
        frame = "1 w 49 20 2 60 re S"
        clip = "q 49 20 2 60 re W n"
        strokes = "".join(f"48 {y} m 52 {y} l S " for y in range(21, 80, pitch))
        foreign = f"49 45.3 m {foreign_end} 45.3 l S"
        hatch = "/Pattern cs /P scn 49 20 2 60 re f" if tiling else f".14 w {strokes}"
        return make_pdf(tmp_path / name, f"{frame} {clip} {hatch} .14 w {foreign} Q".encode(),
                        book=pattern if tiling else None)

    before = plan("before.pdf", 4, 49.4, native)
    after = plan("after.pdf", 4 if native else 3, 50.3)
    output = tmp_path / "result.pdf"
    report = export_pdf_result(before, after, output, ComparisonOptions(tolerance_mm=.1, exclude=exclude),
                               collect_comparisons=True)
    page, = report.page_comparisons
    changed = [change for change in page.changes if change.category != "unchanged"]
    kinds = {elements[ref].kind for change in changed for elements, ref in
             ((page.before_elements, change.before_id), (page.after_elements, change.after_id)) if ref is not None}
    assert kinds == ({"line"} if exclude or native else {"line", "hatch"})
    assert sum(change.category != "unchanged" and change.after_id is not None
               and page.after_elements[change.after_id].kind == "line" for change in changed) == 1
    image = render(output, scale=12)
    assert neighborhood(image, 49, 65, (0, 0, 0), scale=12, width=1)
    if exclude:
        assert not neighborhood(image, 50, 60, RED, scale=12, width=2)


def test_bounded_stroke_hatch_export_filter(tmp_path):
    rails = "1 w 20 18 m 20 75 l S 26 18 m 26 75 l S\n"
    hatches = "".join(f"20 {y} m 26 {y} l S\n" for y in (*range(20, 41, 2), *range(50, 71, 2)))
    # Identical repeated lines without enclosing rails remain individual lines.
    other = "".join(f"80 {y} m 86 {y} l S\n" for y in range(20, 41, 2))
    source = make_pdf(tmp_path / "strip.pdf", (rails + hatches + other).encode())
    page, = analyze_pdf(source).pages
    items, _ = normalize_page(page, frozenset({"line", "hatch"}), .1)
    groups = [item for item in items if item.kind == "hatch"]
    assert len(groups) == 2
    assert all(len(group.object_paths) == 11 for group in groups)
    assert sum(item.kind == "line" for item in items) == 13

    output = tmp_path / "out.pdf"
    export_pdf_result(source, source, output, options=PdfExportOptions(hide_excluded={"hatch"}))
    image = render(output)
    assert neighborhood(image, 23, 20, WHITE, width=1)
    assert neighborhood(image, 20, 30, (0, 0, 0), width=1)
    assert neighborhood(image, 83, 20, (0, 0, 0), width=1)


@pytest.mark.parametrize("mode, expected, pixel", [
    ("original", (0, 255, 0), (20, 190, 230)),
    ("black", (182, 182, 182), (255, 255, 255)),
    ("grayscale", (182, 182, 182), (144, 144, 144)),
])
def test_plan_modes_independent_of_custom_changes(tmp_path, mode, expected, pixel):
    common = b"""
        q /DeviceRGB cs 0 1 0 sc 20 30 40 20 re f Q
        q 40 0 0 40 100 40 cm /Im Do Q
        BT /F1 11 Tf 20 120 Td (Original font) Tj ET
    """
    before = make_pdf(tmp_path / "old.pdf", common + b"10 60 m 50 60 l S", image=True)
    after = make_pdf(tmp_path / "new.pdf", common + b"10 90 m 50 90 l S", image=True)
    output = tmp_path / "out.pdf"
    options = PdfExportOptions(new_color="#1234FF", old_color="#B00060", plan_mode=mode)
    export_pdf_result(before, after, output, ComparisonOptions(max_move_mm=1), options)
    rendered = render(output)
    assert neighborhood(rendered, 30, 40, expected)
    assert neighborhood(rendered, 110, 50, pixel)
    assert neighborhood(rendered, 25, 90, (18, 52, 255))
    assert neighborhood(rendered, 25, 60, (176, 0, 96))
    assert any(getattr(element, "text", None) == "Original font"
               for element in analyze_pdf(output).pages[0].elements)
    with pikepdf.open(output) as saved:
        assert saved.pages[0].Resources.Font.F1.BaseFont == pikepdf.Name.Courier


def test_ambiguous_changes_never_get_marker(tmp_path):
    before = make_pdf(tmp_path / "old.pdf", b"2 w 50 50 m 100 50 l S")
    after = make_pdf(tmp_path / "new.pdf", b"2 w 50 44 m 100 44 l S 50 56 m 100 56 l S")
    output = tmp_path / "result.pdf"
    report = export_pdf_result(before, after, output)
    assert report.uncertain_changes == 1 and report.marked_changes == 0
    assert render(after).tobytes() == render(output).tobytes()


MIXED_DRAWING_KINDS = tuple(kind for kind in KINDS if kind not in {"hatch", "dimension", "axis"})


@pytest.mark.parametrize("hidden", [
    frozenset(group)
    for size in range(len(MIXED_DRAWING_KINDS) + 1)
    for group in combinations(MIXED_DRAWING_KINDS, size)
])
def test_all_hide_combinations_on_nested_mixed_content(drawing, tmp_path, hidden):
    output = tmp_path / "result.pdf"
    report = export_pdf_result(
        drawing, drawing, output,
        ComparisonOptions(exclude=frozenset(KINDS)),
        PdfExportOptions(plan_mode="grayscale", hide_excluded=hidden),
    )
    assert report.marked_changes == 0
    document = analyze_pdf(output)
    elements, warnings = normalize_page(document.pages[0], frozenset(KINDS), 0.1)
    assert warnings == []
    assert {element.kind for element in elements} == set(MIXED_DRAWING_KINDS) - hidden
    image = render(output, scale=1)
    assert all(r == g == b for r, g, b in pixels(image))
    if len(hidden) == len(MIXED_DRAWING_KINDS):
        assert image.getextrema() == ((255, 255),) * 3


def test_one_reused_form_occurrence_is_marked(tmp_path):
    def reused(pdf, page):
        form = pdf.make_stream(b"1 0 1 RG 2 w 0 0 m 40 0 l S")
        form.Type = pikepdf.Name.XObject
        form.Subtype = pikepdf.Name.Form
        form.BBox = pikepdf.Array([-2, -3, 43, 5])
        form.Resources = pikepdf.Dictionary()
        nested = pdf.make_stream(b"/F Do")
        nested.Type = pikepdf.Name.XObject
        nested.Subtype = pikepdf.Name.Form
        nested.BBox = form.BBox
        nested.Resources = pikepdf.Dictionary(XObject=pikepdf.Dictionary(F=form))
        page.Resources.XObject = pikepdf.Dictionary(N=nested)

    first = b"q 1 0 0 1 20 25 cm /N Do Q "
    before = make_pdf(tmp_path / "before.pdf", first + b"q 1 0 0 1 20 75 cm /N Do Q", book=reused)
    after = make_pdf(tmp_path / "after.pdf", first + b"q 1 0 0 1 20 85 cm /N Do Q", book=reused)
    output = tmp_path / "result.pdf"
    export_pdf_result(before, after, output)
    rendered = render(output)
    assert neighborhood(rendered, 35, 25, (255, 0, 255))
    assert neighborhood(rendered, 35, 75, GOLD)
    assert neighborhood(rendered, 35, 85, RED)
    assert not neighborhood(rendered, 35, 25, RED)


def test_clipping_and_curve_commands_are_retained(tmp_path):
    unchanged = b"q 15 20 30 20 re W n 0 1 0 rg 0 10 70 50 re f Q"
    before = make_pdf(tmp_path / "before.pdf", unchanged + b" 20 90 m 40 130 70 130 90 90 c S")
    after = make_pdf(tmp_path / "after.pdf", unchanged + b" 20 97 m 40 137 70 137 90 97 c S")
    output = tmp_path / "result.pdf"
    export_pdf_result(before, after, output, options=PdfExportOptions(plan_mode="black"))
    rendered = render(output)
    assert neighborhood(rendered, 20, 25, (182, 182, 182))
    assert neighborhood(rendered, 60, 25, WHITE)
    with pikepdf.open(output) as pdf:
        page = pdf.pages[0]
        assert "W" in {str(item.operator) for item in pikepdf.parse_content_stream(page)}
        overlay, = page.Resources.XObject.values()
        curves = [item for item in pikepdf.parse_content_stream(overlay) if str(item.operator) == "c"]
        assert len(curves) == 4  # Two white underlays, then both coloured curves.
        assert [tuple(c.operands) for c in curves[:2]] == [tuple(c.operands) for c in curves[2:]]


def test_removed_text_and_existing_image_stay_pdf_objects(tmp_path):
    before = make_pdf(tmp_path / "before.pdf", b"""
        BT /F1 12 Tf 20 100 Td (Alt) Tj ET
        q 30 0 0 30 100 40 cm /Im Do Q
    """, image=True)
    after = make_pdf(tmp_path / "after.pdf", b"")
    output = tmp_path / "result.pdf"
    export_pdf_result(before, after, output)
    elements = analyze_pdf(output).pages[0].elements
    assert any(getattr(element, "text", "") == "Alt" for element in elements)
    assert any(getattr(element, "pixel_size", None) == (1, 1) for element in elements)
    assert neighborhood(render(output), 100, 55, GOLD)


def test_preserves_page_metadata_and_old_only_pages(tmp_path):
    before = make_pdf(tmp_path / "before.pdf", b"20 20 m 40 20 l S")
    with pikepdf.open(before, allow_overwriting_input=True) as pdf:
        old_only = pdf.add_blank_page(page_size=(270, 500))
        old_only.obj.CropBox = pikepdf.Array([10, 20, 250, 490])
        old_only.obj.Rotate = 270
        old_only.obj.UserUnit = 2
        old_only.Contents = pdf.make_stream(b"2 w 20 70 m 50 70 l S")
        pdf.save()
    after = make_pdf(tmp_path / "after.pdf", b"20 20 m 40 20 l S")
    with pikepdf.open(after, allow_overwriting_input=True) as pdf:
        page = pdf.pages[0]
        page.obj.TrimBox = pikepdf.Array([5, 5, 170, 140])
        page.obj.Rotate = 90
        page.obj.UserUnit = 3
        pdf.save()
    output = tmp_path / "result.pdf"
    export_pdf_result(before, after, output)
    with pikepdf.open(output) as pdf:
        first, second = pdf.pages
        assert tuple(first.obj.TrimBox) == (5, 5, 170, 140)
        assert (first.obj.Rotate, first.obj.UserUnit) == (90, 3)
        assert tuple(second.obj.MediaBox) == (0, 0, 270, 500)
        assert tuple(second.obj.CropBox) == (10, 20, 250, 490)
        assert (second.obj.Rotate, second.obj.UserUnit) == (270, 2)
    rendered = render(output, index=1)
    assert any(max(abs(a - b) for a, b in zip(pixel, GOLD)) <= 4 for pixel in pixels(rendered))


def test_cli_options_input_protection_and_validation(tmp_path):
    before = make_pdf(tmp_path / "before.pdf", b"20 20 m 40 20 l S")
    after = make_pdf(tmp_path / "after.pdf", b"")
    original = before.read_bytes()
    output = tmp_path / "result.pdf"
    command = [sys.executable, "-m", "plancheck", "export-pdf", str(before), str(after)]
    subprocess.run(
        [*command, str(output), "--plan-colors", "black", "--new-color", "#005500"],
        check=True,
    )
    assert output.is_file()
    assert subprocess.run([*command, str(before)], capture_output=True).returncode == 1
    assert subprocess.run([*command, str(output), "--hide-excluded", "line"], capture_output=True).returncode == 1
    assert before.read_bytes() == original


def test_overlay_inherits_transformed_form_clip(tmp_path):
    def nested(pdf, page):
        form = pdf.make_stream(b"2 w -10 0 m 80 0 l S")
        form.Type = pikepdf.Name.XObject
        form.Subtype = pikepdf.Name.Form
        form.BBox = pikepdf.Array([-15, -3, 85, 4])
        form.Resources = pikepdf.Dictionary()
        page.Resources.XObject = pikepdf.Dictionary(F=form)

    before = make_pdf(
        tmp_path / "before.pdf",
        b"q 35 30 30 60 re W n 1 0 0 1 10 40 cm /F Do Q",
        book=nested,
    )
    after = make_pdf(
        tmp_path / "after.pdf",
        b"q 35 30 30 60 re W n 1 0 0 1 10 50 cm /F Do Q",
        book=nested,
    )
    output = tmp_path / "result.pdf"
    report = export_pdf_result(before, after, output)
    assert report.warnings == ()
    rendered = render(output)
    assert neighborhood(rendered, 50, 40, GOLD)
    assert neighborhood(rendered, 50, 50, RED)
    for y in (40, 50):
        assert neighborhood(rendered, 20, y, WHITE)
        assert neighborhood(rendered, 75, y, WHITE)


@pytest.mark.parametrize(
    ("mode", "ink", "fill", "light_fill"),
    [("black", (0, 0, 0), 98, 204), ("gray", (187, 187, 190), 190, 230)],
)
def test_plan_colors_keep_white_and_near_white_label_backgrounds(tmp_path, mode, ink, fill, light_fill):
    source = make_pdf(tmp_path / "source.pdf", b"""
        .3 .4 .5 rg 2 w 5 15 120 75 re B
        q .8 g 95 55 20 20 re f Q
        q .996078 1 .996078 rg 15 25 30 40 re f Q
        q 0 0 0 0 k 55 25 30 40 re f Q
        BT /F1 24 Tf 21 35 Td (A) Tj 40 0 Td (1) Tj ET
    """)
    output = tmp_path / "result.pdf"
    export_pdf_result(source, source, output, options=PdfExportOptions(plan_mode=mode))
    rendered = render(output)
    assert neighborhood(rendered, 18, 58, WHITE)
    assert neighborhood(rendered, 58, 58, WHITE)
    assert neighborhood(rendered, 105, 45, (fill,) * 3)
    assert neighborhood(rendered, 105, 65, (light_fill,) * 3)
    assert neighborhood(rendered, 105, 15, ink)
    for label_area in ((20, 34, 37, 55), (60, 34, 77, 55)):
        x0, y0, x1, y1 = label_area
        glyph = rendered.crop((4 * x0, rendered.height - 4 * y1, 4 * x1, rendered.height - 4 * y0))
        colors = {color for _, color in glyph.getcolors(glyph.width * glyph.height)}
        assert WHITE in colors and ink in colors
    texts = {element.text.strip() for element in analyze_pdf(output).pages[0].elements if element.kind == "text"}
    assert texts == {"A", "1"}


def test_black_plan_preserves_original_graphics_state_alpha(tmp_path):
    def with_alpha(pdf, page):
        page.Resources.ExtGState = pikepdf.Dictionary(Faint=pikepdf.Dictionary(ca=0.5))

    source = make_pdf(
        tmp_path / "source.pdf", b"q /Faint gs 0 0 1 rg 20 30 40 30 re f Q", book=with_alpha,
    )
    output = tmp_path / "result.pdf"
    export_pdf_result(source, source, output, options=PdfExportOptions(plan_mode="black"))
    assert neighborhood(render(output), 30, 40, (137, 137, 137))
    with pikepdf.open(output) as pdf:
        assert float(pdf.pages[0].Resources.ExtGState.Faint.ca) == 0.5


def test_inline_image_is_recolored_or_removed(tmp_path):
    source = make_pdf(
        tmp_path / "source.pdf",
        b"q 30 0 0 30 30 30 cm BI /W 1 /H 1 /BPC 8 /CS /RGB ID \x00\xff\x00\nEI Q",
    )
    gray = tmp_path / "gray.pdf"
    hidden = tmp_path / "hidden.pdf"
    options = ComparisonOptions(exclude={"image"})
    export_pdf_result(source, source, gray, options, PdfExportOptions(plan_mode="grayscale"))
    assert neighborhood(render(gray), 40, 40, (150, 150, 150))
    export_pdf_result(source, source, hidden, options, PdfExportOptions(hide_excluded={"image"}))
    assert neighborhood(render(hidden), 40, 40, WHITE)
    assert analyze_pdf(hidden).pages[0].elements == ()


def test_unassigned_filter_handles_form_reused_inside_and_outside_layer(tmp_path):
    from plancheck.pdf_layers import UNASSIGNED_LAYER, read_layers, write_layer_preview

    source, preview, blank = (tmp_path / name for name in ("source.pdf", "preview.pdf", "blank.pdf"))
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(200, 160))
        layer = pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.OCG, Name=pikepdf.String("Wände")))
        pdf.Root.OCProperties = pikepdf.Dictionary(
            OCGs=pikepdf.Array([layer]), D=pikepdf.Dictionary(),
        )
        form = pdf.make_stream(b"0 0 24 24 re f")
        form.Type = pikepdf.Name.XObject
        form.Subtype = pikepdf.Name.Form
        form.BBox = pikepdf.Array([0, 0, 24, 24])
        form.Resources = pikepdf.Dictionary()
        page.Resources = pikepdf.Dictionary(
            Properties=pikepdf.Dictionary(W=layer), XObject=pikepdf.Dictionary(F=form),
        )
        page.Contents = pdf.make_stream(
            b"q 1 0 0 1 30 40 cm /F Do Q "
            b"/OC /W BDC q 1 0 0 1 100 40 cm /F Do Q EMC"
        )
        pdf.save(source)
    with pikepdf.open(source) as pdf:
        named, unassigned = read_layers(pdf, include_unassigned=True)
    assert unassigned.key == UNASSIGNED_LAYER

    write_layer_preview(source, preview, {unassigned.key: False})
    image = render(preview, scale=1)
    assert image.getpixel((40, 100)) == (255, 255, 255)
    assert image.getpixel((110, 100)) == (0, 0, 0)

    write_layer_preview(source, blank, {unassigned.key: False, named.key: False})
    assert render(blank, scale=1).getextrema() == ((255, 255),) * 3


def test_hatch_comparison_opt_in_and_output_filter(tmp_path):
    from plancheck import compare_pdfs

    def create(name, step):
        def install_pattern(pdf, page):
            cell = pdf.make_stream(b"0 G 1 w 2 0 m 2 8 l S")
            cell.Type = pikepdf.Name.Pattern
            cell.PatternType = cell.PaintType = cell.TilingType = 1
            cell.BBox = pikepdf.Array([0, 0, 8, 8])
            cell.XStep, cell.YStep = step, 8
            cell.Resources = pikepdf.Dictionary()
            form = pdf.make_stream(b"/Pattern cs /P scn 20 20 60 60 re B")
            form.Type = pikepdf.Name.XObject
            form.Subtype = pikepdf.Name.Form
            form.BBox = pikepdf.Array([0, 0, 200, 160])
            form.Resources = pikepdf.Dictionary(Pattern=pikepdf.Dictionary(P=cell))
            page.Resources.XObject = pikepdf.Dictionary(Form=form)
        return make_pdf(tmp_path / name, b"/Form Do 0 g 100 20 30 30 re f", book=install_pattern)

    before = create("old.pdf", 8)
    after = create("new.pdf", 12)
    assert all(c.category == "unchanged" for c in compare_pdfs(before, after).pages[0].changes)
    enabled = compare_pdfs(before, after, ComparisonOptions(exclude=frozenset()))
    page, = enabled.pages
    changed, = [c for c in page.changes if c.category != "unchanged"]
    assert changed.category == "properties_changed"
    assert page.after_elements[changed.after_id].kind == "hatch"

    kept, hidden = tmp_path / "keep.pdf", tmp_path / "hide.pdf"
    assert export_pdf_result(before, after, kept, options=PdfExportOptions(plan_mode="gray")).marked_changes == 0
    assert render(kept).getpixel((4 * 26, 4 * 120)) != WHITE
    export_pdf_result(before, after, hidden, options=PdfExportOptions(hide_excluded={"hatch"}))
    kinds = frozenset(KINDS)
    elements, _ = normalize_page(analyze_pdf(hidden).pages[0], kinds, 0.1)
    assert {element.kind for element in elements} == {"line", "area"}
    assert render(hidden).getpixel((4 * 26, 4 * 120)) == WHITE

def test_dimensions_default_keep_output_and_can_be_compared_or_hidden(tmp_path):
    from plancheck import compare_pdfs

    geometry = b"""
        20 60 m 80 60 l S
        20 50 m 20 64 l S 18 58 m 22 62 l S
        80 50 m 80 64 l S 78 58 m 82 62 l S
        20 110 m 80 110 l S
    """

    def plan(name, label):
        content = b"BT /F1 8 Tf 42 62 Td (" + label + b") Tj ET"
        return make_pdf(tmp_path / name, geometry + content)

    before, after = plan("old.pdf", b"3,60"), plan("new.pdf", b"3,92")
    default_page, = compare_pdfs(before, after).pages
    assert all(c.category == "unchanged" for c in default_page.changes)
    page, = compare_pdfs(before, after, ComparisonOptions(exclude=frozenset())).pages
    change, = [c for c in page.changes if c.category != "unchanged"]
    assert change.category == "properties_changed"
    assert page.after_elements[change.after_id].kind == "dimension"
    assert page.after_elements[change.after_id].properties["measurements"] == ("3.92",)

    kept, hidden, lines_hidden = (tmp_path / f"{name}.pdf" for name in ("kept", "hidden", "lines-hidden"))
    export_pdf_result(before, after, kept)
    assert render(kept).tobytes() == render(after).tobytes()
    export_pdf_result(before, after, hidden, options=PdfExportOptions(hide_excluded={"dimension"}))
    assert render(hidden).crop((0, 4 * 80, 800, 640)).getextrema() == ((255, 255),) * 3
    assert neighborhood(render(hidden), 40, 110, (0, 0, 0))
    export_pdf_result(before, after, lines_hidden,
                      ComparisonOptions(exclude={"dimension", "line", "text"}),
                      PdfExportOptions(hide_excluded={"line", "text"}))
    assert neighborhood(render(lines_hidden), 40, 60, (0, 0, 0))
    assert not neighborhood(render(lines_hidden), 40, 110, (0, 0, 0))


def test_export_marks_contiguous_line_with_mixed_widths(tmp_path):
    old = make_pdf(tmp_path / "old.pdf", b".5 w 25 40 m 60 40 l S 3 w 60 40 m 110 40 l S")
    new = make_pdf(tmp_path / "new.pdf", b".5 w 25 50 m 60 50 l S 3 w 60 50 m 110 50 l S")
    output = tmp_path / "result.pdf"
    report = export_pdf_result(old, new, output, collect_comparisons=True)
    assert report.marked_changes == 1 and report.uncertain_changes == 0
    assert report.page_comparisons[0].changes[0].category == "moved"
    rendered = render(output)
    assert neighborhood(rendered, 40, 40, GOLD)
    assert neighborhood(rendered, 40, 50, RED)
    assert neighborhood(rendered, 90, 40, GOLD)
    assert neighborhood(rendered, 90, 50, RED)


@pytest.mark.parametrize("encoding", ["pattern", "strokes"])
@pytest.mark.parametrize("revision", ["phase", "recolor", "longer", "shorter", "material"])
def test_hatch_compares_extent_and_material_independently(tmp_path, encoding, revision):
    def fixture(name, width, phase, alternating, recolor=False):
        path = tmp_path / name
        ink = "1 0 1 RG" if recolor else "0 G"
        if encoding == "strokes":
            strokes = "".join(
                f"{x + phase} 20 m {x + phase + 60} 80 l "
                + ("[5 3] 0 d S [] 0 d\n" if alternating and i % 2 else "S\n")
                for i, x in enumerate(range(-40, 160, 8))
            )
            return make_pdf(path, (
                f"1 w 20 20 {width} 60 re S q 20 20 {width} 60 re W n .25 w {ink}\n{strokes} Q"
            ).encode())

        def pattern(pdf, page):
            dash = "[5 3] 0 d " if alternating else ""
            cell = pdf.make_stream(f".25 w {ink} 0 0 m 16 16 l S {dash} 8 0 m 24 16 l S".encode())
            cell.Type = pikepdf.Name.Pattern
            cell.PatternType = cell.PaintType = cell.TilingType = 1
            cell.BBox = pikepdf.Array([0, 0, 16, 16])
            cell.XStep = cell.YStep = 16
            cell.Matrix = pikepdf.Array([1, 0, 0, 1, phase, 0])
            cell.Resources = pikepdf.Dictionary()
            page.Resources.Pattern = pikepdf.Dictionary(P=cell)

        return make_pdf(path, f"/Pattern cs /P scn 20 20 {width} 60 re f".encode(), book=pattern)

    before = fixture("before.pdf", 75, 0, False)
    width = {"longer": 125, "shorter": 50}.get(revision, 75)
    after = fixture("after.pdf", width, 1 if revision == "phase" else 0, revision == "material",
                    recolor=revision == "recolor")
    output = tmp_path / "result.pdf"
    comparison = ComparisonOptions(exclude=frozenset(KINDS) - {"hatch"})
    report = export_pdf_result(before, after, output, comparison, collect_comparisons=True)
    change, = report.page_comparisons[0].changes
    image = render(output)

    def color_at(x, y):
        return image.getpixel((4 * x, image.height - 1 - 4 * y))

    def tinted(x, y, yellow=False):
        r, g, b = color_at(x, y)
        return (g - b > 10) if yellow else (r - g > 20)

    if revision in {"phase", "recolor"}:
        assert change.category == "unchanged"
        assert report.marked_changes == 0
        assert image.tobytes() == render(after).tobytes()
    elif revision == "material":
        assert change.category == "properties_changed"
        assert change.before_region_wkt == ""
        assert tinted(55, 43)
        assert export_pdf_result(before, after, output, comparison,
                                 PdfExportOptions(show_new_marks=False)).marked_changes == 0
    else:
        assert change.category == "geometry_changed"
        assert not tinted(52, 42) and not tinted(52, 42, yellow=True)
        if revision == "longer":
            assert change.before_region_wkt == ""
            assert tinted(114, 46)
        else:
            assert change.after_region_wkt == ""
            assert tinted(84, 46, yellow=True)


@pytest.mark.parametrize("case", ["shift", "extend", "shorten", "label", "insert", "remove", "anchored", "parallel", "tied", "interior"])
def test_experimental_dimension_comparison_marks_only_local_changes(tmp_path, case):
    from shapely import from_wkt

    from plancheck import compare_pdfs

    def dimension(y, stations, labels, label_shift=0):
        content = [f"{stations[0]} {y} m {stations[-1]} {y} l S"]
        for x in stations:
            content.extend([f"{x} {y-10} m {x} {y+4} l S",
                            f"{x-2} {y-2} m {x+2} {y+2} l S"])
        for left, right, value in zip(stations, stations[1:], labels):
            content.append(f"BT /F1 8 Tf {(left+right)/2-8+label_shift} {y+2} Td ({value}) Tj ET")
        return " ".join(content)

    old_stations = (20, 50, 80) if case == "remove" else (20, 80)
    new_stations = {"extend": (20, 92), "shorten": (20, 68), "insert": (20, 50, 80)}.get(case, (20, 80))
    old_labels = ("1,80", "1,80") if case == "remove" else ("3,60",)
    new_labels = {"label": ("3,92",), "insert": ("1,80", "1,80")}.get(case, ("3,60",))
    old_ink = dimension(60, old_stations, old_labels)
    new_ink = dimension(70 if case == "shift" else 60, new_stations, new_labels, 4 if case == "shift" else 0)
    if case == "anchored":
        old_ink += " " + dimension(76, old_stations, ("4,60",))
        new_ink += " " + dimension(75, new_stations, ("4,60",))
    elif case == "parallel":
        old_ink += " " + dimension(80, old_stations, old_labels)
        new_ink = dimension(66, new_stations, new_labels) + " " + dimension(86, new_stations, new_labels)
    elif case == "interior":
        old_ink = " ".join(dimension(y, (20, 50, 80), ("1,80", "1,80")) for y in (60, 80))
        new_ink = " ".join(dimension(y, (20, 45, 80), ("1,50", "2,10")) for y in (60, 80))
    elif case == "tied":
        new_ink = dimension(50, new_stations, new_labels) + " " + dimension(70, new_stations, new_labels)
    # A crossing independent bauteil edge is still compared when dimensions are excluded.
    old = make_pdf(tmp_path / "old.pdf", (old_ink + " 36 28 m 36 100 l S").encode())
    new = make_pdf(tmp_path / "new.pdf", (new_ink + " 36 28 m 36 123 l S").encode())
    included = ComparisonOptions(exclude=set(), experimental_dimensions=True)
    excluded = ComparisonOptions(experimental_dimensions=True)
    for options in (included, excluded):
        page, = compare_pdfs(old, new, options).pages
        assert any(c.category != "unchanged" and c.after_id is not None
                   and page.after_elements[c.after_id].kind == "line" for c in page.changes)
        dimension_changes = [c for c in page.changes if c.after_id is not None
                             and page.after_elements[c.after_id].kind == "dimension"]
        if options is excluded:
            assert not dimension_changes
        elif case in {"anchored", "parallel"}:
            assert len(dimension_changes) == 2
            assert all(c.category == "unchanged" for c in dimension_changes)
        elif case == "interior":
            assert len(dimension_changes) == 2
            for change in dimension_changes:
                assert change.category == "geometry_changed"
                assert from_wkt(change.after_region_wkt).bounds[0] > 20 * 25.4 / 72
                assert from_wkt(change.after_region_wkt).bounds[2] < 80 * 25.4 / 72
        elif case == "tied":
            assert not dimension_changes
            assert any(c.category == "uncertain" and len(c.candidate_after_ids) == 2 for c in page.changes)
        else:
            change, = dimension_changes
            if case == "shift":
                assert change.category == "unchanged"
            elif case == "label":
                assert change.category == "properties_changed"
                assert from_wkt(change.after_region_wkt).bounds[1] > 60 * 25.4 / 72
            elif case == "extend":
                assert change.before_region_wkt == ""
                assert from_wkt(change.after_region_wkt).bounds[0] == pytest.approx(80 * 25.4 / 72)
            elif case == "shorten":
                assert change.after_region_wkt == ""
                assert from_wkt(change.before_region_wkt).bounds[0] == pytest.approx(68 * 25.4 / 72)
            else:
                region = change.after_region_wkt if case == "insert" else change.before_region_wkt
                assert from_wkt(region).bounds[0] > 20 * 25.4 / 72
                assert from_wkt(region).bounds[2] < 80 * 25.4 / 72
    if case in {"extend", "shorten"}:
        output = tmp_path / "marks.pdf"
        export_pdf_result(old, new, output, included)
        rendered = render(output)
        assert neighborhood(rendered, 25, 60, (0, 0, 0))
        color = RED if case == "extend" else GOLD
        assert neighborhood(rendered, 87 if case == "extend" else 75, 60, color)


@pytest.mark.parametrize("before,after,category", [
    ((60, "3,60"), (70, "3,60"), "unchanged"),
    ((60, "3,60"), (60, "3,92"), "uncertain"),
])
def test_experimental_dimension_annotations_use_explicit_pdf_endpoints(tmp_path, before, after, category):
    from plancheck import compare_pdfs

    paths = []
    for index, (y, label) in enumerate((before, after)):
        path = tmp_path / f"annotation-{index}.pdf"
        with pikepdf.Pdf.new() as pdf:
            page = pdf.add_blank_page()
            page.obj.Annots = pikepdf.Array([
                pikepdf.Dictionary(Type=pikepdf.Name.Annot, Subtype=pikepdf.Name.Line,
                                   IT=pikepdf.Name.LineDimension, Contents=label, F=4,
                                   Rect=pikepdf.Array([20, y-2, 80, y+2]),
                                   L=pikepdf.Array([20, y, 80, y])),
            ])
            pdf.save(path)
        paths.append(path)
    options = ComparisonOptions(exclude=set(), experimental_dimensions=True)
    page, = compare_pdfs(*paths, options).pages
    change, = page.changes
    assert change.category == category
    assert page.before_elements[0].properties["measurements"] == ("3.60",)
    options = ComparisonOptions(experimental_dimensions=True)
    page, = compare_pdfs(*paths, options).pages
    assert not page.changes


@pytest.mark.parametrize("extend", [False, True])
def test_experimental_drawn_dimension_compares_ink_without_inventing_a_value(tmp_path, extend):
    from plancheck import compare_pdfs

    def drawn(end, glyph_top):
        geometry = f"""
            20 60 m {end} 60 l 20 54 m 20 66 l {end} 54 m {end} 66 l
            19 59 m 21 61 l {end-1} 59 m {end+1} 61 l S
            47 61 m 47 {glyph_top} l S 49 61 m 49 64 l S 51 61 m 51 64 l S
        """
        return geometry.encode()

    before = make_pdf(tmp_path / "old-drawn.pdf", drawn(80, 64))
    after = make_pdf(tmp_path / "new-drawn.pdf", drawn(92 if extend else 80, 64 if extend else 65))
    options = ComparisonOptions(exclude=set(), experimental_dimensions=True)
    page, = compare_pdfs(before, after, options).pages
    change, = page.changes
    assert change.category == ("geometry_changed" if extend else "properties_changed")
    assert page.after_elements[change.after_id].properties["measurements"] == ()
    assert change.after_region_wkt
    page, = compare_pdfs(before, after, ComparisonOptions(experimental_dimensions=True)).pages
    assert not page.changes


def _clipped_curve_plan(path, rise, *, branch=False, opening=False):
    commands = [".4 w"]
    for left in (30, 50):
        clip = f"q {left} 20 4 48 re W n"
        for y in (22, 34, 46, 58):
            if opening and y == 46:
                continue
            points = [(left + x, y + rise * offset)
                      for x, offset in ((0, 0), (.7, .45), (1.5, .75), (2.5, .75), (3.3, .45), (4, 0))]
            for i, ((x, ya), (u, yb)) in enumerate(zip(points, points[1:])):
                stroke = f"{x} {ya} m {u} {yb} l S"
                commands.append(stroke if i == 2 else f"{clip} {stroke} Q")
            if branch and left == 30 and y == 34:
                x, ya = points[2]
                commands.append(f"{clip} {x} {ya} m {x + .4} {ya + .2} l S Q")
    commands.append(".65 w 20 35 m 65 35 l S")
    return make_pdf(path, " ".join(commands).encode())


@pytest.mark.parametrize("exclude", [frozenset(), frozenset({"hatch"})])
def test_clipped_curve_hatches_compare_two_faces_and_keep_crossing(tmp_path, exclude):
    before = _clipped_curve_plan(tmp_path / "before.pdf", 1)
    after = _clipped_curve_plan(tmp_path / "after.pdf", 2)
    dest = tmp_path / "out.pdf"
    report = export_pdf_result(before, after, dest, ComparisonOptions(exclude=exclude),
                               collect_comparisons=True)
    page, = report.page_comparisons
    lines = [element for element in page.after_elements if element.kind == "line"]
    assert len(lines) == 1
    assert lines[0].bounds_mm[0] == pytest.approx(20 * 25.4 / 72)
    hatches = [element for element in page.after_elements if element.kind == "hatch"]
    assert [len(item.object_paths) for item in hatches] == ([] if exclude else [20, 20])
    assert report.marked_changes == (0 if exclude else 2)


@pytest.mark.parametrize(("branch", "opening", "count"), [(True, False, 1), (False, True, 0)])
def test_clipped_curve_candidates_stay_separate_at_branches_and_openings(tmp_path, branch, opening, count):
    source = _clipped_curve_plan(tmp_path / "input.pdf", 1, branch=branch, opening=opening)
    page, = analyze_pdf(source).pages
    items, _ = normalize_page(page, frozenset({"line", "hatch"}), .1, compare_clipped_hatches=True)
    assert sum(item.kind == "hatch" for item in items) == count
    assert any(item.kind == "line" and len(item.object_paths) == 1 for item in items)


@pytest.mark.parametrize("turned", [False, True])
@pytest.mark.parametrize(("rise", "extension"), [(0, 0), (1, 0), (2, 0), (0, 8), (2, 8)])
def test_mixed_hatch_encoding_compares_visible_stroke_shape(tmp_path, turned, rise, extension):
    def make(name, native, height, length=48):
        segments = [(0, 0), (4, 0)] if not height else [
            (0, 0), (.7, .45 * height), (1.5, .75 * height),
            (2.5, .75 * height), (3.3, .45 * height), (4, 0),
        ]

        def world(x, y):
            return (90 - y, 25 + x) if turned else (39 + x, 20 + y)

        def strokes(points):
            return " ".join(f"{x} {y} m {u} {v} l S" for (x, y), (u, v) in zip(points, points[1:]))

        def pattern(pdf, page):
            cell = pdf.make_stream((".4 w " + strokes([(x, y + 2) for x, y in segments])).encode())
            cell.Type = pikepdf.Name.Pattern
            cell.PatternType = cell.PaintType = cell.TilingType = 1
            cell.BBox = pikepdf.Array([0, 0, 4, 8])
            cell.XStep, cell.YStep = 4, 8
            cell.Matrix = pikepdf.Array([0, 1, -1, 0, 90, 25] if turned else [1, 0, 0, 1, 39, 20])
            cell.Resources = pikepdf.Dictionary()
            page.Resources.Pattern = pikepdf.Dictionary(P=cell)

        frame = f"{90 - length} 25 {length} 4 re" if turned else f"39 20 4 {length} re"
        if native:
            ink = f"/Pattern cs /P scn {frame} f"
        else:
            ink = f".4 w q {frame} W n " + " ".join(
                strokes([world(x, y + station) for x, y in segments]) for station in range(2, length, 8)
            ) + " Q"
        return make_pdf(tmp_path / name, ink.encode(), book=pattern if native else None)

    before, after = make("native.pdf", True, min(rise, 1)), make("segments.pdf", False, rise, 48 + extension)
    options = ComparisonOptions(exclude=frozenset())
    out = tmp_path / "marked.pdf"
    report = export_pdf_result(before, after, out, options, collect_comparisons=True)
    change, = report.page_comparisons[0].changes
    assert change.category == ("geometry_changed" if extension else
                               "properties_changed" if rise == 2 else "unchanged")
    assert report.marked_changes == int(rise == 2 or extension != 0)
    if extension:
        from shapely import from_wkt

        assert change.before_region_wkt == ""
        assert bool(change.changed_properties) == (rise == 2)
        expected = 4 * (48 + extension if rise == 2 else extension) * (25.4 / 72) ** 2
        assert from_wkt(change.after_region_wkt).area == pytest.approx(expected)


@pytest.mark.parametrize("exclude", [frozenset(), frozenset({"dimension"})])
def test_shared_dimension_and_wall_paint_keeps_wall_change_only(tmp_path, exclude):
    def drawing(name, y, wall_end):
        ink = [f".35 w 20 {y} m 110 {y} l", f"20 33 m 20 {wall_end} l"]
        for x in (20, 60, 110):
            ink.extend((f"{x} {y-10} m {x} {y+4} l", f"{x-2} {y-2} m {x+2} {y+2} l"))
        ink.append(f"S BT /F1 8 Tf 32 {y+2} Td (2,40) Tj ET BT /F1 8 Tf 77 {y+2} Td (3,00) Tj ET")
        return make_pdf(tmp_path / name, " ".join(ink).encode())

    before = drawing("before.pdf", 60, 92)
    after = drawing("after.pdf", 71, 112)
    options = ComparisonOptions(exclude=exclude, experimental_dimensions=True)
    dest = tmp_path / "marked.pdf"
    report = export_pdf_result(before, after, dest, options, collect_comparisons=True)
    page, = report.page_comparisons
    change, = (c for c in page.changes if c.category != "unchanged")
    assert change.category == "geometry_changed"
    assert page.before_elements[change.before_id].object_paths == ((0,),)
    assert page.after_elements[change.after_id].kind == "line"
    assert not change.before_sections_mm
    assert change.after_sections_mm[0][0][1] == pytest.approx(92 * 25.4 / 72)
    image = render(dest, scale=12)
    assert neighborhood(image, 20, 104, RED, scale=12)
    assert not neighborhood(image, 20, 67, RED, scale=12)
    assert not neighborhood(image, 20, 67, GOLD, scale=12)


@pytest.mark.parametrize("fill", [True, False])
def test_experimental_comparison_marks_only_gap_between_collinear_wall_pieces(tmp_path, fill):
    fragments = make_pdf(tmp_path / "fragments.pdf", b".7 w 30 80 m 70 80 l S 80 80 m 110 80 l S")
    continuous = make_pdf(tmp_path / "continuous.pdf",
                          b".7 w 30 80 m 110 80 l S .15 w 81 82 m 109 82 l S")
    before, after = (fragments, continuous) if fill else (continuous, fragments)
    result = tmp_path / "out.pdf"
    report = export_pdf_result(before, after, result, ComparisonOptions(experimental_dimensions=True),
                               collect_comparisons=True)
    change, = (c for c in report.page_comparisons[0].changes if c.category == "geometry_changed")
    assert change.after_sections_mm == () if not fill else change.before_sections_mm == ()
    sections = change.after_sections_mm if fill else change.before_sections_mm
    assert len(sections) == 1
    assert sorted(x for x, _ in sections[0]) == pytest.approx((70 * 25.4 / 72, 80 * 25.4 / 72))
    image = render(result, scale=12)
    assert neighborhood(image, 75, 80, RED if fill else GOLD, scale=12)
    for x in (45, 98):
        assert neighborhood(image, x, 80, (0, 0, 0), scale=12, width=1)
        assert not neighborhood(image, x, 80, RED, scale=12, width=1)
        assert not neighborhood(image, x, 80, GOLD, scale=12, width=1)


@pytest.mark.parametrize("mode", ["original", "black", "gray", "grayscale"])
def test_white_borders_under_both_change_layers(tmp_path, mode):
    from plancheck.pdf_layers import read_layers, write_layer_preview

    background = b"0.1 0.2 0.3 rg 5 5 190 150 re f 1 w "
    before = make_pdf(tmp_path / "before.pdf", background + b"70 10 m 70 145 l S")
    after = make_pdf(tmp_path / "after.pdf", background + (
        b"10 75 m 180 75 l S 110 20 m 110 135 l S 180 75 m 180 140 l S"
    ))
    dest = tmp_path / "result.pdf"
    export_pdf_result(before, after, dest, options=PdfExportOptions(plan_mode=mode))
    scale = 10

    def pixel(image, x, y):
        return image.getpixel((round(x * scale), image.height - 1 - round(y * scale)))

    image = render(dest, scale)
    base = pixel(image, 30, 30)
    assert base != WHITE
    assert pixel(image, 30, 75.7) == WHITE
    assert pixel(image, 70.7, 30) == WHITE
    assert pixel(image, 30, 76.3) == pixel(image, 71.3, 30) == base
    assert pixel(image, 70, 30) == GOLD
    assert pixel(image, 30, 75) == RED
    # Neither a crossing nor an L joint may lose colour to a later white pass.
    assert pixel(image, 70, 75.7) == GOLD
    assert pixel(image, 110, 75.7) == pixel(image, 110.7, 75) == RED
    assert pixel(image, 179.3, 75) == pixel(image, 180, 75.7) == RED
    with pikepdf.open(dest) as pdf:
        layers = {layer.name: layer.key for layer in read_layers(pdf)}
    for name, point in [("- | Entfallen", (70.7, 30)), ("+ | Hinzugekommen", (30, 75.7))]:
        filtered = tmp_path / "filtered.pdf"
        write_layer_preview(dest, filtered, {layers[name]: False})
        assert pixel(render(filtered, scale), *point) == base


@pytest.mark.parametrize("mode", ["original", "black", "gray", "grayscale"])
@pytest.mark.parametrize("width", [0, 0.15, 2.5])
def test_export_preserves_original_vector_widths(tmp_path, mode, width):
    old = make_pdf(tmp_path / "old.pdf", f"{width} w 10 30 m 180 30 l S".encode())
    new = make_pdf(tmp_path / "new.pdf", f"{width} w 10 110 m 60 150 100 150 180 110 c S".encode())
    output = tmp_path / "result.pdf"
    export_pdf_result(old, new, output, options=PdfExportOptions(plan_mode=mode))
    with pikepdf.open(output) as pdf:
        overlay, = pdf.pages[0].Resources.XObject.values()
        widths = [float(op.operands[0]) for op in pikepdf.parse_content_stream(overlay)
                  if str(op.operator) == "w"]
    mm = width * 25.4 / 72
    assert widths == pytest.approx([mm + .36, mm + .36, mm, mm])
