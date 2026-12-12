import json
import subprocess
import sys
from dataclasses import replace

import pikepdf
import pytest
import pypdfium2

from plancheck import ComparisonOptions, analyze_pdf, compare_documents, compare_pdfs


def _pdf(path, content, *, size=(500, 400), box=None, rotate=0, unit=1, image=None):
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=size)
        page.obj.Rotate = rotate
        page.obj.UserUnit = unit
        if box:
            page.obj.CropBox = pikepdf.Array(box)
        if image is not None:
            stream = pdf.make_stream(bytes(image))
            stream.Type = pikepdf.Name.XObject
            stream.Subtype = pikepdf.Name.Image
            stream.Width = stream.Height = 1
            stream.BitsPerComponent = 8
            stream.ColorSpace = pikepdf.Name.DeviceRGB
            page.Resources = pikepdf.Dictionary(XObject=pikepdf.Dictionary(Im=stream))
        page.Contents = pdf.make_stream(content)
        pdf.save(path)
    return path


def test_all_definite_change_categories(tmp_path):
    before = _pdf(tmp_path / "before.pdf", b"""
        10 20 m 30 20 l S  10 60 m 32 60 l S  10 100 m 34 100 l S
        10 140 m 36 140 l S  10 180 m 38 180 l S
    """)
    after = _pdf(tmp_path / "after.pdf", b"""
        30 20 m 10 20 l S  13 64 m 35 64 l S  10 100 m 37 100 l S
        q 1 0 0 RG 2 w [3 2] 1 d 10 140 m 36 140 l S Q
        10 220 m 40 220 l S
    """)
    page, = compare_pdfs(before, after, ComparisonOptions(max_move_mm=4)).pages
    categories = {item.category: item for item in page.changes}
    assert len(categories) == len(page.changes) == 6
    assert categories.keys() == {
        "unchanged", "moved", "geometry_changed", "properties_changed", "removed", "added",
    }
    assert categories["moved"].displacement_mm == pytest.approx((3 * 25.4 / 72, 4 * 25.4 / 72))
    assert categories["moved"].geometric_heuristic
    assert categories["geometry_changed"].geometric_heuristic
    assert categories["properties_changed"].changed_properties == (
        "dash_array_mm", "dash_phase_mm", "line_type", "pattern_mm", "stroke_width_mm",
    )


def test_equivalent_pdf_reordered_segmented_and_with_form_rotation(tmp_path):
    before = _pdf(tmp_path / "before.pdf", b"""
        2 w 20 30 m 80 30 l S  20 60 m 80 60 l S
        20 100 m 40 130 60 130 80 100 c S
    """, size=(400, 300))
    after = tmp_path / "after.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(200, 250))
        page.obj.CropBox = pikepdf.Array([10, 20, 160, 220])
        page.obj.Rotate = 90
        page.obj.UserUnit = 2
        form = pdf.make_stream(b"""
            2 w 80 60 m 20 60 l S
            50 30 m 20 30 l S  50 30 m 80 30 l S
            80 100 m 70 115 60 122.5 50 122.5 c
            40 122.5 30 115 20 100 c S
        """)
        form.Type = pikepdf.Name.XObject
        form.Subtype = pikepdf.Name.Form
        form.BBox = pikepdf.Array([0, 0, 400, 300])
        form.Resources = pikepdf.Dictionary()
        page.Resources = pikepdf.Dictionary(XObject=pikepdf.Dictionary(Fm=form))
        page.Contents = pdf.make_stream(b"q 0 .5 -.5 0 160 20 cm /Fm Do Q")
        pdf.save(after)
    page, = compare_pdfs(before, after).pages
    assert len(page.changes) == 3
    assert {change.category for change in page.changes} == {"unchanged"}
    assert any(len(element.object_paths) == 2 for element in page.after_elements)


@pytest.mark.parametrize("reverse", [False, True])
def test_ambiguous_moves_are_unassigned(tmp_path, reverse):
    single = _pdf(tmp_path / "single.pdf", b"100 100 m 120 100 l S")
    pair = _pdf(tmp_path / "pair.pdf", b"100 94 m 120 94 l S 100 106 m 120 106 l S")
    before, after = (pair, single) if reverse else (single, pair)
    page, = compare_pdfs(before, after).pages
    assert len(page.changes) == (2 if reverse else 1)
    for change in page.changes:
        assert change.category == "uncertain"
        assert change.reason == "ambiguous_moved"
        assert change.after_id is None
        assert len(change.candidate_after_ids) == (1 if reverse else 2)


def test_move_prefers_precise_shape_over_approximate_candidate(tmp_path):
    before = _pdf(tmp_path / "before.pdf", b"100 100 m 120 100 l S")
    after = _pdf(tmp_path / "after.pdf", b"100 106 m 120 106 l S 100 94 m 122 94 l S")
    page, = compare_pdfs(before, after).pages
    moved, = [change for change in page.changes if change.category == "moved"]
    assert moved.displacement_mm == pytest.approx((0, 6 * 25.4 / 72))
    assert {change.category for change in page.changes} == {"moved", "added"}


def test_connected_triangle_resolves_ambiguous_edge_move(tmp_path):
    before = _pdf(tmp_path / "before.pdf", b"100 100 m 114 100 l 107 93 l h S")
    after = _pdf(tmp_path / "after.pdf",
                 b"117 100 m 131 100 l 124 93 l h S 81 95 m 88 88 l S")
    page, = compare_pdfs(before, after).pages
    moved = [change for change in page.changes if change.category == "moved"]
    assert len(moved) == 3
    assert all(change.displacement_mm == pytest.approx((17 * 25.4 / 72, 0)) for change in moved)
    assert [change.category for change in page.changes if change not in moved] == ["added"]


def test_complete_contour_resolves_when_no_edge_is_unique(tmp_path):
    before = _pdf(tmp_path / "before.pdf", b"100 100 m 114 100 l 107 93 l h S")
    after = _pdf(tmp_path / "after.pdf", b"""
        117 100 m 131 100 l 124 93 l h S
        85 110 m 99 110 l S 90 88 m 97 81 l S 102 114 m 109 121 l S
    """)
    page, = compare_pdfs(before, after).pages
    moves = [change for change in page.changes if change.category == "moved"]
    assert len(moves) == 3
    assert all(change.displacement_mm == pytest.approx((17 * 25.4 / 72, 0)) for change in moves)
    assert sum(change.category == "added" for change in page.changes) == 3


@pytest.mark.parametrize(("offset", "category"), [(0, "unchanged"), (5, "moved")])
def test_layer_transfer_of_one_line_segment(tmp_path, offset, category):
    def create(filename, content):
        path = tmp_path / filename
        with pikepdf.Pdf.new() as pdf:
            page = pdf.add_blank_page()
            layers = pikepdf.Dictionary({f"/{key}": pdf.make_indirect(pikepdf.Dictionary(
                Type=pikepdf.Name.OCG, Name=pikepdf.String(name),
            )) for key, name in (("W", "Wände"), ("S", "Stützen"))})
            pdf.Root.OCProperties = pikepdf.Dictionary(OCGs=pikepdf.Array(list(layers.values())),
                                                       D=pikepdf.Dictionary())
            page.Resources.Properties = layers
            page.Contents = pdf.make_stream(content.encode())
            pdf.save(path)
        return path

    old = create("old.pdf", "/OC /S BDC 10 50 m 80 50 l S EMC")
    y = 50 + offset
    new = create("new.pdf", f"/OC /S BDC 10 {y} m 40 {y} l S EMC /OC /W BDC 40 {y} m 80 {y} l S EMC")
    page, = compare_pdfs(old, new).pages
    change, = page.changes
    assert change.category == category


def test_move_prefers_mutual_same_layer_match(tmp_path):
    def create(name, content):
        path = tmp_path / name
        with pikepdf.Pdf.new() as pdf:
            page = pdf.add_blank_page()
            layers = [
                pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.OCG, Name=pikepdf.String(label)))
                for label in ("Walls", "Fixtures")
            ]
            pdf.Root.OCProperties = pikepdf.Dictionary(OCGs=pikepdf.Array(layers), D=pikepdf.Dictionary())
            page.Resources = pikepdf.Dictionary(Properties=pikepdf.Dictionary(W=layers[0], F=layers[1]))
            page.Contents = pdf.make_stream(content)
            pdf.save(path)
        return path

    before = create("before.pdf", b"/OC /W BDC 100 100 m 120 100 l S EMC")
    after = create("after.pdf", b"""
        /OC /F BDC 100 94 m 120 94 l S EMC
        /OC /W BDC 100 106 m 120 106 l S EMC
    """)
    page, = compare_pdfs(before, after).pages
    moved, = [c for c in page.changes if c.category == "moved"]
    assert moved.displacement_mm == pytest.approx((0, 6 * 25.4 / 72))
    assert [c.category for c in page.changes if c != moved] == ["added"]


def _segmented_axis(tmp_path, name, *, phase=0, y=60, trim=140, split=False, reverse=False,
                    dots=False, break_axis=False, short_length=.2):
    pieces = []
    for index in range(10):
        base = 20 + 12 * index + phase
        spans = [(base, base + .2), (base + 6, base + 6.2)] if dots else [
            (base, base + 5), (base + 8, base + 8 + short_length),
        ]
        for left, right in spans:
            if left >= trim or (break_axis and 56 <= left < 104):
                continue
            if split and right - left > 1:
                pieces.append((left, (left + right) / 2))
                left = (left + right) / 2
            pieces.append((left, right))
    if reverse:
        pieces = [(b, a) for a, b in reversed(pieces)]
    content = ".4 w\n" + "".join(f"{a} {y} m {b} {y} l S\n" for a, b in pieces)
    return _pdf(tmp_path / name, content.encode())


@pytest.mark.parametrize(("variant", "category"), [
    ({"split": True}, "unchanged"),
    ({"reverse": True}, "unchanged"),
    ({"phase": 3.2}, "unchanged"),
    ({"y": 72}, "moved"),
    ({"trim": 128}, "geometry_changed"),
    ({"dots": True}, "properties_changed"),
])
def test_straight_pattern_is_compared_as_one_line(tmp_path, variant, category):
    before = _segmented_axis(tmp_path, "before.pdf")
    after = _segmented_axis(tmp_path, "after.pdf", **variant)
    page, = compare_pdfs(before, after).pages
    change, = page.changes
    assert change.category == category
    assert page.before_elements[0].properties["line_type"] == "dash_dot"
    if category == "moved":
        assert change.displacement_mm == pytest.approx((0, 12 * 25.4 / 72))
    if variant.get("dots"):
        assert page.after_elements[0].properties["line_type"] == "dotted"


def test_faceted_revision_cloud_is_one_curve_and_keeps_open_ends(tmp_path):
    from math import cos, pi, sin
    from plancheck.normalize import normalize_page

    points = [(20 + 20 * arc + 10 * cos(pi * (1 - step / 8)),
               60 + 10 * sin(pi * (1 - step / 8)))
              for arc in range(3) for step in range(0 if arc == 0 else 1, 9)]
    stream = "1 0 1 RG " + " ".join(
        f"{a[0]:.6f} {a[1]:.6f} m {b[0]:.6f} {b[1]:.6f} l S"
        for a, b in zip(points, points[1:])
    )
    source = _pdf(tmp_path / "cloud.pdf", stream.encode())
    page, = analyze_pdf(source).pages
    elements, _ = normalize_page(page, frozenset({"line", "curve"}), .1)
    cloud, = elements
    assert cloud.kind == "curve"
    assert cloud.properties["revision_cloud"]
    assert len(cloud.object_paths) == 24
    assert not cloud.geometry.is_closed


@pytest.mark.parametrize("regular", [True, False])
def test_three_dashes_and_two_dots_form_one_line_only_with_regular_gaps(tmp_path, regular):
    spans = [(10, 18.2), (22.45, 22.73), (26.98, 35.48),
             (39.73 if regular else 41, 40.01 if regular else 41.28), (44.26, 52.46)]
    content = " ".join(f"30 {a} m 30 {b} l S" for a, b in spans)
    source = _pdf(tmp_path / "section.pdf", content.encode())
    empty = _pdf(tmp_path / "empty.pdf", b"")
    page, = compare_pdfs(empty, source).pages
    if regular:
        line, = page.after_elements
        assert len(line.object_paths) == 5
        assert line.properties["line_type"] == "dash_dot"
        assert len(page.changes) == 1 and page.changes[0].category == "added"
    else:
        assert len(page.after_elements) == 5


def test_short_nearly_vertical_dash_runs_stay_separate(tmp_path):
    from plancheck.normalize import normalize_page

    marks = [(10, 12), (14, 20), (22, 28), (30, 34)]
    commands = []
    for shift in (0, 50):
        for a, b in marks:
            a, b = a + shift, b + shift
            commands.append(f"{40 + (a - shift) * .00009} {a} m {40 + (b - shift) * .00009} {b} l S")
    source = _pdf(tmp_path / "stairs.pdf", " ".join(commands).encode())
    page, = analyze_pdf(source).pages
    lines, _ = normalize_page(page, frozenset({"line"}), .1)
    assert len(lines) == 2
    assert all(line.properties["line_type"] == "dashed" and len(line.pattern_members) == 4 for line in lines)


def test_pattern_gap_does_not_join_disconnected_axes(tmp_path):
    before = _segmented_axis(tmp_path, "before.pdf")
    after = _segmented_axis(tmp_path, "after.pdf", break_axis=True)
    page, = compare_pdfs(before, after).pages
    assert len(page.before_elements) == 1 and len(page.after_elements) == 2
    assert all(item.properties["line_type"] == "dash_dot" for item in page.after_elements)


def test_explicit_and_segmented_axis_have_same_pattern(tmp_path):
    before = _segmented_axis(tmp_path, "before.pdf")
    after = _pdf(tmp_path / "after.pdf", b".4 w 1 J [5 3 0 4] 0 d 20 60 m 140 60 l S")
    page, = compare_pdfs(before, after).pages
    change, = page.changes
    assert change.category == "unchanged"


def test_masonry_wall_hatch_follows_corner_and_leaves_room_empty(tmp_path):
    from shapely.geometry import LineString, Point, Polygon
    from plancheck.normalize import normalize_page

    points = [(20, 20), (80, 20), (80, 30), (30, 30), (30, 80), (20, 80)]
    wall = Polygon(points)
    outline = " ".join(f"{x} {y} {'m' if i == 0 else 'l'}" for i, (x, y) in enumerate(points))
    ink = []
    for offset in range(-56, 57, 8):
        visible = wall.intersection(LineString([(0, offset), (100, 100 + offset)]))
        parts = visible.geoms if visible.geom_type == "MultiLineString" else [visible]
        for part in parts:
            if part.geom_type == "LineString" and not part.is_empty:
                a, b = part.coords
                ink.append(f"{a[0]} {a[1]} m {b[0]} {b[1]} l")
    source = tmp_path / "masonry-corner.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        layer = pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.OCG, Name=pikepdf.String("Mauerwerk")))
        pdf.Root.OCProperties = pikepdf.Dictionary(OCGs=pikepdf.Array([layer]), D=pikepdf.Dictionary())
        page.Resources.Properties = pikepdf.Dictionary(W=layer)
        page.Contents = pdf.make_stream(f"/OC /W BDC {outline} h S {' '.join(ink)} S 40 40 m 60 60 l S EMC".encode())
        pdf.save(source)
    page, = analyze_pdf(source).pages
    items, _ = normalize_page(page, frozenset({"line", "hatch"}), .1)
    hatch, = [item for item in items if item.kind == "hatch"]
    assert len(hatch.vector) == 2 * len(ink)
    assert not hatch.geometry.covers(Point(50 * 25.4 / 72, 50 * 25.4 / 72))
    assert any(item.kind == "line" and item.object_paths == ((2,),) for item in items)


def test_parallel_edges_keep_their_carrier_before_matching_stroke_width(tmp_path):
    def plan(name, strokes):
        path = tmp_path / name
        with pikepdf.Pdf.new() as pdf:
            page = pdf.add_blank_page(page_size=(120, 160))
            page.Contents = pdf.make_stream(strokes)
            pdf.save(path)
        return path

    before = plan("before.pdf", b".4 w 50 20 m 50 120 l S 51 20 m 51 120 l S")
    after = plan("after.pdf", b"1.2 w 50 20 m 50 120 l S .4 w 51 21 m 51 70 l S 51 70 m 51 121 l S")
    page, = compare_pdfs(before, after).pages
    assert len(page.changes) == 2
    for change in page.changes:
        old = page.before_elements[change.before_id]
        new = page.after_elements[change.after_id]
        assert old.bounds_mm[0] == pytest.approx(new.bounds_mm[0])
        if old.bounds_mm[0] == pytest.approx(51 * 25.4 / 72):
            assert change.category == "unchanged"
        else:
            assert change.category == "properties_changed"
            assert change.changed_properties == ("stroke_width_mm",)


def test_excluding_hatch_still_reports_changed_wall_edge(tmp_path):
    from shapely.geometry import LineString, box

    def wall_plan(name, right):
        face = box(20, 20, right, 30)
        ink = []
        for offset in range(-65, 20, 3):
            part = face.intersection(LineString(((0, offset), (100, 100 + offset))))
            if part.geom_type == "LineString" and not part.is_empty:
                (x, y), (u, v) = part.coords
                ink.append(f"{x} {y} m {u} {v} l")
        source = tmp_path / name
        with pikepdf.Pdf.new() as pdf:
            page = pdf.add_blank_page(page_size=(120, 100))
            layer = pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.OCG, Name=pikepdf.String("Mauerwerk")))
            pdf.Root.OCProperties = pikepdf.Dictionary(OCGs=pikepdf.Array([layer]), D=pikepdf.Dictionary())
            page.Resources.Properties = pikepdf.Dictionary(W=layer)
            page.Contents = pdf.make_stream(
                f"/OC /W BDC .6 w 20 20 {right - 20} 10 re S .3 w {' '.join(ink)} S EMC".encode()
            )
            pdf.save(source)
        return source

    old, new = wall_plan("wall-before.pdf", 80), wall_plan("wall-after.pdf", 86)
    included, = compare_pdfs(old, new, ComparisonOptions(exclude=frozenset())).pages
    assert any(element.kind == "hatch" for element in included.before_elements)
    page, = compare_pdfs(old, new, ComparisonOptions(exclude=frozenset({"hatch"}))).pages
    changes = [change for change in page.changes if change.category != "unchanged"]
    assert changes
    for elements, field, x in ((page.before_elements, "before_id", 80), (page.after_elements, "after_id", 86)):
        edge = x * 25.4 / 72
        assert any(
            elements[ref].kind == "line"
            and abs(elements[ref].bounds_mm[0] - edge) < .01
            and abs(elements[ref].bounds_mm[2] - edge) < .01
            for change in changes if (ref := getattr(change, field)) is not None
        )


def test_small_column_hatch_detects_change_from_solid_to_alternating(tmp_path):
    outline = b"20 30 12 12 re S "
    sides = b"26 30 m 32 36 l S 20 36 m 26 42 l S "
    masonry = _pdf(tmp_path / "masonry.pdf", outline + sides + b"20 30 m 32 42 l S")
    concrete = _pdf(tmp_path / "concrete.pdf", outline + sides + b"20 30 m 24 34 l S 28 38 m 32 42 l S")
    page, = compare_pdfs(masonry, concrete, ComparisonOptions(exclude={"dimension"})).pages
    hatch, = (change for change in page.changes if change.category != "unchanged")
    assert hatch.category == "properties_changed"
    assert "hatch_pattern" in hatch.changed_properties
    assert page.after_elements[hatch.after_id].kind == "hatch"


def test_alternating_long_and_short_dashes_compare_as_one_line(tmp_path):
    before = _segmented_axis(tmp_path, "before.pdf", short_length=1)
    after = _segmented_axis(tmp_path, "after.pdf", short_length=1, reverse=True, split=True)
    page, = compare_pdfs(before, after).pages
    change, = page.changes
    assert change.category == "unchanged"
    line, = page.before_elements
    assert line.kind == "line" and line.properties["line_type"] == "dashed"
    assert len(line.properties["pattern_mm"]) == 2


def test_duplicate_geometry_at_same_position_is_unchanged(tmp_path):
    content = b"1 1 m 20 1 l S 1 1 m 20 1 l S"
    source = _pdf(tmp_path / "dup.pdf", content)
    target = _pdf(tmp_path / "dup-after.pdf", content + b"\n% anderer Export")
    page, = compare_pdfs(source, target).pages
    assert len(page.changes) == 2
    assert {change.category for change in page.changes} == {"unchanged"}
    assert {change.after_id for change in page.changes} == {0, 1}


@pytest.mark.parametrize(("shift_points", "category"), [(2.8, "unchanged"), (72 / 25.4, "unchanged"), (2.84, "moved")])
def test_one_millimeter_default(tmp_path, shift_points, category):
    before = _pdf(tmp_path / "before.pdf", b"10 10 m 70 10 l S")
    y = 10 + shift_points
    after = _pdf(tmp_path / "after.pdf", f"10 {y} m 70 {y} l S".encode())
    result = compare_pdfs(before, after)
    assert result.tolerance_mm == 1
    assert [change.category for change in result.pages[0].changes] == [category]


@pytest.mark.parametrize("excluded", ["text", "line", "curve", "area", "image"])
def test_filters_are_independent(drawing, excluded):
    result = compare_pdfs(drawing, drawing, ComparisonOptions(exclude={excluded}))
    page = result.pages[0]
    assert {item.kind for item in page.before_elements} == {
        "text", "line", "curve", "area", "image",
    } - {excluded}
    assert all(change.category == "unchanged" for change in page.changes)
    assert result.excluded_kinds == (excluded,)


def test_tolerance_and_maximum_move_are_in_sheet_mm(tmp_path):
    before = _pdf(tmp_path / "before.pdf", b"10 10 m 70 10 l S", unit=2)
    after = _pdf(tmp_path / "after.pdf", b"10 10.2 m 70 10.2 l S", unit=2)
    assert compare_pdfs(before, after, ComparisonOptions(0.15)).pages[0].changes[0].category == "unchanged"
    assert compare_pdfs(before, after, ComparisonOptions(0.1)).pages[0].changes[0].category == "moved"
    result = compare_pdfs(before, after, ComparisonOptions(0.1, 0.12))
    assert {change.category for change in result.pages[0].changes} == {"added", "removed"}


def test_area_holes_and_explicit_vs_implicit_closure(tmp_path):
    outline = b"10 10 m 70 10 l 70 70 l 10 70 l"
    hole = b"25 25 m 25 55 l 55 55 l 55 25 l"
    a = _pdf(tmp_path / "a.pdf", outline + b" h " + hole + b" h f")
    b = _pdf(tmp_path / "b.pdf", hole + b" " + outline + b" f*")
    c = _pdf(tmp_path / "c.pdf", outline + b" f")
    assert compare_pdfs(a, b).pages[0].changes[0].category == "unchanged"
    assert compare_pdfs(a, c).pages[0].changes[0].category == "geometry_changed"


def test_image_content_and_absent_fingerprints(tmp_path):
    content = b"q 20 0 0 20 40 40 cm /Im Do Q"
    before = _pdf(tmp_path / "before.pdf", content, image=(255, 0, 0))
    after = _pdf(tmp_path / "after.pdf", content, image=(0, 0, 255))
    change, = compare_pdfs(before, after).pages[0].changes
    assert change.category == "properties_changed"
    assert change.changed_properties == ("pixel_digest",)
    change, = compare_documents(analyze_pdf(before), analyze_pdf(after)).pages[0].changes
    assert change.reason == "image_content_unavailable"
    assert change.after_id is None


def test_unpaired_pages_and_analysis_warnings(drawing):
    document = analyze_pdf(drawing, max_form_depth=0)
    page = replace(document.pages[0], number=2)
    before = replace(document, pages=(document.pages[0], page))
    after = replace(document, pages=(document.pages[0],))
    result = compare_documents(before, after)
    assert result.pages[0].before_warnings
    missing = result.pages[1]
    assert (missing.before_page, missing.after_page) == (2, None)
    assert missing.changes[0].category == "removed"


def test_compare_cli_json(tmp_path):
    before = _pdf(tmp_path / "vorher.pdf", b"1 1 m 20 1 l S")
    after = _pdf(tmp_path / "nacher.pdf", b"20 1 m 1 1 l S")
    out = tmp_path / "vergleich.json"
    command = [sys.executable, "-m", "plancheck", "compare", str(before), str(after)]
    subprocess.run([*command, str(out), "--exclude", "image", "--exclude", "text"], check=True)
    result = json.loads(out.read_text(encoding="utf-8"))
    assert result["schema_version"] == 1
    assert result["excluded_kinds"] == ["dimension", "hatch", "image", "text"]
    assert result["pages"][0]["changes"][0]["category"] == "unchanged"
    original = after.read_bytes()
    result = subprocess.run([*command, str(after)], check=False, capture_output=True)
    assert result.returncode == 1
    assert after.read_bytes() == original


def test_segmented_drawings_render_identically(tmp_path):
    continuous = _pdf(
        tmp_path / "continuous.pdf", b"4 w 20 20 m 120 20 l S  20 80 m 120 80 l S",
    )
    segmented = _pdf(
        tmp_path / "segmented.pdf",
        b"4 w 120 80 m 20 80 l S  120 20 m 70 20 l S  20 20 m 70 20 l S",
    )

    def render(path):
        with pypdfium2.PdfDocument(path) as pdf:
            page = pdf[0]
            try:
                bitmap = page.render()
                try:
                    return bitmap.to_pil().tobytes()
                finally:
                    bitmap.close()
            finally:
                page.close()

    assert render(continuous) == render(segmented)
    page, = compare_pdfs(continuous, segmented).pages
    assert [item.category for item in page.changes] == ["unchanged", "unchanged"]


def test_moved_line_can_also_have_changed_properties(tmp_path):
    before = _pdf(tmp_path / "before.pdf", b"10 20 m 30 20 l S")
    after = _pdf(tmp_path / "after.pdf", b"1 0 0 RG 2 w 10 25 m 30 25 l S")
    change, = compare_pdfs(before, after).pages[0].changes
    assert change.category == "moved"
    assert change.changed_properties == ("stroke_width_mm",)


def test_reversed_dash_phase_accounts_for_direction(tmp_path):
    before = _pdf(tmp_path / "before.pdf", b"[3 2] 0 d 10 20 m 26 20 l S")
    equivalent = _pdf(tmp_path / "equivalent.pdf", b"[3 2] 2 d 26 20 m 10 20 l S")
    unequal = _pdf(tmp_path / "unequal.pdf", b"[3 2] 0 d 26 20 m 10 20 l S")
    assert compare_pdfs(before, equivalent).pages[0].changes[0].category == "unchanged"
    change, = compare_pdfs(before, unequal).pages[0].changes
    assert change.category == "properties_changed"
    assert change.changed_properties == ("dash_phase_mm",)


def test_identical_pdf_and_renamed_copy_have_zero_discrepancies(tmp_path):
    from plancheck import export_pdf_result

    original = _pdf(tmp_path / "original.pdf", b"1 1 m 20 1 l S 1 1 m 20 1 l S")
    renamed = tmp_path / "renamed.pdf"
    renamed.write_bytes(original.read_bytes())

    for target in (original, renamed):
        page, = compare_pdfs(original, target).pages
        assert [change.category for change in page.changes] == ["unchanged", "unchanged"]

    output = tmp_path / "result.pdf"
    report = export_pdf_result(original, renamed, output, collect_comparisons=True)
    assert output.is_file()
    assert report.marked_changes == report.uncertain_changes == 0
    assert len(report.page_comparisons[0].changes) == 2


def test_contiguous_line_does_not_split_on_recoloring(tmp_path):
    before = _pdf(tmp_path / "before.pdf", b"1 w 10 40 m 80 40 l S")
    after = _pdf(tmp_path / "after.pdf", b"1 w 10 40 m 40 40 l S 1 0 0 RG 40 40 m 80 40 l S")
    page, = compare_pdfs(before, after).pages
    change, = page.changes
    assert change.category == "unchanged" and not change.changed_properties


def test_contiguous_stroke_width_changes_remain_one_line(tmp_path):
    before = _pdf(tmp_path / "before.pdf", b"1 w 10 40 m 40 40 l S 2 w 40 40 m 80 40 l S")
    split = _pdf(tmp_path / "split.pdf", b"2 w 80 40 m 60 40 l S 60 40 m 40 40 l S 1 w 40 40 m 10 40 l S")
    modified = _pdf(tmp_path / "modified.pdf", b"1 w 10 40 m 40 40 l S 3 w 40 40 m 80 40 l S")
    page, = compare_pdfs(before, split).pages
    same, = page.changes
    assert same.category == "unchanged"
    assert len(page.after_elements[0].object_paths) == 3
    assert len(page.before_elements[0].properties["stroke_spans_mm"]) == 2
    page, = compare_pdfs(before, modified).pages
    change, = page.changes
    assert change.category == "properties_changed"
    assert "stroke_spans_mm" in change.changed_properties


def test_continuous_stroke_join_does_not_fill_a_gap(tmp_path):
    source = _pdf(tmp_path / "input.pdf", b"1 w 10 40 m 40 40 l S 41 40 m 80 40 l S")
    page, = compare_pdfs(source, source).pages
    assert len(page.before_elements) == 2


def test_connected_strokes_with_a_small_angle_stay_separate(tmp_path):
    source = _pdf(tmp_path / "bend.pdf", b"10 40 m 40 40 l S 40 40 m 80 40.05 l S")
    page, = compare_pdfs(source, source).pages
    assert len(page.before_elements) == 2


def _regular_dashes(count, *, start=20):
    return "".join(f"{x} 60 m {x + 4} 60 l S\n" for x in range(start, start + count * 6, 6))


def test_periodic_run_does_not_include_an_unrelated_long_end_stroke(tmp_path):
    source = _pdf(tmp_path / "dashed.pdf", (_regular_dashes(12) + "92 60 m 97 60 l S").encode())
    page, = compare_pdfs(source, source).pages
    assert sorted(len(item.object_paths) for item in page.before_elements) == [1, 12]


@pytest.mark.parametrize("reverse", [False, True])
def test_isolated_periodic_run_is_one_change(tmp_path, reverse):
    dashed = _pdf(tmp_path / "dashed.pdf", _regular_dashes(12).encode())
    empty = _pdf(tmp_path / "empty.pdf", b"")
    page, = compare_pdfs(*(empty, dashed) if reverse else (dashed, empty)).pages
    change, = page.changes
    assert change.category == ("added" if reverse else "removed")
    element, = page.after_elements if reverse else page.before_elements
    assert element.properties["line_type"] == "dashed"
    assert len(element.object_paths) == 12


def test_partial_ink_on_same_carrier_preserves_matching_fragments(tmp_path):
    before = _pdf(tmp_path / "before.pdf", _regular_dashes(12).encode())
    after = _pdf(tmp_path / "after.pdf", _regular_dashes(3).encode())
    page, = compare_pdfs(before, after).pages
    assert sum(change.category == "unchanged" for change in page.changes) == 3


def test_periodic_run_with_adjacent_unrelated_strokes(tmp_path):
    content = _regular_dashes(12) + "92 60 m 108 60 l S\n110 60 m 126 60 l S\n"
    before = _pdf(tmp_path / "before.pdf", content.encode())
    after = _pdf(tmp_path / "after.pdf", _regular_dashes(12).encode())
    page, = compare_pdfs(before, after).pages
    dashed, = [item for item in page.before_elements if item.properties.get("line_type") == "dashed"]
    assert len(dashed.object_paths) == 12
    assert any(change.category == "unchanged" and change.before_id == dashed.id for change in page.changes)


def _exterior_wall_pdf(path, content):
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page()
        layer = pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.OCG, Name=pikepdf.String("11 Wand außen.kklf")))
        pdf.Root.OCProperties = pikepdf.Dictionary(OCGs=pikepdf.Array([layer]), D=pikepdf.Dictionary())
        page.Resources = pikepdf.Dictionary(Properties=pikepdf.Dictionary(W=layer))
        page.Contents = pdf.make_stream(b"/OC /W BDC .4 w 0 G\n" + content + b"\nEMC")
        pdf.save(path)
    return path


def test_exterior_wall_unions_opaque_overlaps_and_duplicates(tmp_path):
    before = _exterior_wall_pdf(tmp_path / "before.pdf", b"20 40 m 100 40 l S")
    after = _exterior_wall_pdf(tmp_path / "after.pdf", b"""
        70 40 m 20 40 l S   100 40 m 55 40 l S
        28 40 m 46 40 l S   28 40 m 46 40 l S
    """)
    page, = compare_pdfs(before, after).pages
    change, = page.changes
    assert change.category == "unchanged"
    edge, = page.after_elements
    assert edge.kind == "line" and len(edge.object_paths) == 4


def test_wall_opening_keeps_parallel_faces_and_marks_only_changed_ends(tmp_path):
    def wall(path, edge):
        return _exterior_wall_pdf(path, f"""
            20 40 m {edge} 40 l S    100 40 m 160 40 l S
            20 42 m {edge} 42 l S    100 42 m 160 42 l S
            {edge} 40 m {edge} 42 l S    100 40 m 100 42 l S
        """.encode())

    before, after = wall(tmp_path / "before.pdf", 80), wall(tmp_path / "after.pdf", 88)
    page, = compare_pdfs(before, after).pages
    assert len(page.before_elements) == len(page.after_elements) == 6
    extensions = [change for change in page.changes if change.after_sections_mm]
    assert len(extensions) == 2 and all(change.before_sections_mm == () for change in extensions)
    for extension in extensions:
        (start, stop), = extension.after_sections_mm
        assert (start[0], stop[0]) == pytest.approx((80 * 25.4 / 72, 88 * 25.4 / 72))
    assert any(change.category == "moved" for change in page.changes)
    assert sum(change.category == "unchanged" for change in page.changes) == 3


def test_exterior_wall_transverse_move_stays_a_real_change(tmp_path):
    before = _exterior_wall_pdf(tmp_path / "before.pdf", b"20 40 m 120 40 l S")
    after = _exterior_wall_pdf(tmp_path / "after.pdf", b"120 46 m 72 46 l S 76 46 m 20 46 l S")
    page, = compare_pdfs(before, after).pages
    change, = page.changes
    assert change.category == "moved"
    assert change.displacement_mm == pytest.approx((0, 6 * 25.4 / 72))


def test_shared_corner_disambiguates_changed_wall_end(tmp_path):
    before = _exterior_wall_pdf(tmp_path / "before.pdf", b"20 40 m 100 40 l S 20 40 m 20 52 l S")
    after = _exterior_wall_pdf(tmp_path / "after.pdf", b"""
        20 40 m 115 40 l S   20 40 m 20 52 l S
        2 w 30 40 m 130 40 l S
    """)
    page, = compare_pdfs(before, after).pages
    extension, = [change for change in page.changes if change.after_sections_mm]
    assert extension.category == "geometry_changed"
    assert extension.before_sections_mm == ()
    (start, end), = extension.after_sections_mm
    assert (start[0], end[0]) == pytest.approx((100 * 25.4 / 72, 115 * 25.4 / 72))
    assert sorted(change.category for change in page.changes) == ["added", "geometry_changed", "unchanged"]
