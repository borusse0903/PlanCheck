"""PySide6-Smoke- und Integrationstests ohne Bildschirmserver."""

import os
from pathlib import Path
from time import monotonic

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QPoint, QPointF, QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QToolButton

from plancheck import analyze_pdf
from plancheck.gui.app import Window
from plancheck.gui.backend import PREVIEW_PIXEL_BUDGET, PageSize, Preferences, render_region
from plancheck.gui.settings import SettingsDialog, load_preferences, store_preferences

ROOT = Path(__file__).resolve().parents[1]
PAIR = ROOT / "examples" / "pdf-export"


def wait(app, predicate, timeout=8):
    end = monotonic() + timeout
    while not predicate():
        app.processEvents()
        if monotonic() >= end:
            pytest.fail("Qt-Hintergrundauftrag wurde nicht abgeschlossen")
        QTest.qWait(12)


@pytest.fixture(scope="module")
def app():
    application = QApplication.instance() or QApplication([])
    application.setQuitOnLastWindowClosed(False)
    application.setStyle("Fusion")
    return application


@pytest.fixture
def window(app, tmp_path):
    settings = QSettings(str(tmp_path / "gui.ini"), QSettings.Format.IniFormat)
    window = Window(settings)
    window.resize(1440, 810)
    window.show()
    yield window
    for dialog in list(window.dialogs):
        dialog.close()
    window.close()
    wait(app, lambda: not window.isVisible())


def click(widget):
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton)


@pytest.mark.parametrize("width", [1000, 1440])
def test_single_plan_fills_preview_area_without_widening_layers(app, window, width):
    window.resize(width, window.height())
    app.processEvents()
    first, second = window.previews
    left = first.geometry().left()
    right = second.geometry().right()
    layers = window.layers.geometry()

    for mode, visible in enumerate((first, second), start=1):
        window.display.setCurrentIndex(mode)
        app.processEvents()
        assert visible.isVisible()
        assert window.layers.geometry() == layers
        assert visible.geometry().left() == left
        assert visible.geometry().right() == right


@pytest.mark.parametrize("warnings", [(), ("Testhinweis",)])
def test_uncertain_changes_stay_internal(app, window, monkeypatch, tmp_path, warnings):
    from dataclasses import replace

    import pikepdf
    from plancheck.gui.backend import build_result

    def build_with_warnings(*args, **kwargs):
        report, sizes = build_result(*args, **kwargs)
        assert report.uncertain_changes == 1
        return replace(report, warnings=warnings), sizes

    monkeypatch.setattr("plancheck.gui.app.build_result", build_with_warnings)
    for index, content in enumerate((
        b"100 100 m 120 100 l S",
        b"100 94 m 120 94 l S 100 106 m 120 106 l S",
    )):
        path = tmp_path / f"plan-{index}.pdf"
        with pikepdf.Pdf.new() as pdf:
            page = pdf.add_blank_page()
            page.Contents = pdf.make_stream(content)
            pdf.save(path)
        window.set_file(index, path)

    wait(app, lambda: all(window.plans))
    window.start_comparison()
    wait(app, lambda: window.stack.currentIndex() == 1)
    assert window.report.uncertain_changes == 1
    assert window.mark_items == []
    assert window.changes.title.text() == "Abweichungen (0)"
    assert window.new_count.text() == "Hinzugekommen (0)"
    assert window.old_count.text() == "Entfallen (0)"
    assert window.status.text() == ("1 Hinweise zur Auswertung" if warnings else "")
    assert window.status.toolTip() == "\n".join(warnings)


def test_picking_fragmented_text_keeps_adjacent_columns_separate(app, tmp_path):
    import pikepdf
    from plancheck.gui.picking import ObjectGroupSelection, pick_element
    from plancheck.normalize import normalize_page

    path = tmp_path / "text-columns.pdf"
    commands = []
    labels = ("OKBF", "Oberkante fertig", "UKSR", "Unterkante roh", "RA", "Rauchableitung")
    positions = []
    x = 10
    for label in labels:
        positions.append(x)
        for char in label:
            commands.append(f"BT /F 8 Tf {x} 30 Td ({char}) Tj ET")
            x += 2 if char == " " else 4.8
        x += 11
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(400, 60))
        page.Resources = pikepdf.Dictionary(Font=pikepdf.Dictionary(F=pikepdf.Dictionary(
            Type=pikepdf.Name.Font, Subtype=pikepdf.Name.Type1, BaseFont=pikepdf.Name.Courier,
        )))
        page.Contents = pdf.make_stream("\n".join(reversed(commands)).encode())
        pdf.save(path)
    model, = analyze_pdf(path).pages
    groups, _ = normalize_page(model, frozenset({"text"}), .1)
    assert tuple(group.properties["text"] for group in groups) == labels
    for x, group in zip(positions, groups):
        selection, _ = pick_element(path, 0, ((x + 2.4) / 400, 1 - 33 / 60), .2)
        assert isinstance(selection, ObjectGroupSelection)
        assert selection.object_paths == group.object_paths


def test_picking_connected_curves_includes_corner_but_stops_at_gap(app, tmp_path):
    import pikepdf
    from plancheck.gui.picking import LineSelection, pick_element

    path = tmp_path / "curve-chain.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        page.Contents = pdf.make_stream(
            b"1 w 10 20 m 20 30 30 30 40 20 c S "
            b"40 20 m 40 30 50 40 60 40 c S "
            b"60.1 40 m 65 40 75 50 80 60 c S"
        )
        pdf.save(path)
    first, _ = pick_element(path, 0, (.25, .725), .2)
    second, _ = pick_element(path, 0, (.4625, .6625), .2)
    separate, _ = pick_element(path, 0, (.700125, .5375), .2)
    assert isinstance(first, LineSelection)
    assert second == first
    assert separate == (2,)


def test_picking_one_chord_highlights_circle_without_leader(app, tmp_path):
    from math import cos, sin, tau

    import pikepdf
    from plancheck.gui.picking import LineSelection, pick_element

    points = [(50 + 20 * cos(tau * i / 16), 50 + 20 * sin(tau * i / 16)) for i in range(16)]
    strokes = "".join(f"{a} {b} m {c} {d} l S\n"
                      for (a, b), (c, d) in zip(points, points[1:] + points[:1]))
    path = tmp_path / "circle.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        page.Contents = pdf.make_stream(f".7 w\n{strokes}15 50 m 30 50 l S".encode())
        pdf.save(path)
    a, b = points[:2]
    x, y = ((a[axis] + b[axis]) / 2 for axis in (0, 1))
    selection, _ = pick_element(path, 0, (x / 100, 1 - y / 100), .3)
    assert isinstance(selection, LineSelection)
    assert len(selection.segments) == 16
    image = render_region(path, 0, PageSize(100, 100, 1), (0, 0, 100, 100), 4, selected=selection)
    assert image.pixelColor(50 * 4, 70 * 4).name() == "#e60000"
    assert image.pixelColor(20 * 4, 50 * 4).name() == "#000000"


def test_picking_compound_stroke_highlights_only_the_contiguous_straight_line(app, tmp_path):
    import pikepdf
    from plancheck.gui.picking import LineSelection, pick_element

    path = tmp_path / "compound.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        page.Contents = pdf.make_stream(b"1 w 10 40 m 25 40 l 40 40 l 40 65 l 60 40 m 80 40 l S")
        pdf.save(path)
    selection, _ = pick_element(path, 0, (.2, .6), .4)
    assert isinstance(selection, LineSelection)
    image = render_region(path, 0, PageSize(100, 100, 1), (0, 0, 100, 100), 4, selected=selection)
    assert image.pixelColor(35 * 4, 60 * 4).name() == "#e60000"
    assert image.pixelColor(40 * 4, 50 * 4).name() == "#000000"
    assert image.pixelColor(70 * 4, 60 * 4).name() == "#000000"


@pytest.mark.parametrize("with_fill", [False, True])
def test_picking_near_parallel_strokes_uses_distance_before_paint_order(app, tmp_path, with_fill):
    import pikepdf
    from plancheck.gui.picking import pick_element

    path = tmp_path / "parallel.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        fill = b".8 g 5 20 90 60 re f " if with_fill else b""
        page.Contents = pdf.make_stream(fill + b".2 w 10 40 m 90 40 l S 10 44 m 90 44 l S")
        pdf.save(path)

    assert pick_element(path, 0, (.5, .59), 6) == ((int(with_fill),), None)
    assert pick_element(path, 0, (.5, .57), 6) == ((1 + int(with_fill),), None)
    assert pick_element(path, 0, (.5, .65), 6) == ((int(with_fill),), None)
    assert pick_element(path, 0, (.5, .67), 6) == (((0,), None) if with_fill else None)


def test_concrete_hatch_selects_both_diagonal_styles_within_one_swatch(app, tmp_path):
    from math import hypot

    import pikepdf
    from shapely.geometry import LineString, box

    from plancheck.gui.picking import LineSelection, pick_element

    path = tmp_path / "concrete.pdf"
    commands = [".4 w 10 20 38 10 re 10 40 38 10 re 10 60 9 5 re S"]
    strokes, sample_points = [], []
    for y in (20, 40):
        frame = box(10, y, 48, y + 10)
        for index, x in enumerate(range(4, 48, 4)):
            line = LineString(((x, y), (x + 10, y + 10))).intersection(frame)
            if line.geom_type != "LineString":
                continue
            a, b = line.coords
            parts = [(a, b)]
            if index % 2 and hypot(b[0] - a[0], b[1] - a[1]) > 4:
                parts = [(a, line.interpolate(.4, normalized=True).coords[0]),
                         (line.interpolate(.6, normalized=True).coords[0], b)]
            strokes.extend(parts)
            if y == 20 and x in (4, 12, 16, 44):
                u, v = parts[0]
                sample_points.append(((u[0] + v[0]) / 2, (u[1] + v[1]) / 2))
    commands += [f"{a[0]} {a[1]} m {b[0]} {b[1]} l" for a, b in strokes]
    commands += ["10 62.8 m 12.8 60 l 13.3 65 m 18.3 60 l 18.8 65 m 19 64.8 l"]
    commands += ["60 60 m 70 70 l S"]
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        page.Contents = pdf.make_stream(" ".join(commands).encode())
        pdf.save(path)

    selections = [pick_element(path, 0, (x / 100, 1 - y / 100), .2)[0] for x, y in sample_points]
    selected = selections[0]
    assert isinstance(selected, LineSelection)
    assert all(selection == selected for selection in selections)
    assert len(selected.segments) == len(strokes) // 2
    assert all(20 - 1e-4 <= y <= 30 + 1e-4 for segment in selected.segments for _, y in segment)
    masonry = pick_element(path, 0, (.158, .375), .2)[0]
    assert isinstance(masonry, LineSelection)
    assert len(masonry.segments) == 3
    assert all(60 - 1e-4 <= y <= 65 + 1e-4 for segment in masonry.segments for _, y in segment)


def test_picking_infers_a_rotated_motif_from_a_dash_or_dot(app, tmp_path):
    from plancheck.gui.picking import PatternSelection, pick_element
    from qa.pattern_pilot import write_case

    source = tmp_path / "rotated-pattern.pdf"
    point, ink = write_case(source, [(4, 2), (0, 2.4), (1.7, 1.5)], 31, compound=True)
    dot = ink[4][0]
    from_dash, _ = pick_element(source, 0, point, .19)
    from_dot, _ = pick_element(source, 0, (dot[0] / 250, 1 - dot[1] / 250), .19)
    assert isinstance(from_dash, PatternSelection)
    assert from_dash == from_dot
    assert len(from_dash.segments) == 12
    assert len(set(from_dash.object_paths)) == 1


def test_picking_uses_longer_marks_when_short_ones_have_rounded_directions(app, tmp_path):
    from math import cos, radians, sin

    import pikepdf
    from plancheck.gui.picking import PatternSelection, pick_element

    path = tmp_path / "rounded-directions.pdf"
    angle = radians(12)
    operators = []
    centers = []
    for index in range(10):
        distance = 6 * index
        x, y = 20 + distance * cos(angle), 30 + distance * sin(angle)
        centers.append((x, y))
        length = 1.2 if index % 2 else 4.8
        direction = angle + radians(.7) if index % 2 else angle
        dx, dy = length / 2 * cos(direction), length / 2 * sin(direction)
        operators.append(f"{x-dx:.6f} {y-dy:.6f} m {x+dx:.6f} {y+dy:.6f} l S")
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(120, 100))
        page.Contents = pdf.make_stream((".25 w 1 J " + " ".join(operators)).encode())
        pdf.save(path)

    def select(index):
        x, y = centers[index]
        return pick_element(path, 0, (x / 120, 1 - y / 100), .12)[0]

    assert isinstance(select(3), PatternSelection)
    assert select(3) == select(6)
    assert len(select(3).segments) == 10


def test_picking_pattern_keeps_group_across_crossings_and_nearby_text(app, tmp_path):
    import pikepdf
    from plancheck.gui.picking import PatternSelection, pick_element

    path = tmp_path / "pattern-and-label.pdf"
    strokes = " ".join(
        f"{x} 60 m {x + length} 60 l S"
        for cycle in range(5)
        for x, length in ((12 + cycle * 9, 3), (17 + cycle * 9, 1))
    )
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        page.Resources = pikepdf.Dictionary(Font=pikepdf.Dictionary(
            F1=pikepdf.Dictionary(Type=pikepdf.Name.Font, Subtype=pikepdf.Name.Type1,
                                  BaseFont=pikepdf.Name.Helvetica)
        ))
        page.Contents = pdf.make_stream(
            f".3 w 1 J {strokes} 34 55 m 34 65 l S "
            "BT /F1 6 Tf 30 61 Td (A) Tj ET".encode()
        )
        pdf.save(path)

    long, _ = pick_element(path, 0, (.135, .4), .12)
    short, _ = pick_element(path, 0, (.445, .4), .12)
    crossing, _ = pick_element(path, 0, (.34, .44), .12)
    text, _ = pick_element(path, 0, (.32, .36), .12)
    assert isinstance(long, PatternSelection)
    assert long == short
    assert len(long.segments) == 10
    assert crossing == (10,)
    assert text == (11,)


@pytest.mark.parametrize("case", ["continuous bend", "physical joint", "phase change"])
def test_hatch_continues_across_supported_clip_seams(app, tmp_path, case):
    from plancheck.gui.picking import LineSelection, pick_element
    from qa.hatch_boundaries import fixture
    from qa.hatch_pilot import score

    path = tmp_path / "hatch-seam.pdf"
    marks = fixture(path, case)
    selected = []
    for side in marks:
        a, b = side[len(side) // 2]
        x, y = ((u + v) / 2 for u, v in zip(a, b))
        selection, _ = pick_element(path, 0, (x / 120, 1 - y / 110), .1)
        assert isinstance(selection, LineSelection)
        expected = marks[0] + marks[1] if case == "continuous bend" else side
        assert score(expected, selection.segments) == (len(expected), 0)
        selected.append(selection)
    assert (selected[0] == selected[1]) == (case == "continuous bend")


def test_picking_native_tiling_hatch_keeps_its_fill_separate(app, tmp_path):
    import pikepdf
    from plancheck.gui.picking import NativeHatchSelection, pick_element

    path = tmp_path / "tiling-hatch.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        cell = pdf.make_stream(b"0 G .5 w 0 0 m 5 5 l S")
        cell.Type = pikepdf.Name.Pattern
        cell.PatternType = cell.PaintType = cell.TilingType = 1
        cell.BBox = pikepdf.Array([0, 0, 5, 5])
        cell.XStep = cell.YStep = 5
        cell.Resources = pikepdf.Dictionary()
        page.Resources = pikepdf.Dictionary(Pattern=pikepdf.Dictionary(P=cell))
        page.Contents = pdf.make_stream(b"q /Pattern cs /P scn 10 10 30 25 re f Q 60 10 20 25 re f")
        pdf.save(path)

    first, _ = pick_element(path, 0, (.2, .8), .1)
    other, _ = pick_element(path, 0, (.3, .7), .1)
    assert first == other == NativeHatchSelection(((0,),))
    assert pick_element(path, 0, (.7, .8), .1) == ((1,), None)


def test_picking_hatch_uses_slanted_clip_and_selects_only_visible_ink(app, tmp_path):
    import pikepdf
    from plancheck.gui.picking import LineSelection, pick_element

    path = tmp_path / "slanted-clip.pdf"
    strokes = " ".join(f"5 {y} m 70 {y} l S" for y in range(24, 45, 4))
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        page.Contents = pdf.make_stream(
            f"q 20 20 m 60 32 l 56 48 l 16 36 l h W n .3 w {strokes} Q "
            ".3 w 5 64 m 70 64 l S".encode()
        )
        pdf.save(path)

    first, _ = pick_element(path, 0, (.26, .76), .1)
    last, _ = pick_element(path, 0, (.53, .56), .1)
    assert first == last
    assert isinstance(first, LineSelection)
    assert len(first.segments) == 6
    assert all(16 <= point[0] <= 60 for segment in first.segments for point in segment)
    assert pick_element(path, 0, (.25, .36), .1) == ((6,), None)


def test_picking_compound_hatch_and_quantized_dashes(app, tmp_path):
    import pikepdf
    from plancheck.gui.picking import LineSelection, pick_element

    path = tmp_path / "compound-patterns.pdf"
    hatch = " ".join(
        f"20 {y} m 30 {y + 10} l" for y in range(10, 43, 3)
    )
    dashes = " ".join(
        f"{x} 80 m {x + 5} 80 l" for x in (10, 17.48, 25.08, 32.56, 40.16, 47.64, 55.24)
    )
    section = "5 65 m 15 65 l " + " ".join(
        f"{x} 65 m {x + length} 65 l"
        for x, length in ((18, .1), (21.1, 6), (30.1, .1), (33.2, 6),
                          (42.2, .1), (45.3, 6), (54.3, .1), (57.4, 6))
    )
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        page.Contents = pdf.make_stream(
            f"2 w 20 7 m 20 55 l S 30 7 m 30 55 l S "
            f".6 w {hatch} 60 15 m 69 24 l S {dashes} S {section} S".encode()
        )
        pdf.save(path)

    hatch_selection, _ = pick_element(path, 0, (.25, .79), .2)
    assert isinstance(hatch_selection, LineSelection)
    assert len(hatch_selection.segments) == 11
    assert all(20 - 1e-5 <= a[0] <= 30 + 1e-5 and 20 - 1e-5 <= b[0] <= 30 + 1e-5
               for a, b in hatch_selection.segments)
    dash_selection, _ = pick_element(path, 0, (.20, .20), .2)
    assert isinstance(dash_selection, LineSelection)
    assert len(dash_selection.segments) == 7
    section_selection, _ = pick_element(path, 0, (.24, .35), .2)
    assert isinstance(section_selection, LineSelection)
    assert len(section_selection.segments) == 8
    terminal, _ = pick_element(path, 0, (.10, .35), .2)
    assert isinstance(terminal, LineSelection)
    assert len(terminal.segments) == 1


@pytest.mark.parametrize("angle", [0, 27])
def test_picking_drawn_dimensions_keeps_three_rows_and_a_wall_distinct(app, tmp_path, angle):
    from math import cos, radians, sin

    import pikepdf
    from plancheck.gui.picking import DrawnDimensionSelection, pick_element

    path = tmp_path / "stacked-vector-dimensions.pdf"
    c, s = cos(radians(angle)), sin(radians(angle))
    tx, ty = 50 - 50*c + 50*s, 50 - 50*s - 50*c

    def position(x, y):
        return ((c*x - s*y + tx)/100, 1-(s*x + c*y + ty)/100)

    content = [f"{c} {s} {-s} {c} {tx} {ty} cm"]
    for y in (40, 52, 64):
        content.append(
            f"10 {y} m 90 {y} l 10 {y-6} m 10 {y+6} l 90 {y-6} m 90 {y+6} l "
            f"9 {y-1} m 11 {y+1} l 89 {y-1} m 91 {y+1} l S"
        )
        content.extend(f"{x} {y+1} m {x} {y+4} l S" for x in (47, 49, 51))
    content.append("10 80 m 90 80 l S")
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        page.Contents = pdf.make_stream(" ".join(content).encode())
        pdf.save(path)

    groups = []
    for y in (40, 52, 64):
        baseline, _ = pick_element(path, 0, position(50, y), .1)
        number, _ = pick_element(path, 0, position(47, y+2), .1)
        assert isinstance(baseline, DrawnDimensionSelection)
        assert baseline == number
        groups.append(baseline)
    assert len(set(groups)) == 3
    assert pick_element(path, 0, position(50, 80), .1) == ((12,), None)

    from plancheck.normalize import normalize_page

    page, = analyze_pdf(path).pages
    records, _ = normalize_page(page, frozenset({"dimension", "line"}), .1, experimental_dimensions=True)
    assert sum(item.kind == "dimension" for item in records) == 3
    remaining, _ = normalize_page(page, frozenset({"line"}), .1, experimental_dimensions=True)
    wall, = remaining
    assert wall.object_paths == ((12,),)


def test_picking_dimension_connects_split_interval_with_neighboring_ticks(app, tmp_path):
    import pikepdf
    from plancheck.gui.picking import DrawnDimensionSelection, pick_element

    source = tmp_path / "split-interval.pdf"
    content = [".3 w"]

    def interval(a, b, y):
        return (f"{a-2} {y} m {b+2} {y} l "
                f"{a} {y-5} m {a} {y+5} l {b} {y-5} m {b} {y+5} l "
                f"{a-1} {y-1} m {a+1} {y+1} l {b-1} {y-1} m {b+1} {y+1} l S")

    content.extend((
        interval(10, 25, 50), interval(25, 45, 50),
        "42 50 m 45 50 l 48 50 m 51 50 l "
        "45 45 m 45 55 l 48 45 m 48 55 l "
        "9 49 m 11 51 l 24 49 m 26 51 l S",
        interval(48, 80, 50),
        "62 52 m 62 56 l S 64 52 m 64 56 l S 66 52 m 66 56 l S",
        interval(10, 80, 35),
        "43 37 m 43 41 l S 45 37 m 45 41 l S 47 37 m 47 41 l S",
    ))
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        page.Contents = pdf.make_stream(" ".join(content).encode())
        pdf.save(source)

    def select(x, y):
        return pick_element(source, 0, (x / 100, 1 - y / 100), .1)[0]

    first = select(17, 50)
    assert isinstance(first, DrawnDimensionSelection)
    assert len(first.stations) == 5
    assert all(select(x, 50) == first for x in (35, 44, 49, 65))
    parallel = select(30, 35)
    assert isinstance(parallel, DrawnDimensionSelection)
    assert parallel != first


def test_picking_dimension_recovers_end_ticks_from_separate_pdf_paths(app, tmp_path):
    import pikepdf
    from plancheck.gui.picking import DrawnDimensionSelection, pick_element

    source = tmp_path / "detached-dimension-ticks.pdf"
    commands = [
        ".3 w 40 8 m 40 42 l 38 10 m 45 10 l 38 40 m 45 40 l S",
        "39 9 m 41 11 l 39 39 m 41 41 l S",
        "42 23 m 45 23 l S 42 25 m 45 25 l S 42 27 m 45 27 l S",
        "40 38 m 40 80 l 38 40 m 45 40 l 38 78 m 45 78 l S",
        "39 39 m 41 41 l 39 77 m 41 79 l S",
        "42 54 m 45 54 l S 42 56 m 45 56 l S 42 58 m 45 58 l S",
        "52 10 m 52 78 l S",
    ]
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        page.Contents = pdf.make_stream(" ".join(commands).encode())
        pdf.save(source)

    def select(x, y):
        return pick_element(source, 0, (x / 100, 1 - y / 100), .1)[0]

    group = select(40, 22)
    assert isinstance(group, DrawnDimensionSelection)
    assert len(group.stations) == 3
    assert select(40, 62) == select(40.65, 78.65) == group
    assert not isinstance(select(52, 48), DrawnDimensionSelection)


def test_picking_axis_groups_labelled_marker_with_native_dash(app, tmp_path):
    import pikepdf
    from plancheck.gui.picking import AxisSelection, pick_element

    source = tmp_path / "axis-marker.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(140, 100))
        page.Resources = pikepdf.Dictionary(Font=pikepdf.Dictionary(
            F1=pikepdf.Dictionary(Type=pikepdf.Name.Font, Subtype=pikepdf.Name.Type1,
                                  BaseFont=pikepdf.Name.Helvetica)))
        page.Contents = pdf.make_stream(
            b".4 w [8 3] 0 d 20 60 m 105 60 l S [] 0 d "
            b"105 60 m 112 67 l 119 60 l 112 53 l h S "
            b"BT /F1 5 Tf 109 58 Td (A2) Tj ET "
            b"[8 3] 0 d 20 43 m 105 43 l S"
        )
        pdf.save(source)

    def select(x, y):
        return pick_element(source, 0, (x / 140, 1 - y / 100), .12)[0]

    selected = select(24, 60)
    assert isinstance(selected, AxisSelection)
    assert selected == select(108.5, 63.5) == select(111, 59)
    assert not isinstance(select(24, 43), AxisSelection)


@pytest.mark.parametrize("opening", [False, True])
def test_picking_axis_with_two_heads_and_split_strokes(app, tmp_path, opening):
    import pikepdf
    from plancheck.gui.picking import AxisSelection, pick_element

    source = tmp_path / "split-axis.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(180, 90))
        page.Resources = pikepdf.Dictionary(Font=pikepdf.Dictionary(
            F1=pikepdf.Dictionary(Type=pikepdf.Name.Font, Subtype=pikepdf.Name.Type1,
                                  BaseFont=pikepdf.Name.Helvetica)))
        long_strokes = " ".join(
            f"{x} 60 m {x + 8} 60 l" for x in range(27, 140, 14)
            if not opening or x != 83
        )
        short_strokes = " ".join(f"{x} 60 m {x + 2} 60 l" for x in range(37, 136, 14))
        page.Contents = pdf.make_stream(
            (".4 w "
             "13 60 m 20 67 l 27 60 l 20 53 l h S "
             "147 60 m 154 67 l 161 60 l 154 53 l h S "
             "BT /F1 5 Tf 17 58 Td (R) Tj ET "
             "BT /F1 5 Tf 151 58 Td (R) Tj ET "
             f"{long_strokes} S {short_strokes} S "
             "[8 3] 0 d 27 44 m 153 44 l S").encode()
        )
        pdf.save(source)

    def select(x, y):
        return pick_element(source, 0, (x / 180, 1 - y / 90), .12)[0]

    picks = [select(x, y) for x, y in ((17, 64), (32, 60), (38, 60), (145, 60), (151, 64))]
    if opening:
        assert not all(result == picks[0] for result in picks)
    else:
        assert isinstance(picks[0], AxisSelection)
        assert all(result == picks[0] for result in picks)
        assert len(picks[0].object_paths) == 6

        from plancheck.compare import ComparisonOptions, compare_pdfs
        from plancheck.pdf_export import PdfExportOptions, export_pdf_result

        changed = tmp_path / "moved-axis.pdf"
        with pikepdf.open(source) as pdf:
            page = pdf.pages[0]
            page.Contents = pdf.make_stream(b"1 0 0 1 0 4 cm " + page.Contents.read_bytes())
            pdf.save(changed)
        before, = compare_pdfs(source, source).pages
        assert [(element.kind, element.object_paths) for element in before.before_elements
                if element.kind == "axis"] == [("axis", picks[0].object_paths)]
        comparison = ComparisonOptions(exclude={"axis"})
        filtered, = compare_pdfs(source, source, comparison).pages
        assert {element.kind for element in filtered.before_elements} == {"line"}
        included_pdf = tmp_path / "included.pdf"
        assert export_pdf_result(source, changed, included_pdf).marked_changes
        output = tmp_path / "hidden-axis.pdf"
        export_pdf_result(source, source, output, comparison, PdfExportOptions(hide_excluded={"axis"}))
        hidden, = compare_pdfs(output, output).pages
        assert {element.kind for element in hidden.before_elements} == {"line"}
    assert not isinstance(select(30, 44), AxisSelection)


def test_picking_dimension_follows_leader_to_offset_vector_label(app, tmp_path):
    import pikepdf
    from plancheck.gui.picking import DrawnDimensionSelection, pick_element

    source = tmp_path / "offset-label.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        page.Contents = pdf.make_stream(
            (".3 w 8 50 m 52 50 l 10 45 m 10 55 l 50 45 m 50 55 l "
             "9 49 m 11 51 l 49 49 m 51 51 l S "
             "30 50 m 47 74 l 61 74 l S "
             "49 75 m 49 78 l S 51 75 m 51 78 l S 53 75 m 53 78 l S "
             + "85 19 m 86 19 l S " * 41).encode()
        )
        pdf.save(source)

    def select(x, y):
        return pick_element(source, 0, (x / 100, 1 - y / 100), .10)[0]

    group = select(20, 50)
    assert isinstance(group, DrawnDimensionSelection)
    assert group == select(51, 76) == select(58, 74)
    assert not isinstance(select(85.5, 19), DrawnDimensionSelection)


def test_picking_dimension_annotation_on_a_rotated_page(app, tmp_path):
    import pikepdf
    from plancheck.gui.backend import PageSize, render_region
    from plancheck.gui.picking import DimensionAnnotationSelection, pick_element

    path = tmp_path / "dimension-annotation.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        page.obj.Rotate = 270
        page.Contents = pdf.make_stream(b"50 10 m 50 90 l S")
        page.obj.Annots = pikepdf.Array([
            pikepdf.Dictionary(
                Type=pikepdf.Name.Annot, Subtype=pikepdf.Name.Line, IT=pikepdf.Name.LineDimension,
                Contents="3,61m", Rect=pikepdf.Array([20, 45, 80, 55]),
                L=pikepdf.Array([20, 50, 80, 50]), F=flags,
            )
            for flags in (4, 36)
        ])
        page.obj.Annots[1].Rect = pikepdf.Array([10, 5, 90, 60])
        pdf.save(path)

    selected, layer = pick_element(path, 0, (.5, .5), .2)
    assert selected == DimensionAnnotationSelection((20, 45, 80, 55))
    assert layer is None
    assert pick_element(path, 0, (.8, .5), .2) == ((0,), None)
    image = render_region(path, 0, PageSize(100, 100, 1), (0, 0, 100, 100), 4, selected=selected)
    assert image.pixelColor(45 * 4, 50 * 4).name() == "#e60000"


def test_picking_groups_stroked_label_but_leaves_the_adjacent_row_separate(app, tmp_path):
    import pikepdf
    from plancheck.gui.picking import ObjectGroupSelection, pick_element

    path = tmp_path / "vector-label.pdf"
    label = (
        "10 30 m 10 38 l 13 38 l 14 36 l 13 34 l 10 34 l S "
        "10 34 m 13 34 l 14 32 l 13 30 l 10 30 l S "
        "16 30 m 16 38 l S 18 35 m 16 33 l 18 30 l S "
        "20 30 m 20 38 l S 20 30 m 28 30 l S "
    )
    nearby = "10 27 m 21 27 l S"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        page.Contents = pdf.make_stream(f".6 w 1 J {label} {nearby}".encode())
        pdf.save(path)

    first, _ = pick_element(path, 0, (.10, .64), .2)
    last, _ = pick_element(path, 0, (.23, .70), .2)
    assert first == last
    assert isinstance(first, ObjectGroupSelection)
    assert first.object_paths == tuple((idx,) for idx in range(6))
    assert pick_element(path, 0, (.14, .73), .2) == ((6,), None)


@pytest.mark.parametrize("scale", [1, 3])
def test_selected_segment_uses_full_transformed_stroke_width(app, tmp_path, scale):
    import pikepdf
    from plancheck.gui.picking import LineSelection, pick_element

    source = tmp_path / "thick-compound-lines.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(120, 100))
        page.Contents = pdf.make_stream(b"2 0 0 1 0 0 cm 8 w 20 20 m 20 80 l 40 20 m 40 80 l S")
        pdf.save(source)

    selection, _ = pick_element(source, 0, (40 / 120, .5), .1)
    assert isinstance(selection, LineSelection)
    assert len(selection.segments) == 1
    image = render_region(source, 0, PageSize(120, 100, 1), (10, 10, 90, 80), scale,
                          selected=selection)
    y = 40 * scale
    for x in range(32 * scale, 48 * scale):
        red, green, blue, _ = image.pixelColor(x - 10 * scale, y).getRgb()
        assert red > 200 and green < 20 and blue < 20
    assert image.pixelColor((31 - 10) * scale, y).getRgb()[:3] == (255, 255, 255)
    assert image.pixelColor((80 - 10) * scale, y).getRgb()[:3] == (0, 0, 0)


def test_picking_polyline_arcs_keeps_door_leaf_and_wc_sides_separate(app, tmp_path):
    from math import cos, radians, sin

    import pikepdf
    from plancheck.gui.picking import ArcSelection, pick_element

    source = tmp_path / "chord-arcs.pdf"
    door = [(35 + 22 * cos(radians(a)), 40 + 22 * sin(radians(a))) for a in range(0, 91, 9)]
    bowl = [(88 + 10 * cos(radians(a)), 60 + 10 * sin(radians(a))) for a in range(180, 361, 15)]

    def path(points):
        return " ".join(f"{x:.3f} {y:.3f} {'m' if i == 0 else 'l'}" for i, (x, y) in enumerate(points))

    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(120, 100))
        page.Contents = pdf.make_stream(
            (f".4 w {path([(35, 40), *door])} S "
             f"{path([(78, 72), *bowl, (98, 72)])} S").encode()
        )
        pdf.save(source)

    def select(x, y):
        return pick_element(source, 0, (x / 120, 1 - y / 100), .1)[0]

    for arc in (door, bowl):
        selections = [select((x + u) / 2, (y + v) / 2)
                      for (x, y), (u, v) in zip(arc, arc[1:])]
        first = selections[0]
        assert isinstance(first, ArcSelection)
        assert all(selection == first for selection in selections)
        assert len(first.segments) == len(arc) - 1
    assert not isinstance(select(45, 40), ArcSelection)
    assert not isinstance(select(78, 65), ArcSelection)


def test_picking_crossed_hatch_marks_both_directions_in_one_face(app, tmp_path):
    import pikepdf
    from shapely.geometry import LineString, box
    from plancheck.gui.picking import PatternSelection, pick_element

    source = tmp_path / "crossed-hatch.pdf"
    commands = []
    expected = []
    for left in (20, 45):
        face = box(left, 20, left + 20, 40)
        commands.append(f"1.2 w {left} 20 20 20 re S .3 w")
        for slope in (.6, -1.2):
            family = []
            for y in range(10, 70, 5):
                carrier = LineString(((left, y), (left + 20, y + 20 * slope)))
                line = face.intersection(carrier)
                if line.geom_type == "LineString" and line.length > .1:
                    a, b = line.coords
                    family.append((a, b))
                    commands.append(f"{a[0]} {a[1]} m {b[0]} {b[1]} l S")
            expected.append(family)
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        page.Contents = pdf.make_stream(" ".join(commands).encode())
        pdf.save(source)

    def select_on(segment):
        (x, y), (u, v) = segment
        x, y = x + .37 * (u - x), y + .37 * (v - y)
        return pick_element(source, 0, (x / 100, 1 - y / 100), .1)[0]

    for start in (0, 2):
        families = expected[start:start + 2]
        first = select_on(families[0][1])
        assert isinstance(first, PatternSelection)
        assert all(select_on(segment) == first for family in families for segment in family)
        actual = {tuple((round(x, 3), round(y, 3)) for x, y in segment) for segment in first.segments}
        assert actual == {tuple((round(x, 3), round(y, 3)) for x, y in segment)
                          for family in families for segment in family}


def test_picking_hatch_and_outline_in_same_pdf_path(app, tmp_path):
    import pikepdf
    from shapely.geometry import LineString, box
    from plancheck.gui.picking import LineSelection, PatternSelection, pick_element

    source = tmp_path / "shared-outline-and-hatch.pdf"
    face = box(20, 20, 45, 37)
    segments = []
    for slope in (.6, -1.2):
        for offset in range(5, 70, 5):
            part = face.intersection(LineString(((20, offset), (45, offset + 25 * slope))))
            if part.geom_type == "LineString" and part.length > .25:
                segments.append(tuple(part.coords))
    marks = " ".join(f"{x} {y} m {u} {v} l" for (x, y), (u, v) in segments)
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        page.Contents = pdf.make_stream(f".3 w 20 20 25 17 re {marks} S".encode())
        pdf.save(source)

    def select(x, y):
        return pick_element(source, 0, (x / 100, 1 - y / 100), .08)[0]

    picks = [select(x + .37 * (u - x), y + .37 * (v - y)) for (x, y), (u, v) in segments]
    selection = picks[0]
    assert isinstance(selection, PatternSelection)
    assert all(result == selection for result in picks)
    assert len(selection.segments) == len(segments)
    edge = select(31.5, 20)
    assert isinstance(edge, LineSelection)
    assert len(edge.segments) == 1
    assert all(y == pytest.approx(20) for _, y in edge.segments[0])


@pytest.mark.parametrize("paint_type", [1, 2])
def test_native_hatch_selection_recolors_only_its_pattern_strokes(app, tmp_path, paint_type):
    import pikepdf
    from plancheck.gui.backend import page_sizes, render_region
    from plancheck.gui.picking import NativeHatchSelection, pick_element

    source = tmp_path / "native-hatch-selection.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        cell = pdf.make_stream(b"1 w 0 2 m 8 2 l S")
        cell.PatternType = 1
        cell.PaintType = paint_type
        cell.TilingType = 1
        cell.BBox = pikepdf.Array([0, 0, 8, 8])
        cell.XStep = 8
        cell.YStep = 8
        cell.Resources = pikepdf.Dictionary()
        page.Resources = pikepdf.Dictionary(Pattern=pikepdf.Dictionary(P=cell))
        if paint_type == 2:
            page.Resources.ColorSpace = pikepdf.Dictionary(
                PCS=pikepdf.Array([pikepdf.Name.Pattern, pikepdf.Name.DeviceRGB])
            )
        paint = b"/Pattern cs /P scn" if paint_type == 1 else b"/PCS cs 0 0 0 /P scn"
        page.Contents = pdf.make_stream(paint + b" 10 10 26 26 re f 54 10 26 26 re f")
        pdf.save(source)

    selection, _ = pick_element(source, 0, (.2, .82), .08)
    assert isinstance(selection, NativeHatchSelection)
    size, = page_sizes(source)
    marked = render_region(source, 0, size, (0, 0, 100, 100), 4, selected=selection)
    original = render_region(source, 0, size, (0, 0, 100, 100), 4)
    for x, y in ((18, 18), (18, 26)):
        red = marked.pixelColor(4*x, 4*(100-y))
        assert red.red() > 200 and red.green() < 30 and red.blue() < 30
    for x, y in ((18, 22), (62, 18), (8, 18)):
        assert marked.pixelColor(4*x, 4*(100-y)) == original.pixelColor(4*x, 4*(100-y))


@pytest.mark.parametrize("overlap", [0, 3])
def test_native_hatch_continues_across_axis_but_stops_at_solid_joint(app, tmp_path, overlap):
    import pikepdf
    from plancheck.gui.backend import page_sizes, render_region
    from plancheck.gui.picking import NativeHatchSelection, pick_element

    path = tmp_path / "axis-crossing-native-hatch.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        cell = pdf.make_stream(b"1 w 0 2 m 8 2 l S")
        cell.PatternType = cell.PaintType = cell.TilingType = 1
        cell.BBox = pikepdf.Array([0, 0, 8, 8])
        cell.XStep = cell.YStep = 8
        cell.Resources = pikepdf.Dictionary()
        page.Resources = pikepdf.Dictionary(Pattern=pikepdf.Dictionary(P=cell))
        page.Contents = pdf.make_stream(
            (f"/Pattern cs /P scn 10 10 26 26 re f {36-overlap} 10 m "
             f"62 10 l 62 20 l 62 36 l {36-overlap} 36 l h f "
             "62 10 26 26 re f .4 w [8 3] 0 d 36 5 m 36 45 l S [] 0 d 62 10 m 62 36 l S").encode()
        )
        pdf.save(path)

    def select(x):
        return pick_element(path, 0, (x/100, .82), .08)[0]

    group = select(18)
    assert group == select(48) == NativeHatchSelection(((0,), (1,)))
    assert select(72) == NativeHatchSelection(((2,),))
    size, = page_sizes(path)
    marked = render_region(path, 0, size, (0, 0, 100, 100), 4, selected=group)
    for x in (18, 48):
        assert marked.pixelColor(4*x, 4*82).red() > 200
        assert marked.pixelColor(4*x, 4*82).green() < 30
    assert marked.pixelColor(4*72, 4*82).red() < 30
    assert marked.pixelColor(4*48, 4*78).green() > 230


def test_picking_hatch_uses_solid_fill_as_boundary(app, tmp_path):
    import pikepdf
    from plancheck.gui.picking import PatternSelection, pick_element

    source = tmp_path / "filled-walls.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        # Two filled walls and an open outline share one hatch path with an unrelated line.
        marks = " ".join(
            f"{x} {y} m {x + 6} {y + 6} l"
            for x in (20, 32, 48) for y in (22, 30, 38, 46)
        )
        page.Contents = pdf.make_stream(
            (f".9 g 20 20 6 34 re f 32 20 6 34 re f .4 w {marks} 20 20 m 20 54 l S "
             "1.2 w 48 20 m 48 54 l 54 20 m 54 54 l S").encode()
        )
        pdf.save(source)

    def select(x, y):
        return pick_element(source, 0, (x / 100, 1 - y / 100), .08)[0]

    first = select(23, 25)
    assert isinstance(first, PatternSelection)
    assert len(first.segments) == 4
    assert select(23, 49) == first
    second = select(35, 25)
    assert isinstance(second, PatternSelection)
    assert len(second.segments) == 4
    assert second != first
    assert not isinstance(select(20, 42), PatternSelection)
    strip = select(51, 25)
    assert isinstance(strip, PatternSelection)
    assert len(strip.segments) == 4
    assert select(51, 49) == strip
    assert not isinstance(select(48, 42), PatternSelection)


@pytest.mark.parametrize("shape", ["L", "T", "joint"])
def test_picking_wall_hatch_follows_open_junctions(app, tmp_path, shape):
    import pikepdf
    from shapely.geometry import LineString, box
    from plancheck.gui.picking import PatternSelection, pick_element

    source = tmp_path / "wall-junction.pdf"
    stem = box(20, 20, 34, 65)
    arm = box(20 if shape != "T" else 8, 65, 78, 79)
    face = stem.union(arm)
    outline = " ".join(f"{x} {y} {'m' if not i else 'l'}"
                       for i, (x, y) in enumerate(face.exterior.coords))
    commands = [f"1.2 w {outline} S"]
    if shape == "joint":
        commands.append("20 65 m 34 65 l S")
    commands.append(".3 w")
    regions = (stem, arm) if shape == "joint" else (face,)
    expected = []
    for region in regions:
        strokes = []
        for offset in range(-65, 86, 3):
            line = region.intersection(LineString(((0, offset), (100, 100 + offset))))
            parts = (line,) if line.geom_type == "LineString" else getattr(line, "geoms", ())
            for part in parts:
                if part.geom_type == "LineString" and part.length > .25:
                    a, b = part.coords[0], part.coords[-1]
                    strokes.append((a, b))
                    commands.append(f"{a[0]} {a[1]} m {b[0]} {b[1]} l")
        expected.append(strokes)
    commands.append("S")
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        page.Contents = pdf.make_stream(" ".join(commands).encode())
        pdf.save(source)

    for strokes in expected:
        selections = []
        for (x, y), (u, v) in strokes:
            hit = pick_element(source, 0, ((x + u) / 200, 1 - (y + v) / 200), .08)
            selections.append(hit[0])
        first = selections[0]
        assert isinstance(first, PatternSelection)
        assert len(first.segments) == len(strokes)
        assert all(selection == first for selection in selections)


def test_picking_continuous_wall_hatch_across_transverse_connections(app, tmp_path):
    import pikepdf
    from plancheck.gui.picking import LineSelection, pick_element

    source = tmp_path / "wall-hatch-connections.pdf"
    stations = range(10, 106, 3)
    hatch = " ".join(f"20 {y} m 30 {y + 10} l" for y in stations)
    branch = " ".join(f"30 {y + 10} m 35 {y + 15} l" for y in (40, 43, 73, 76))
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(120, 140))
        page.Contents = pdf.make_stream(
            f"2 w 20 7 m 20 118 l S 30 7 m 30 118 l S "
            f".6 w {hatch} 60 15 m 69 24 l S {branch} S".encode()
        )
        pdf.save(source)

    def pick(x, y):
        return pick_element(source, 0, (x / 120, 1 - y / 140), .1)[0]

    expected = frozenset(frozenset(((20, y), (30, y + 10))) for y in stations)
    for y in (16, 40, 55, 73, 91):
        selection = pick(25, y + 5)
        assert isinstance(selection, LineSelection)
        actual = frozenset(frozenset((round(x, 4), round(y, 4)) for x, y in segment)
                           for segment in selection.segments)
        assert actual == expected

    assert pick(32.5, 52.5) != pick(25, 45)


def test_picking_round_dot_selects_framed_hatch(app, tmp_path):
    import pikepdf
    from plancheck.gui.picking import ObjectGroupSelection, pick_element

    path = tmp_path / "dots.pdf"
    dots = "".join(f"{x} {y} m {x} {y} l S\n" for y in (20, 25) for x in range(22, 48, 5))
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        page.Contents = pdf.make_stream(
            f"1 w 20 20 30 10 re S q 20 20 30 10 re W n .4 w 1 J\n{dots}Q".encode()
        )
        pdf.save(path)
    selected, _ = pick_element(path, 0, (.32, .75), .2)
    assert isinstance(selected, ObjectGroupSelection)
    assert len(selected.object_paths) == 12


@pytest.mark.parametrize("compound", [False, True])
def test_picking_dimension_marks_its_members_without_parallel_chain(app, tmp_path, compound):
    import pikepdf
    from plancheck.gui.picking import ObjectGroupSelection, pick_element

    path = tmp_path / "dimensions.pdf"
    commands = ["0.8 w"]
    if compound:
        commands.append("/OC /Dimensions BDC")
    for y in (60, 76):
        for a, b in ((25, 61), (61, 97)):
            commands.append(f"{a} {y} m {b} {y} l S")
            if (a, y) == (25, 76):
                for text, x in (("21", 37), (",", 45.2), ("00", 48.5)):
                    commands.append(f"BT /F 6 Tf {x} {y + 2} Td ({text}) Tj ET")
            else:
                commands.append(f"BT /F 6 Tf {a + 12} {y + 2} Td (3,60) Tj ET")
        marks = [mark for x in (25, 61, 97) for mark in (
            f"{x} {y - 3} m {x} {y + 4} l", f"{x - 2} {y - 2} m {x + 2} {y + 2} l",
        )]
        commands.extend([" ".join(marks) + " S"] if compound else [mark + " S" for mark in marks])
    if compound:
        commands += ["EMC /OC /Grid BDC", "25 56 m 25 65 l S EMC"]
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(160, 120))
        page.Resources = pikepdf.Dictionary(Font=pikepdf.Dictionary(F=pikepdf.Dictionary(
            Type=pikepdf.Name.Font, Subtype=pikepdf.Name.Type1, BaseFont=pikepdf.Name.Courier,
        )))
        if compound:
            layers = pikepdf.Dictionary({f"/{name}": pdf.make_indirect(pikepdf.Dictionary(
                Type=pikepdf.Name.OCG, Name=pikepdf.String(name),
            )) for name in ("Dimensions", "Grid")})
            page.Resources.Properties = layers
            pdf.Root.OCProperties = pikepdf.Dictionary(OCGs=pikepdf.Array(list(layers.values())),
                                                       D=pikepdf.Dictionary())
        page.Contents = pdf.make_stream("\n".join(commands).encode())
        pdf.save(path)

    def select(x, y):
        return pick_element(path, 0, (x / 160, 1 - y / 120), .4)[0]

    selected = select(45, 60)
    neighbor = select(45, 76)
    assert isinstance(selected, ObjectGroupSelection)
    assert isinstance(neighbor, ObjectGroupSelection)
    assert len(neighbor.object_paths) == (7 if compound else 12)
    assert len(selected.object_paths) == (5 if compound else 10)
    assert selected == select(82, 60) == select(61, 59) == select(39, 64)
    if compound:
        assert select(25, 56.5) not in (selected, neighbor)
    assert set(selected.object_paths).isdisjoint(neighbor.object_paths)
    image = render_region(path, 0, PageSize(160, 120, 1), (0, 0, 160, 120), 4, selected=selected)
    assert image.pixelColor(82 * 4, 60 * 4).name() == "#e60000"
    assert image.pixelColor(82 * 4, 44 * 4).name() == "#000000"


def test_result_list_focuses_only_extended_line_end(app, window, tmp_path):
    import pikepdf

    for index, end in enumerate((55, 125)):
        path = tmp_path / f"plan-{index}.pdf"
        with pikepdf.Pdf.new() as pdf:
            page = pdf.add_blank_page()
            page.Contents = pdf.make_stream(f"30 70 m {end} 70 l S".encode())
            pdf.save(path)
        window.set_file(index, path)

    wait(app, lambda: all(window.plans))
    window.start_comparison()
    wait(app, lambda: window.stack.currentIndex() == 1)
    (kind, page, bounds, _), = window.mark_items
    assert (kind, page) == ("new", 0)
    assert bounds == pytest.approx(tuple(point * 25.4 / 72 for point in (55, 70, 125, 70)))
    assert window.new_count.text() == "Hinzugekommen (1)"
    assert window.old_count.text() == "Entfallen (0)"


def test_result_list_focuses_only_extended_dimension_end(app, window, tmp_path, monkeypatch):
    import pikepdf

    monkeypatch.setenv("PLANCHECK_EXPERIMENTAL_DIMENSIONS", "1")
    window.prefs = type(window.prefs)(excluded=frozenset())
    for index, end in enumerate((80, 92)):
        path = tmp_path / f"dimension-{index}.pdf"
        with pikepdf.Pdf.new() as pdf:
            page = pdf.add_blank_page(page_size=(160, 120))
            page.Resources = pikepdf.Dictionary(Font=pikepdf.Dictionary(
                F1=pikepdf.Dictionary(Type=pikepdf.Name.Font, Subtype=pikepdf.Name.Type1,
                                      BaseFont=pikepdf.Name.Helvetica),
            ))
            page.Contents = pdf.make_stream(f"""
                20 60 m {end} 60 l S
                20 50 m 20 64 l S 18 58 m 22 62 l S
                {end} 50 m {end} 64 l S {end-2} 58 m {end+2} 62 l S
                BT /F1 8 Tf 42 62 Td (3,60) Tj ET
            """.encode())
            pdf.save(path)
        window.set_file(index, path)

    wait(app, lambda: all(window.plans))
    window.start_comparison()
    wait(app, lambda: window.stack.currentIndex() == 1)
    (kind, page, bounds, _), = window.mark_items
    assert (kind, page) == ("new", 0)
    assert bounds[0] == pytest.approx(80 * 25.4 / 72)
    assert bounds[2] == pytest.approx(92 * 25.4 / 72)


def test_drop_pdf_on_either_plan_field(app, window):
    from PySide6.QtCore import QMimeData, QUrl
    from PySide6.QtGui import QDragEnterEvent, QDragLeaveEvent, QDropEvent

    for index, rev in ((1, "neu"), (0, "alt")):
        path = PAIR / f"aenderungen-{rev}.pdf"
        panel = window.fields[index].panel
        position = panel.mapTo(window, panel.rect().center())
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(path))])
        enter = QDragEnterEvent(position, Qt.DropAction.CopyAction, mime,
                                Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        QApplication.sendEvent(window, enter)
        assert enter.isAccepted()
        assert panel.property("dropTarget")
        QApplication.sendEvent(window, QDragLeaveEvent())
        assert not panel.property("dropTarget")
        QApplication.sendEvent(window, enter)
        drop = QDropEvent(QPointF(position), Qt.DropAction.CopyAction, mime,
                          Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        QApplication.sendEvent(window, drop)
        assert drop.isAccepted()
        assert window.paths[index] == path
        assert not panel.property("dropTarget")
        if index == 1:
            assert window.paths[0] is None

    wait(app, lambda: all(window.plans))


def test_file_dialog_comparison_preview_and_vector_save(app, window, monkeypatch, tmp_path):
    a, b = (PAIR / f"aenderungen-{rev}.pdf" for rev in ("alt", "neu"))
    original = a.read_bytes(), b.read_bytes()
    selection = iter([a, b])
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(next(selection)), ""))
    field_a, field_b = (window.findChild(QToolButton, name) for name in ("openA", "openB"))
    pdf_icon_position = QPoint(22, field_a.height() // 2)
    assert QApplication.widgetAt(field_a.mapToGlobal(pdf_icon_position)) is field_a
    QTest.mouseClick(field_a, Qt.MouseButton.LeftButton, pos=pdf_icon_position)
    field_b.setFocus()
    QTest.keyClick(field_b, Qt.Key.Key_Space)
    assert not window.compare_button.isEnabled()
    wait(app, lambda: all(window.plans) and all(view.canvas.image is not None for view in window.previews))
    assert window.fields[0].text.text() == a.stem

    canvas = window.previews[0].canvas
    canvas.step_zoom(1)
    assert window.previews[1].canvas.zoom == canvas.zoom
    click(window.sync)
    canvas.step_zoom(1)
    assert window.previews[1].canvas.zoom != canvas.zoom
    click(window.findChild(QToolButton, "mode_hand"))
    old_center = QPointF(canvas.center)
    QTest.mousePress(canvas, Qt.MouseButton.LeftButton, pos=QPoint(100, 100))
    QTest.mouseMove(canvas, QPoint(150, 120))
    QTest.mouseRelease(canvas, Qt.MouseButton.LeftButton, pos=QPoint(150, 120))
    assert canvas.center != old_center
    click(window.findChild(QToolButton, "fitPlans"))
    assert canvas.zoom == 1
    display = window.display
    popup_positions = []
    for mode, visibility in ((1, (True, False)), (2, (False, True)), (0, (True, True))):
        click(display)
        popup = display.display_popup.choices
        wait(app, lambda: popup.isVisible() and popup.window().mask().isEmpty())
        app.processEvents()
        geometry = popup.window().geometry()
        assert geometry.bottom() + 1 == display.mapToGlobal(QPoint()).y() + display.display_popup.join.overlap
        assert geometry.left() == display.mapToGlobal(QPoint()).x()
        popup_positions.append(geometry.topLeft())
        QTest.keyClick(popup, Qt.Key.Key_Home)
        for _ in range(mode):
            QTest.keyClick(popup, Qt.Key.Key_Down)
        QTest.keyClick(popup, Qt.Key.Key_Return)
        wait(app, lambda: not popup.isVisible())
        assert display.currentIndex() == mode
        assert tuple(preview.isVisible() for preview in window.previews) == visibility
    assert popup_positions[0] == popup_positions[1] == popup_positions[2]
    click(display)
    last_item = popup.visualRect(display.model().index(2, 0))
    assert popup.viewport().rect().contains(last_item)
    QTest.mouseClick(popup.viewport(), Qt.MouseButton.LeftButton, pos=last_item.center())
    assert display.currentIndex() == 2
    assert not popup.isVisible()
    click(display)
    first_item = popup.visualRect(display.model().index(0, 0))
    assert popup.viewport().rect().contains(first_item)
    QTest.mouseClick(popup.viewport(), Qt.MouseButton.LeftButton, pos=first_item.center())
    assert display.currentText() == "Nebeneinander"
    assert all(preview.isVisible() for preview in window.previews)
    assert not popup.isVisible()
    click(display)
    QTest.keyClick(popup, Qt.Key.Key_Escape)
    assert not popup.isVisible() and display.currentIndex() == 0

    click(window.compare_button)
    assert window.comparing
    wait(app, lambda: window.stack.currentIndex() == 1 and window.result.canvas.image is not None)
    assert window.mark_items and "Abweichungen" in window.changes.title.text()
    click(window.findChild(QToolButton, "focusChange1"))
    assert window.result.canvas.zoom > 1
    full = window.result_file
    window.show_old.setChecked(False)
    wait(app, lambda: (True, False) in window.variants and window.result.canvas.path != full)
    assert window.result.canvas.zoom > 1
    assert analyze_pdf(full).pages[0].elements != analyze_pdf(window.result.canvas.path).pages[0].elements

    destination = tmp_path / "saved.pdf"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(destination), ""))
    click(window.save_button)
    wait(app, lambda: destination.is_file() and not window.saving)
    assert destination.read_bytes() == full.read_bytes()
    assert analyze_pdf(destination).pages
    assert (a.read_bytes(), b.read_bytes()) == original
    from PySide6.QtWidgets import QMenu

    start = window.findChild(QToolButton, "footerLogo")
    menu = start.findChild(QMenu, "startMenu")
    window.layer_visibility[0]["test"] = False
    window.layer_removed[1]["test"] = True
    window.layer_excluded.add("test")
    window.highlighted_layers.add("test")
    click(start)
    wait(app, lambda: menu.isVisible() and menu.mask().isEmpty())
    QTest.mouseClick(menu, Qt.MouseButton.LeftButton, pos=menu.actionGeometry(menu.actions()[0]).center())
    assert window.paths == window.plans == [None, None] and window.stack.currentIndex() == 0
    assert all(preview.canvas.path is None for preview in window.previews)
    assert not any(window.layer_visibility) and not any(window.layer_removed)
    assert not window.layer_excluded and not window.highlighted_layers
    assert not window.compare_button.isEnabled()


def test_plan_colors_popup_opens_below_field(app, window):
    dialog = SettingsDialog(window.prefs, window)
    dialog.move(35, 35)
    dialog.show()
    mode = dialog.mode
    try:
        assert [mode.itemText(i) for i in range(mode.count())] == [
            "Schwarz", "Grau", "Graustufen", "Originalfarben",
        ]
        assert mode.currentData() == "original"
        mode.setCurrentIndex(mode.findData("gray"))
        mode.showPopup()
        popup = mode.display_popup
        view = popup.choices
        field_bottom = mode.mapToGlobal(QPoint(0, mode.height())).y()
        popup.slide.setCurrentTime(125)
        halfway = popup.choices.y()
        assert popup.y() + popup.mask().boundingRect().top() == field_bottom - popup.join.overlap
        wait(app, lambda: view.isVisible() and popup.mask().isEmpty())
        assert popup.choices.y() > halfway
        assert popup.y() + popup.join.overlap == field_bottom
        assert all(view.viewport().rect().contains(view.visualRect(mode.model().index(i, 0)))
                   for i in range(mode.count()))
        QTest.mouseClick(popup, Qt.MouseButton.LeftButton,
                         pos=popup.mapFromGlobal(mode.mapToGlobal(mode.rect().center())))
        for t in (125, 50, 1):
            popup.slide.setCurrentTime(t)
            assert popup.y() + popup.mask().boundingRect().top() == field_bottom - popup.join.overlap
            assert popup.join.mapToGlobal(QPoint()).y() == field_bottom - popup.join.overlap
        wait(app, lambda: not popup.isVisible())
        assert mode.currentData() == "gray"
        click(mode)
        wait(app, lambda: view.isVisible() and popup.mask().isEmpty())
        QTest.mouseClick(view.viewport(), Qt.MouseButton.LeftButton,
                         pos=view.visualRect(mode.model().index(2, 0)).center())
        assert mode.currentData() == "grayscale" and not popup.isVisible()
    finally:
        mode.hidePopup()
        dialog.close()


def test_settings_preferences(app, window):
    dialog = SettingsDialog(window.prefs, window)
    compare_dimension, keep_dimension = dialog.types["dimension"]
    assert not compare_dimension.isChecked() and keep_dimension.isChecked()
    hatch = dialog.types["hatch"]
    assert hatch[0].isChecked() and hatch[1].isChecked() and not hatch[1].isEnabled()
    hatch[0].setChecked(False)
    assert hatch[1].isEnabled()
    row = dialog.types["area"]
    assert not row[0].isChecked() and row[1].isChecked() and row[1].isEnabled()
    image = dialog.types["image"]
    assert not image[0].isChecked() and image[1].isChecked() and image[1].isEnabled()
    text = dialog.types["text"]
    assert not text[0].isChecked() and text[1].isChecked() and text[1].isEnabled()
    row[1].setChecked(False)
    dialog.mode.setCurrentIndex(dialog.mode.findData("grayscale"))
    dialog.colors.update(new_color="#1055DD", old_color="#AA2680")
    prefs = dialog.preferences()
    store_preferences(window.settings, prefs)
    assert load_preferences(window.settings) == prefs
    assert prefs.comparison().exclude == {"area", "image", "hatch", "dimension", "text", "axis"}
    assert prefs.export().hide_excluded == {"area"}
    assert prefs.export().plan_mode == "grayscale"
    hatch[0].setChecked(True)
    image[0].setChecked(True)
    row[0].setChecked(True)
    store_preferences(window.settings, dialog.preferences())
    assert load_preferences(window.settings).excluded == {"dimension", "text", "axis"}


def test_layer_sidebar_sorts_unique_names_across_sources(app, window, tmp_path):
    import pikepdf
    from PySide6.QtWidgets import QLabel

    path = tmp_path / "layer.pdf"
    with pikepdf.Pdf.new() as pdf:
        pdf.add_blank_page()
        groups = [
            pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.OCG, Name=pikepdf.String(name)))
            for name in ("Z_Schalung", "01_Bemaßung")
        ]
        pdf.Root.OCProperties = pikepdf.Dictionary(
            OCGs=pikepdf.Array(groups),
            D=pikepdf.Dictionary(OFF=pikepdf.Array([groups[1]])),
        )
        pdf.save(path)
    other = tmp_path / "other.pdf"
    with pikepdf.open(PAIR / "form-instanz-neu.pdf") as pdf:
        group = pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.OCG, Name=pikepdf.String("02_Wände")))
        pdf.Root.OCProperties = pikepdf.Dictionary(OCGs=pikepdf.Array([group]), D=pikepdf.Dictionary())
        pdf.save(other)
    window.set_file(0, path)
    window.set_file(1, other)
    wait(app, lambda: all(window.plans))

    def labels():
        return [label.text() for label in window.layers.body.findChildren(QLabel)]

    expected = ["01_Bemaßung", "02_Wände", "Z_Schalung", "Ohne Ebenenzuordnung"]
    assert labels() == expected
    window.swap()
    assert labels() == expected


def test_settings_applied_to_real_pdf(app, window):
    from pypdfium2 import PdfDocument
    from plancheck.extract import _pdfium_lock

    path = PAIR / "planfarben-filter-neu.pdf"
    window.prefs = Preferences(
        excluded=frozenset({"image"}), hidden=frozenset({"image"}),
        plan_mode="grayscale", new_color="#1055DD", old_color="#AA2680",
    )
    window.set_file(0, PAIR / "planfarben-filter-alt.pdf")
    window.set_file(1, path)
    wait(app, lambda: all(window.plans))
    click(window.compare_button)
    wait(app, lambda: window.result_file is not None)
    assert all(item.kind != "image" for item in analyze_pdf(window.result_file).pages[0].elements)
    assert "#1055DD" in window.new_swatch.styleSheet()
    with _pdfium_lock, PdfDocument(window.result_file) as document:
        page = document[0]
        bitmap = page.render(scale=4)
        try:
            colors = bitmap.to_pil().convert("RGB").getcolors(640_000)
            palette = {color for _, color in colors}
            assert {(16, 85, 221), (170, 38, 128), (182, 182, 182)} <= palette
        finally:
            bitmap.close()
            page.close()


def test_pdf_errors_and_swap(app, window, tmp_path):
    malformed = tmp_path / "invalid.pdf"
    malformed.write_text("kein PDF")
    window.set_file(0, malformed)
    wait(app, lambda: bool(window.dialogs))
    assert "konnte nicht geöffnet" in window.status.text()
    assert not window.compare_button.isEnabled()
    for dialog in list(window.dialogs):
        dialog.close()
    a, b = (PAIR / f"form-instanz-{rev}.pdf" for rev in ("alt", "neu"))
    window.set_file(0, a)
    window.set_file(1, b)
    wait(app, lambda: all(window.plans))
    click(window.findChild(QToolButton, "swapPlans"))
    assert window.paths == [b, a]
    assert window.fields[0].text.text() == b.stem


def test_a0_preview_renders_only_requested_pixels(tmp_path):
    import pikepdf

    path = tmp_path / "A0.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(3370, 2384))
        page.Contents = pdf.make_stream(b"3 w 1700 1400 m 1800 1400 l S")
        pdf.save(path)
    tile = render_region(path, 0, PageSize(3370, 2384, 1), (1690, 950, 120, 80), 8)
    assert tile.width() == 960 and tile.height() == 640
    assert tile.width() * tile.height() < PREVIEW_PIXEL_BUDGET
    assert tile.pixelColor(400, 275).lightness() < 50
    full = render_region(path, 0, PageSize(3370, 2384, 1), (0, 0, 3370, 2384), 8)
    assert full.width() * full.height() < PREVIEW_PIXEL_BUDGET * 1.005


def test_settings_dialog_applies_and_persists_via_start_menu(app, window):
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QMenu

    def accept():
        dialog = app.activeModalWidget()
        assert isinstance(dialog, SettingsDialog)
        assert tuple(dialog.types) == ("line", "curve", "hatch", "text", "axis", "dimension", "image", "area")
        assert [kind for kind, (compare, _) in dialog.types.items() if compare.isChecked()] == [
            "line", "curve", "hatch",
        ]
        assert all(keep.isChecked() for _, keep in dialog.types.values())
        dialog.types["text"][0].setChecked(True)
        dialog.mode.setCurrentIndex(dialog.mode.findData("black"))
        dialog.accept()

    assert window.findChild(QToolButton, "openSettings") is None
    start = window.findChild(QToolButton, "footerLogo")
    menu = start.findChild(QMenu, "startMenu")
    click(start)
    wait(app, lambda: menu.isVisible() and menu.mask().isEmpty())
    settings = next(action for action in menu.actions() if action.text() == "Einstellungen")
    QTimer.singleShot(0, accept)
    QTest.mouseClick(menu, Qt.MouseButton.LeftButton, pos=menu.actionGeometry(settings).center())
    assert window.prefs.plan_mode == "black"
    assert window.prefs.excluded == {"area", "image", "dimension", "axis"}
    assert window.prefs.hidden == frozenset()
    assert load_preferences(window.settings) == window.prefs


def test_saved_filters_enable_hatch_once_and_keep_other_choices(tmp_path):
    from dataclasses import replace

    settings = QSettings(str(tmp_path / "gui.ini"), QSettings.Format.IniFormat)
    settings.setValue("filter/hatchConfigured", True)
    settings.setValue("filter/dimensionConfigured", True)
    settings.setValue("filter/excluded", "curve,hatch,image")
    settings.setValue("filter/hidden", "curve,hatch")
    prefs = load_preferences(settings)
    assert prefs.excluded == {"curve", "image", "axis"}
    assert prefs.hidden == {"curve"}
    assert load_preferences(settings) == prefs
    choice = replace(prefs, excluded=prefs.excluded | {"hatch"})
    store_preferences(settings, choice)
    assert load_preferences(settings) == choice


@pytest.mark.parametrize("width", [880, 1440, 1701])
def test_compare_button_aligns_with_pdf_fields(app, window, width):
    window.resize(width, 580)
    app.processEvents()
    button = window.compare_button
    panels = [field.panel for field in window.fields]
    for panel in panels:
        assert button.mapTo(window, QPoint()).y() == panel.mapTo(window, QPoint()).y()
        assert button.height() == panel.height()
    assert button.mapTo(window, QPoint()).x() == window.layers.mapTo(window, QPoint()).x()
    for panel, view in zip(panels, window.previews):
        assert panel.mapTo(window, QPoint()).x() - view.mapTo(window, QPoint()).x() == 20
        assert panel.width() == view.width() - 40
    swap = window.findChild(QToolButton, "swapPlans")
    left_gap = swap.mapTo(window, QPoint()).x() - (panels[0].mapTo(window, QPoint()).x() + panels[0].width())
    right_gap = panels[1].mapTo(window, QPoint()).x() - (swap.mapTo(window, QPoint()).x() + swap.width())
    assert left_gap == right_gap > 0


def test_compact_window_keeps_primary_actions_visible(app, window):
    window.resize(880, 580)
    app.processEvents()
    assert window.compare_button.property("compact") is True
    for control in (window.compare_button, window.save_button):
        assert control.isVisible()
        right_edge = control.mapTo(window, control.rect().topRight()).x()
        assert right_edge < window.width()
    assert not window.sync_label.isVisible()


def test_gui_remains_responsive_while_comparing(app, window, monkeypatch):
    from threading import Event

    from PySide6.QtCore import QTimer
    import plancheck.gui.app as gui

    running, release = Event(), Event()
    original = gui.build_result

    def delayed(*args, **kwargs):
        running.set()
        if not release.wait(8):
            raise RuntimeError("Vergleichstest hat Zeitlimit überschritten")
        return original(*args, **kwargs)

    monkeypatch.setattr(gui, "build_result", delayed)
    for index, rev in enumerate(("alt", "neu")):
        window.set_file(index, PAIR / f"form-instanz-{rev}.pdf")
    wait(app, lambda: all(window.plans))
    try:
        click(window.compare_button)
        wait(app, running.is_set)
        ticks = []
        QTimer.singleShot(0, lambda: ticks.append(window.comparing))
        wait(app, lambda: bool(ticks))
        assert ticks == [True]
        assert window.stack.currentIndex() == 0
    finally:
        release.set()
    wait(app, lambda: window.stack.currentIndex() == 1)


def test_start_menu_opens_above_full_height_button(app, window, monkeypatch):
    from PySide6.QtCore import QSize
    from PySide6.QtWidgets import QMenu, QMessageBox

    button = window.findChild(QToolButton, "footerLogo")
    menu = button.findChild(QMenu, "startMenu")
    assert menu.windowFlags() & Qt.WindowType.NoDropShadowWindowHint
    assert button.size() == button.iconSize() == QSize(64, 64)
    assert button.toolTip() == ""
    assert button.parentWidget().height() == 81
    assert (button.x(), button.y()) == (8, 9)
    assert button.parentWidget().height() - button.y() - button.height() == 8
    for name in ("mode_pointer", "mode_hand", "fitPlans"):
        tool = window.findChild(QToolButton, name)
        assert tool.size() == QSize(48, 48)
        assert tool.y() == 17

    calls = []
    monkeypatch.setattr(QMessageBox, "about", lambda *args: calls.append(args[1]))
    click(button)
    assert menu.isVisible()
    assert 0 < menu.mask().boundingRect().height() < menu.height()
    assert menu.y() + menu.mask().boundingRect().height() == window.mapToGlobal(
        QPoint(0, window.height() - 80)
    ).y()
    wait(app, lambda: menu.isVisible() and menu.mask().isEmpty())
    assert menu.pos().x() == window.mapToGlobal(QPoint(8, 0)).x()
    assert menu.geometry().bottom() + 1 == window.mapToGlobal(QPoint(0, window.height() - 80)).y()
    actions = menu.actions()
    assert [action.text() for action in actions] == [
        "Neuer Vergleich", "Einstellungen", "Über PlanCheck", "Beenden",
    ]
    QTest.keyClick(menu, Qt.Key.Key_Escape)
    assert not menu.isVisible()
    click(button)
    wait(app, lambda: menu.isVisible() and menu.mask().isEmpty())
    opened_at = menu.y()
    button_position = menu.mapFromGlobal(button.mapToGlobal(button.rect().center()))
    QTest.mouseClick(menu, Qt.MouseButton.LeftButton, pos=button_position)
    assert menu.isVisible()
    wait(app, lambda: not menu.mask().isEmpty())
    assert menu.y() > opened_at
    wait(app, lambda: not menu.isVisible())
    click(button)
    wait(app, lambda: menu.isVisible() and menu.mask().isEmpty())
    QTest.mouseClick(menu, Qt.MouseButton.LeftButton, pos=menu.actionGeometry(actions[2]).center())
    assert calls == ["Über PlanCheck"]
    assert not menu.isVisible()
    # Simulate Qt retaining the last action after a modal dialog closes.
    menu.setActiveAction(actions[2])
    click(button)
    assert menu.activeAction() is None
    wait(app, lambda: menu.isVisible() and menu.mask().isEmpty())
    assert menu.activeAction() is None
    QTest.mouseMove(menu, menu.actionGeometry(actions[1]).center())
    assert menu.activeAction() == actions[1]
    QTest.keyClick(menu, Qt.Key.Key_Escape)
    assert not menu.isVisible()


def test_footer_tools_stay_together_and_divider_gains_space(app, window):
    pointer, hand, fit = [
        window.findChild(QToolButton, name)
        for name in ("mode_pointer", "mode_hand", "fitPlans")
    ]
    from PySide6.QtWidgets import QLabel

    start = window.findChild(QToolButton, "footerLogo")
    divider = window.footer_divider
    linked = window.findChild(QLabel, "syncLink")

    def gaps():
        return tuple(
            right.x() - left.geometry().right() - 1
            for left, right in ((start, pointer), (pointer, hand), (hand, fit), (fit, divider),
                                (divider, window.display_controls), (window.display, window.sync_divider),
                                (window.sync_divider, linked))
        )

    window.resize(880, 580)
    app.processEvents()
    compact = gaps()
    window.resize(1680, 895)
    app.processEvents()
    wide = gaps()
    assert wide[1:3] == compact[1:3] == (10, 10)
    assert wide[0] == wide[3]
    assert compact[0] == compact[3]
    assert len(set(wide[3:])) == len(set(compact[3:])) == 1
    assert wide[3] > compact[3] + 20
    assert window.sync.x() > linked.geometry().right()
    assert window.save_button.mapTo(window, window.save_button.rect().topRight()).x() < window.width()


def test_layer_controls_change_preview_comparison_and_export(app, window, tmp_path):
    import pikepdf
    from PySide6.QtWidgets import QFrame, QLabel
    from pypdfium2 import PdfDocument
    from plancheck.extract import _pdfium_lock
    from plancheck.gui.backend import inspect_plan
    from plancheck.gui.widgets import Check

    def create(path, x):
        with pikepdf.Pdf.new() as pdf:
            page = pdf.add_blank_page(page_size=(200, 160))
            walls = pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.OCG, Name=pikepdf.String("Wände")))
            pdf.Root.OCProperties = pikepdf.Dictionary(
                OCGs=pikepdf.Array([walls]), D=pikepdf.Dictionary(Order=pikepdf.Array([walls])),
            )
            page.Resources = pikepdf.Dictionary(Properties=pikepdf.Dictionary(W=walls))
            page.Contents = pdf.make_stream(
                f"/OC /W BDC {x} 20 40 50 re f EMC 125 125 20 20 re f".encode()
            )
            pdf.save(path)

    before, after = tmp_path / "before.pdf", tmp_path / "after.pdf"
    create(before, 20)
    create(after, 40)
    original = before.read_bytes(), after.read_bytes()
    for index, path in enumerate((before, after)):
        window.set_file(index, path)
    wait(app, lambda: all(window.plans) and all(view.canvas.image is not None for view in window.previews))
    assert [label.text() for label in window.layers.body.findChildren(QLabel)] == [
        "Wände", "Ohne Ebenenzuordnung",
    ]
    canvases = [view.canvas for view in window.previews]

    def pixel(path, x, y):
        with _pdfium_lock, PdfDocument(path) as pdf:
            bitmap = pdf[0].render()
            try:
                return bitmap.to_pil().getpixel((x, y))[:3]
            finally:
                bitmap.close()

    def select_layer(index):
        row = window.findChild(QFrame, f"layerRow_{index}")
        click(row.findChild(QLabel))

    select_layer(0)
    wait(app, lambda: all(canvas.path not in (before, after) for canvas in canvases))
    assert window.highlighted_layers == {"Wände"}
    assert pixel(canvases[0].path, 30, 120) == pixel(canvases[1].path, 50, 120) == (230, 0, 0)
    assert pixel(canvases[0].path, 130, 25) == (0, 0, 0)
    highlighted = tuple(canvas.path for canvas in canvases)

    select_layer(1)
    wait(app, lambda: all(canvas.path not in highlighted for canvas in canvases))
    assert window.highlighted_layers == {None}
    assert pixel(canvases[0].path, 30, 120) == (0, 0, 0)
    assert pixel(canvases[1].path, 130, 25) == (230, 0, 0)

    select_layer(1)
    assert not window.highlighted_layers
    assert [canvas.path for canvas in canvases] == [before, after]
    click(window.findChild(QToolButton, "layerDelete_0"))
    assert not window.findChild(Check, "layerCompare_0").isChecked()
    locked_eye = window.findChild(QToolButton, "layerEye_0")
    assert not locked_eye.isEnabled()
    from PySide6.QtGui import QIcon
    from plancheck.gui import theme
    disabled = locked_eye.icon().pixmap(22, 22, QIcon.Mode.Disabled).toImage()
    assert disabled == theme.icon("eye-off", theme.DISABLED_CONTROL, 22).pixmap(22, 22).toImage()
    locked_eye.click()
    for expected in (False, True):
        click(window.layer_master_eye)
        assert window._layer_eye_values() == [expected, expected]
        assert not locked_eye.isEnabled()
        assert all(window.layer_visibility[i][plan.layers[0].key] is False
                   for i, plan in enumerate(window.plans))
    wait(app, lambda: not window.pending_layers)
    assert all(not inspect_plan(canvas.path).layers[0].visible for canvas in canvases)
    assert pixel(canvases[0].path, 30, 120) == pixel(canvases[1].path, 50, 120) == (255, 255, 255)
    click(window.findChild(QToolButton, "layerDelete_0"))
    assert window.findChild(Check, "layerCompare_0").isChecked()
    wait(app, lambda: [canvas.path for canvas in canvases] == [before, after])
    assert window.findChild(QToolButton, "layerEye_0") is locked_eye
    assert locked_eye.isEnabled()
    assert locked_eye.toolTip().endswith("ausblenden")

    # The same layer can have different visibility in the two plans.
    window._set_layer_previews([(1, window.plans[1].layers[0])], False)
    wait(app, lambda: not window.pending_layers)
    click(window.findChild(QToolButton, "layerDelete_0"))
    click(window.layer_master_eye)
    click(window.layer_master_eye)
    click(window.findChild(QToolButton, "layerDelete_0"))
    wait(app, lambda: not window.pending_layers)
    assert [inspect_plan(canvas.path).layers[0].visible for canvas in canvases] == [True, False]
    click(window.findChild(QToolButton, "layerEye_0"))
    wait(app, lambda: [canvas.path for canvas in canvases] == [before, after])
    click(window.findChild(QToolButton, "layerEye_0"))
    wait(app, lambda: all(canvas.path != source and canvas.image is not None
                          for canvas, source in zip(canvases, (before, after))))
    assert all(not inspect_plan(canvas.path).layers[0].visible for canvas in canvases)

    click(window.findChild(Check, "layerCompare_0"))
    assert not window.findChild(Check, "layerCompare_0").isChecked()
    window.start_comparison()
    wait(app, lambda: window.result_file is not None)
    assert window.report.marked_changes == window.report.uncertain_changes == 0
    assert [layer.name for layer in inspect_plan(window.result_file).layers] == ["Wände", "Ohne Ebenenzuordnung"]
    assert len(analyze_pdf(window.result_file).pages[0].elements) == 2

    click(window.findChild(QToolButton, "backToComparison"))
    assert window.stack.currentIndex() == 0
    assert not window.findChild(Check, "layerCompare_0").isChecked()
    assert all(not inspect_plan(canvas.path).layers[0].visible for canvas in canvases)
    click(window.findChild(QToolButton, "layerDelete_0"))
    assert all(window.layer_removed)
    assert not window.findChild(Check, "layerCompare_0").isEnabled()
    click(window.findChild(QToolButton, "layerDelete_0"))
    assert window.findChild(Check, "layerCompare_0").isEnabled()
    assert all(not inspect_plan(canvas.path).layers[0].visible for canvas in canvases)
    click(window.findChild(QToolButton, "layerDelete_0"))
    window.start_comparison()
    wait(app, lambda: window.result_file is not None)
    assert window.report.marked_changes == window.report.uncertain_changes == 0
    assert [layer.name for layer in inspect_plan(window.result_file).layers] == ["Ohne Ebenenzuordnung"]
    assert len(analyze_pdf(window.result_file).pages[0].elements) == 1

    window.back()
    click(window.findChild(QToolButton, "layerDelete_1"))
    assert not window.layer_master_eye.isEnabled()
    window.start_comparison()
    wait(app, lambda: window.result_file is not None)
    assert not inspect_plan(window.result_file).layers
    assert not analyze_pdf(window.result_file).pages[0].elements
    assert (before.read_bytes(), after.read_bytes()) == original


@pytest.mark.parametrize("stored, expected", [
    (None, "#FFC000"), ("#b69200", "#FFC000"), ("#AA2680", "#AA2680"),
])
def test_old_color_default_migrates_once(app, tmp_path, stored, expected):
    from dataclasses import replace

    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    if stored is not None:
        settings.setValue("colors/old", stored)
    settings.setValue("colors/new", "#1055DD")

    prefs = load_preferences(settings)
    assert (prefs.old_color, prefs.new_color) == (expected, "#1055DD")
    if stored is not None:
        assert settings.value("colors/old") == expected

    store_preferences(settings, replace(prefs, old_color="#B69200"))
    assert load_preferences(settings).old_color == "#B69200"


def test_layer_master_eye_tracks_and_toggles_both_plans(app, window):
    from plancheck.gui import theme

    button = window.findChild(QToolButton, "layerMasterEye")
    assert not button.isEnabled()
    before, after = (PAIR / f"form-instanz-{revision}.pdf" for revision in ("alt", "neu"))
    for index, source in enumerate((before, after)):
        window.set_file(index, source)
    wait(app, lambda: all(window.plans) and all(view.canvas.image is not None for view in window.previews))

    def assert_icon(symbol):
        size = button.iconSize()
        expected = theme.icon(symbol, theme.LAYER_MASTER_RED).pixmap(size).toImage()
        assert button.icon().pixmap(size).toImage() == expected

    assert_icon("eye")
    click(window.findChild(QToolButton, "layerEye_0"))
    assert_icon("eye-off")
    click(button)
    assert_icon("eye")
    click(button)
    assert_icon("eye-off")
    assert all(list(choices.values()) == [False] for choices in window.layer_visibility)
    wait(app, lambda: all(
        view.canvas.path not in (before, after) and view.canvas.image is not None
        for view in window.previews
    ))
    click(button)
    assert_icon("eye")
    assert window.layer_visibility == [{}, {}]


@pytest.mark.parametrize("mode, expected", [("black", (54, 54, 54)), ("gray", (190, 190, 190)), ("grayscale", (54, 54, 54))])
def test_plan_color_setting_updates_both_loaded_previews(app, window, tmp_path, monkeypatch, mode, expected):
    from dataclasses import replace
    from types import SimpleNamespace

    import pikepdf
    from PySide6.QtWidgets import QDialog

    path = tmp_path / "farbige-flaeche.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(200, 160))
        page.Contents = pdf.make_stream(b"1 0 0 rg 0 0 200 160 re f")
        pdf.save(path)
    original = path.read_bytes()
    for index in (0, 1):
        window.set_file(index, path)
    canvases = [preview.canvas for preview in window.previews]
    wait(app, lambda: all(canvas.image is not None for canvas in canvases))
    assert all(canvas.image.pixelColor(30, 30).getRgb()[:3] == (255, 0, 0) for canvas in canvases)

    preferences = replace(window.prefs, plan_mode=mode)
    monkeypatch.setattr("plancheck.gui.app.SettingsDialog", lambda *_: SimpleNamespace(
        exec=lambda: QDialog.DialogCode.Accepted, preferences=lambda: preferences,
    ))
    window.configure()
    wait(app, lambda: all(canvas.path != path and canvas.image is not None for canvas in canvases))
    assert all(canvas.image.pixelColor(30, 30).getRgb()[:3] == expected for canvas in canvases)
    assert path.read_bytes() == original


def test_opening_two_plans_shows_previews_before_background_analysis(app, window, tmp_path, monkeypatch):
    import pikepdf

    def unexpected_frame_scan(*_args):
        raise AssertionError("Opening the source preview should not scan plan frames")

    monkeypatch.setattr("plancheck.plan_frame.source_frames", unexpected_frame_scan)
    canvases = [preview.canvas for preview in window.previews]
    prepared = []

    def prepare(index):
        assert all(canvas.image is not None and canvas.is_sharp() for canvas in canvases)
        prepared.append(index)

    monkeypatch.setattr(window, "_prepare_plan_selection", prepare)
    for index in range(2):
        source = tmp_path / f"opening-{index}.pdf"
        with pikepdf.Pdf.new() as pdf:
            page = pdf.add_blank_page(page_size=(100, 100))
            page.Contents = pdf.make_stream(b"1 w 10 50 m 90 50 l S")
            pdf.save(source)
        window.set_file(index, source)

    wait(app, lambda: len(prepared) >= 2)
    assert prepared[:2] == [0, 1]


def test_opening_plan_prepares_selection_and_early_click_reuses_it(app, window, tmp_path, monkeypatch):
    from threading import Event

    import pikepdf
    from plancheck.gui import picking

    source = tmp_path / "preload.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        page.Contents = pdf.make_stream(b"1 w 10 50 m 90 50 l S")
        pdf.save(source)

    entered, finish = Event(), Event()
    starts = []
    original = picking._group_selections

    def track(*args):
        starts.append(args[:2])
        return original(*args)

    def prepare(*args):
        entered.set()
        if not finish.wait(5):
            raise TimeoutError("Test did not release selection preparation")
        return picking.prepare_selection(*args)

    monkeypatch.setattr(picking, "_group_selections", track)
    monkeypatch.setattr("plancheck.gui.app.prepare_selection", prepare)
    before = original.cache_info().misses
    window.set_file(0, source)
    canvas = window.previews[0].canvas
    try:
        wait(app, lambda: entered.is_set() and canvas.image is not None, timeout=4)
        window._pick_plan_element(0, (.5, .5), .2)
        assert not starts
        assert canvas.selected is None
    finally:
        finish.set()

    wait(app, lambda: canvas.selected == (0,))
    assert starts == [(source, 0), (source, 0)]
    assert original.cache_info().misses == before + 1


@pytest.mark.parametrize("switch", ["none", "page", "pdf"])
def test_early_pick_reserves_preparation_and_discards_stale_result(app, window, tmp_path, monkeypatch, switch):
    from threading import Event

    import pikepdf

    source, replacement = (tmp_path / name for name in ("early.pdf", "replacement.pdf"))
    for path in (source, replacement):
        with pikepdf.Pdf.new() as pdf:
            for _ in range(2):
                page = pdf.add_blank_page(page_size=(100, 100))
                page.Contents = pdf.make_stream(b"1 w 10 50 m 90 50 l S")
            pdf.save(path)

    entered, finish = Event(), Event()
    preloads = []

    def pick(*_args):
        entered.set()
        if not finish.wait(5):
            raise TimeoutError("Test did not release first click")
        return (0,), None

    monkeypatch.setattr("plancheck.gui.app.pick_element", pick)
    monkeypatch.setattr("plancheck.gui.app.prepare_selection", lambda *args: preloads.append(args))
    window.set_file(0, source)
    canvas = window.previews[0].canvas
    wait(app, lambda: canvas.image is not None)
    window.plan_preload_timer.stop()
    window._pick_plan_element(0, (.5, .5), .2)
    try:
        wait(app, entered.is_set)
        window._prepare_plan_selection(0)
        assert not preloads
        canvas.set_view(2., QPointF(.6, .4))
        assert canvas.zoom == 2. and canvas.center == QPointF(.6, .4)
        assert canvas.grab().toImage().width() > 0
        if switch == "page":
            canvas.set_view(1., QPointF(.5, .5), 1)
            canvas.set_view(1., QPointF(.5, .5), 0)
        elif switch == "pdf":
            window.set_file(0, replacement)
    finally:
        finish.set()

    wait(app, lambda: (source, 0) not in window.selection_preparing)
    assert canvas.selected == ((0,) if switch == "none" else None)


def test_pointer_selects_only_clicked_element_and_indicates_layer(app, window, tmp_path):
    import pikepdf
    from plancheck.gui import theme

    source = tmp_path / "auswahl.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(200, 160))
        groups = [
            pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.OCG, Name=pikepdf.String(name)))
            for name in ("Wände", "Texte")
        ]
        pdf.Root.OCProperties = pikepdf.Dictionary(OCGs=pikepdf.Array(groups), D=pikepdf.Dictionary())
        font = pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.Font, Subtype=pikepdf.Name.Type1,
                                                   BaseFont=pikepdf.Name.Helvetica))
        page.Resources = pikepdf.Dictionary(
            Properties=pikepdf.Dictionary(W=groups[0], T=groups[1]),
            Font=pikepdf.Dictionary(F=font),
        )
        page.Contents = pdf.make_stream(
            b"/OC /W BDC 3 w 20 40 m 80 40 l S 20 60 m 80 60 l S EMC "
            b"/OC /T BDC BT /F 20 Tf 100 100 Td (Text) Tj ET EMC"
        )
        pdf.save(source)
    window.set_file(0, source)
    canvas = window.previews[0].canvas
    wait(app, lambda: canvas.image is not None)
    original = canvas.image

    def click_at(x, y):
        rect = canvas._rect()
        pos = QPoint(round(rect.x() + x * rect.width() / 200),
                     round(rect.y() + (160 - y) * rect.height() / 160))
        QTest.mouseClick(canvas, Qt.MouseButton.LeftButton, pos=pos)

    def color_at(x, y):
        left, top, width, height = canvas.image_region
        return canvas.image.pixelColor(
            int((x - left) * canvas.image.width() / width),
            int((160 - y - top) * canvas.image.height() / height),
        ).getRgb()[:3]

    click_at(40, 40)
    wait(app, lambda: canvas.selected == (0,) and canvas.image is not None and canvas.image != original)
    assert window.element_selection[3] == "Wände"
    assert color_at(40, 40) == (230, 0, 0)
    assert color_at(40, 60) == (0, 0, 0)
    # First paint and picking can finish before the independent layer inspection.
    wait(app, lambda: window.findChild(QToolButton, "layerEye_1") is not None)
    eye = window.findChild(QToolButton, "layerEye_1")
    assert eye.icon().pixmap(eye.iconSize()).toImage() == theme.icon(
        "eye-mixed", theme.LAYER_MASTER_RED, 22,
    ).pixmap(eye.iconSize()).toImage()

    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QPushButton

    def change_mark():
        dialog = app.activeModalWidget()
        buttons = [dialog.findChild(QPushButton, key) for key in ("new_color", "old_color", "mark_color")]
        assert buttons[2].text() == "#E60000"
        assert len({b.size().width() for b in buttons}) == 1
        assert [b.y() - a.y() - a.height() for a, b in zip(buttons, buttons[1:])] == [8, 8]
        dialog.colors["mark_color"] = "#0066CC"
        dialog.accept()

    QTimer.singleShot(0, change_mark)
    window.configure()
    assert load_preferences(window.settings).mark_color == "#0066CC"
    assert all(view.canvas.mark_color == "#0066CC" for view in window.previews)
    wait(app, lambda: canvas.image is not None and color_at(40, 40) == (0, 102, 204))
    assert color_at(40, 60) == (0, 0, 0)

    click_at(110, 108)
    wait(app, lambda: canvas.selected == (2,) and canvas.image is not None and color_at(40, 40) == (0, 0, 0))
    assert window.element_selection[3] == "Texte"
    click_at(175, 140)
    wait(app, lambda: canvas.selected is None)
    assert window.element_selection is None

@pytest.mark.parametrize(("length", "second", "short_length"), [(.2, 6, .2), (5, 8, .2), (5, 8, 1)])
def test_pointer_highlights_entire_patterned_line(app, window, tmp_path, length, second, short_length):
    import pikepdf
    from plancheck.gui.picking import LineSelection, pick_element

    source = tmp_path / "achse.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(200, 160))
        parts = ["1 J .5 w 168 65 m 168 105 l S"]
        for i in range(9):
            x = 20 + i * 12
            parts.extend((f"{x} 85 m {x + length} 85 l S",
                          f"{x + second} 85 m {x + second + short_length} 85 l S"))
        page.Contents = pdf.make_stream("\n".join(parts).encode())
        pdf.save(source)
    window.set_file(0, source)
    canvas = window.previews[0].canvas
    wait(app, lambda: canvas.image is not None)
    original = canvas.image
    rect = canvas._rect()
    pos = QPoint(round(rect.x() + (20 + second) * rect.width() / 200),
                 round(rect.y() + 75 * rect.height() / 160))
    QTest.mouseClick(canvas, Qt.MouseButton.LeftButton, pos=pos)
    wait(app, lambda: isinstance(canvas.selected, LineSelection) and canvas.image is not None and canvas.image != original)
    assert len(canvas.selected.segments) == 18
    first, _ = pick_element(source, 0, ((20 + length / 2) / 200, 75 / 160), .2)
    assert first == canvas.selected
    colors = canvas.image
    left, top, width, height = canvas.image_region

    def color_at(x, y):
        return colors.pixelColor(round((x - left) * colors.width() / width),
                                 round((160 - y - top) * colors.height() / height))

    for x in (20, 116):
        assert color_at(x, 85).red() > 200 and color_at(x, 85).green() < 30
    # The thin crossing line can cover only a fraction of a pixel at this pane width.
    crossing = [color_at(x, 85) for x in (167, 168, 169)]
    assert all(color.red() == color.green() == color.blue() for color in crossing)
    assert min(color.red() for color in crossing) < 240
    assert color_at(30, 85).red() > 230 and color_at(30, 85).green() > 230


def test_geometric_dimension_picks_joined_rotated_row_and_keeps_unowned_ink(app, tmp_path):
    import pikepdf

    from plancheck import compare_pdfs
    from plancheck.compare import ComparisonOptions
    from plancheck.gui.picking import NativeDimensionInkSelection, pick_element

    paths = []
    for shift in (0, 7):
        path = tmp_path / f"rotated-{shift}.pdf"
        with pikepdf.Pdf.new() as pdf:
            page = pdf.add_blank_page(page_size=(160, 160))
            page.Resources = pikepdf.Dictionary(Font=pikepdf.Dictionary(
                F1=pikepdf.Dictionary(Type=pikepdf.Name.Font, Subtype=pikepdf.Name.Type1,
                                      BaseFont=pikepdf.Name.Helvetica),
            ))
            content = [f".8 .6 -.6 .8 65 0 cm q 1 0 0 1 0 {shift} cm"]
            content.append(".5 w 20 60 m 65 60 l 120 62 m 130 62 l S .45 w 65 60 m 95 60 l S")
            for x in (20, 42, 65, 95):
                content.append(f"{x} 54 m {x} 66 l S {x-2} 58 m {x+2} 62 l S")
            content.append("BT /F1 6 Tf 25 62 Td (2,20) Tj ET BT /F1 6 Tf 73 62 Td (3,00) Tj ET Q")
            content.append("36 24 m 36 105 l S 71 56 m 79 64 l S")
            page.Contents = pdf.make_stream(" ".join(content).encode())
            pdf.save(path)
        paths.append(path)

    def coordinates(x, y):
        return ((.8*x-.6*y+65)/160, 1-(.6*x+.8*y)/160)

    first, _ = pick_element(paths[0], 0, coordinates(50, 60), .35)
    second, _ = pick_element(paths[0], 0, coordinates(85, 60), .35)
    assert isinstance(first, NativeDimensionInkSelection)
    assert first == second
    other, _ = pick_element(paths[0], 0, coordinates(125, 62), .35)
    assert other != first
    crossing, _ = pick_element(paths[0], 0, coordinates(78, 63), .35)
    assert crossing != first
    page, = compare_pdfs(*paths, ComparisonOptions(exclude=set(), experimental_dimensions=True)).pages
    dimensions = [change for change in page.changes if change.after_id is not None
                  and page.after_elements[change.after_id].kind == "dimension"]
    dimension, = dimensions
    assert dimension.category == "unchanged"
    assert page.after_elements[dimension.after_id].properties["measurements"] == ("2.20", None, "3.00")
    page, = compare_pdfs(*paths, ComparisonOptions(experimental_dimensions=True)).pages
    assert all(item.kind != "dimension" for item in page.after_elements)
    assert any(item.object_paths == (crossing,) for item in page.after_elements)


def test_tile_cache_budget_uses_allocated_bytes_and_keeps_visible_tiles(app):
    from PySide6.QtGui import QImage
    from plancheck.gui.preview_tiles import TileCache

    image = QImage(21, 12, QImage.Format.Format_RGB888)
    size = image.sizeInBytes()
    cache = TileCache(size * 2)
    cache.put("visible", image)
    cache.put("old", image)
    cache.put("new", image, {"visible"})
    assert cache.bytes_used == size * 2
    assert "visible" in cache and "old" not in cache and "new" in cache
    cache.put("prefetch", image, {"visible", "new"})
    assert "prefetch" not in cache and cache.bytes_used <= cache.budget


def test_preview_reuses_tiles_when_returning_and_rejects_old_layer_state(app, window, tmp_path, monkeypatch):
    import pikepdf
    from plancheck.gui import preview

    source = tmp_path / "large.pdf"
    with pikepdf.Pdf.new() as pdf:
        for color in ("1 0 0", "0 1 0"):
            page = pdf.add_blank_page(page_size=(2200, 1700))
            page.Contents = pdf.make_stream(f"{color} rg 0 0 2200 1700 re f".encode())
        pdf.save(source)

    calls = []
    baseline = preview.render_tiles

    def trace(*args, **kwargs):
        calls.extend((args[1], box) for box in args[3])
        return baseline(*args, **kwargs)

    monkeypatch.setattr(preview, "render_tiles", trace)
    canvas = window.previews[0].canvas
    size = PageSize(2200, 1700, 1)
    canvas.set_document(source, (size, size))
    wait(app, lambda: canvas.image is not None)
    canvas.set_view(5, QPointF(.28, .5))
    wait(app, lambda: canvas.is_sharp() and not canvas.rendering and not canvas.timer.isActive())
    assert calls
    canvas.set_view(5, QPointF(.73, .5))
    assert canvas.grab().toImage().pixelColor(canvas.width()//2, canvas.height()//2).red() == 255
    wait(app, lambda: canvas.is_sharp() and not canvas.rendering and not canvas.timer.isActive())
    before = len(calls)
    canvas.set_view(5, QPointF(.28, .5))
    assert canvas.is_sharp()
    wait(app, lambda: not canvas.rendering and not canvas.timer.isActive())
    assert len(calls) == before

    canvas.set_view(5, QPointF(.28, .5), 1)
    assert canvas.image is None
    wait(app, lambda: canvas.image is not None)
    assert canvas.image.pixelColor(20, 20).green() == 255
    canvas.set_document(source, (size, size), preserve=True, grayscale=True)
    assert canvas.image is None
    wait(app, lambda: canvas.image is not None)
    color = canvas.image.pixelColor(20, 20)
    assert color.red() == color.green() == color.blue()


def test_preview_keeps_sharp_frame_until_new_selection_is_ready(app, window, tmp_path, monkeypatch):
    from threading import Event

    import pikepdf
    from plancheck.gui import preview
    from plancheck.gui.picking import LineSelection

    source = tmp_path / "selection-switch.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(2200, 1700))
        page.Contents = pdf.make_stream(b"0.3 w 850 800 m 1350 800 l 850 900 m 1350 900 l S")
        pdf.save(source)

    first = LineSelection((((850, 800), (1350, 800)),))
    second = LineSelection((((850, 900), (1350, 900)),))
    entered, finish = Event(), Event()
    render_tiles = preview.render_tiles

    def delay_new_selection(*args, **kwargs):
        if kwargs["selected"] == second:
            entered.set()
            if not finish.wait(5):
                raise TimeoutError("Test did not release tile rendering")
        return render_tiles(*args, **kwargs)

    monkeypatch.setattr(preview, "render_tiles", delay_new_selection)
    canvas = window.previews[0].canvas
    canvas.set_document(source, (PageSize(2200, 1700, 1),))
    canvas.set_view(6, QPointF(.5, .5))
    wait(app, canvas.is_sharp)
    canvas.select_object(first)
    wait(app, canvas.is_sharp)
    previous_frame = canvas.grab().toImage()

    canvas.select_object(second)
    try:
        wait(app, entered.is_set)
        assert canvas.image is not None
        assert not canvas.is_sharp()
        assert canvas.grab().toImage() == previous_frame
    finally:
        finish.set()

    wait(app, canvas.is_sharp)
    assert canvas.grab().toImage() != previous_frame


def test_preview_drops_completed_tiles_for_replaced_pdf(app, window):
    from PySide6.QtGui import QImage

    class DeferredJobs:
        def __init__(self):
            self.callbacks = []

        def start(self, function, callback, priority=0):
            self.callbacks.append(callback)

    canvas = window.previews[0].canvas
    canvas.jobs = DeferredJobs()
    size = PageSize(2000, 1500, 1)
    image = QImage(960, 720, QImage.Format.Format_RGB888)
    image.fill(Qt.GlobalColor.red)
    canvas.set_document("before.pdf", (size,))
    app.processEvents()
    canvas.jobs.callbacks.pop(0)(image, None)
    canvas.set_view(6, QPointF(.5, .5))
    canvas.timer.stop()
    canvas._render()
    stale = canvas.jobs.callbacks.pop(0)
    canvas.set_document("after.pdf", (size,), preserve=True)
    stale((image,), None)
    assert canvas.image is None and not canvas.tile_cache.bytes_used
    app.processEvents()
    fresh = QImage(960, 720, QImage.Format.Format_RGB888)
    fresh.fill(Qt.GlobalColor.green)
    canvas.jobs.callbacks.pop(0)(fresh, None)
    assert canvas.image.pixelColor(20, 20) == fresh.pixelColor(20, 20)
    canvas.timer.stop()


@pytest.mark.parametrize("scale", [1., 1.5, 2**.5])
def test_preview_tiles_share_pdfium_pixel_grid_at_seam(tmp_path, scale):
    from math import ceil
    import pikepdf
    from plancheck.gui.backend import render_tiles

    source = tmp_path / "rotated.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(403.5, 905.5))
        page.Rotate = 90
        page.Contents = pdf.make_stream(b"0.22 0.42 0.66 rg 0 0 401 902 re f 3 w 1 0 0 RG 0 700 m 400 400 l S")
        pdf.save(source)

    size = PageSize(905.5, 403.5, 1)
    width, height = ceil(size.width*scale), ceil(size.height*scale)
    full, = render_tiles(source, 0, size, [(0, 0, width, height)], scale)
    left, = render_tiles(source, 0, size, [(0, 0, 643, height)], scale)
    right, = render_tiles(source, 0, size, [(637, 0, width, height)], scale)
    assert (left.width(), right.width()) == (643, width-637)
    for tile, offset in ((left, 0), (right, 637)):
        for x in range(638, 642):
            for y in range(height):
                expected = full.pixelColor(x, y).getRgb()
                actual = tile.pixelColor(x-offset, y).getRgb()
                # Bitmap-local antialiasing can round a line edge differently.
                assert max(abs(a-b) for a, b in zip(actual, expected)) <= 3


def test_confirmed_hit_during_preparation(app, window, tmp_path):
    import pikepdf

    source = tmp_path / "interactive.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        page.Contents = pdf.make_stream(b"1 w 10 50 m 90 50 l S")
        pdf.save(source)
    window.set_file(0, source)
    canvas = window.previews[0].canvas
    wait(app, lambda: window.plans[0] and canvas.is_sharp())
    canvas.hand = False
    window._pick_plan_element(0, (.5, .5), .2)
    wait(app, lambda: canvas.selected is not None and canvas.is_sharp())
    key = canvas.path, canvas.index
    window.selection_preparing[key] = None
    try:
        started = window.analysis.started
        canvas.invalidate(immediate=True)
        paint_revision = canvas.selection_revision
        window._pick_plan_element(0, (.5, .5), .2)
        assert window._repeat_count == 1
        assert window.analysis.started == started
        assert canvas.selection_revision == paint_revision
        assert window.selection_preparing[key] is None
        window._pick_plan_element(0, (.5, .5), .3)
        assert callable(window.selection_preparing[key])
        window.layer_preview_revision[0] += 1
        window._pick_plan_element(0, (.5, .5), .2)
        assert window._repeat_count == 1
    finally:
        window.selection_preparing.pop(key)


def test_footer_tools_fade_like_start_button(app, window):
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QEnterEvent

    app.processEvents()
    start = window.findChild(QToolButton, "footerLogo")
    for name in ("mode_pointer", "mode_hand", "fitPlans"):
        tool = window.findChild(QToolButton, name)
        checked = tool.isChecked()
        app.sendEvent(tool, QEvent(QEvent.Type.Leave))
        tool.hover.setCurrentTime(tool.hover.duration())
        original = tool.grab().toImage()
        center = QPointF(tool.rect().center())
        app.sendEvent(tool, QEnterEvent(center, tool.mapTo(window, center), tool.mapToGlobal(center)))
        app.processEvents()
        assert tool.hover.duration() == start.fade.duration()
        assert tool.hover.easingCurve() == start.fade.easingCurve()
        tool.hover.setCurrentTime(tool.hover.duration())
        assert tool.hover.currentValue() == pytest.approx(0.6)
        assert tool.grab().toImage() != original
        app.sendEvent(tool, QEvent(QEvent.Type.Leave))
        app.processEvents()
        tool.hover.setCurrentTime(tool.hover.duration())
        assert tool.hover.currentValue() == 1.
        assert tool.grab().toImage() == original
        assert tool.isChecked() == checked


def test_display_second_click_slides_down(app, window):
    field = window.display
    popup = field.display_popup
    for target in (popup, field, popup.join):
        click(field)
        wait(app, popup.isVisible)
        popup.slide.setCurrentTime(125)
        halfway = popup.choices.y()
        field_top = field.mapToGlobal(QPoint()).y()
        assert popup.y() + popup.mask().boundingRect().bottom() + 1 == field_top + popup.join.overlap
        wait(app, lambda: popup.mask().isEmpty())
        top = popup.choices.y()
        assert top < halfway
        pos = (popup.mapFromGlobal(field.mapToGlobal(field.rect().center()))
               if target is popup else target.rect().center())
        QTest.mouseClick(target, Qt.MouseButton.LeftButton, pos=pos)
        popup.slide.setCurrentTime(125)
        assert popup.isVisible() and popup.choices.y() > top
        for time in (100, 50, 10, 1):
            popup.slide.setCurrentTime(time)
            assert popup.y() + popup.mask().boundingRect().bottom() + 1 == field_top + popup.join.overlap
            assert popup.join.mapToGlobal(QPoint()).y() == field_top - popup.join.shadow_depth
            assert popup.mask().contains(popup.join.geometry().bottomLeft())
            assert popup.mask().contains(popup.join.geometry().bottomRight())
        wait(app, lambda: not popup.isVisible())
        assert field.currentIndex() == 0 and popup.mask().isEmpty()


def test_pdf_fields_darken_background_on_hover(app, window):
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QEnterEvent

    app.processEvents()
    start = window.findChild(QToolButton, "footerLogo")
    window.fields[1].set_path(PAIR / "aenderungen-neu.pdf")
    for field in window.fields:
        panel = field.panel
        before = panel.grab().toImage()
        center = QPointF(panel.rect().center())
        app.sendEvent(panel, QEnterEvent(center, panel.mapTo(window, center), panel.mapToGlobal(center)))
        assert panel.shade.duration() == start.fade.duration()
        assert panel.shade.easingCurve() == start.fade.easingCurve()
        panel.shade.setCurrentTime(panel.shade.duration())
        after = panel.grab().toImage()
        point = QPoint(before.width() // 2, 5)
        assert after.pixelColor(point).red() == pytest.approx(before.pixelColor(point).red() * 0.85, abs=1)
        color = after.pixelColor(point)
        assert color.red() < color.green() < color.blue()
        assert panel.graphicsEffect() is None
        assert panel.isAncestorOf(field.text)
        app.sendEvent(panel, QEvent(QEvent.Type.Leave))
        panel.shade.setCurrentTime(0)
        assert panel.grab().toImage() == before


def test_swap_tracks_fields_without_waiting_for_events(app, window):
    app.processEvents()
    left, right = window.fields
    swap = window.swap_button
    for width in (1701, 880, 1440, 1441, 1100, 1900, 900):
        window.resize(width, 640)
        # Inspect the same layout pass, before queued callbacks can run.
        left_edge = left.panel.mapTo(window.filebar, QPoint(left.panel.width(), 0))
        right_edge = right.panel.mapTo(window.filebar, QPoint())
        assert swap.y() == left_edge.y() == right_edge.y()
        assert swap.x() - left_edge.x() == right_edge.x() - swap.x() - swap.width() > 0


def test_default_element_colors_match_palette(tmp_path):
    from plancheck.gui.settings import STANDARD_COLOR_ROWS

    settings = QSettings(str(tmp_path / "colors.ini"), QSettings.Format.IniFormat)
    prefs = load_preferences(settings)
    assert prefs.new_color == prefs.mark_color == STANDARD_COLOR_ROWS[2][3] == "#E60000"
    assert prefs.old_color == STANDARD_COLOR_ROWS[4][5] == "#FFC000"
    settings.setValue("colors/new", "#1055DD")
    assert load_preferences(settings).new_color == "#1055DD"


def test_zoom_limit_for_plans_and_result(window):
    for preview in (*window.previews, window.result):
        canvas = preview.canvas
        levels = [30, 40, 50, 60, 70, 80, 90, 100, 125, 150, 175, 200, 225, 250,
                  275, 300, 325, 350, 375, 400, 425, 450, 475, 500, 550, 600, 650,
                  700, 750, 800, 850, 900, 950, 1000, *range(1100, 2501, 100)]
        assert canvas.zoom == 1
        for direction, path in ((1, levels[8:]), (-1, levels[-2::-1]), (1, levels[1:8])):
            for value in path:
                canvas.step_zoom(direction)
                assert canvas.zoom == value / 100
                assert preview.zoom.text() == f"{value} %"
            if canvas.zoom in (.3, 25):
                canvas.step_zoom(direction, QPointF(20, 20))
                assert canvas.zoom == path[-1] / 100
        canvas.set_view(30, canvas.center)
        assert canvas.zoom == 25
        canvas.fit()
        assert canvas.zoom == 1


def test_resize_from_left_keeps_shell_flush(app, window):
    app.processEvents()
    layout = window.shell.layout()
    for page in (0, 1):
        window.stack.setCurrentIndex(page)
        for width in (1600, 950, 1241, 1079, 1440):
            window.setGeometry(1800 - width, 40, width, 720)
            assert window.shell.geometry() == window.rect()
            for i in range(layout.count()):
                item = layout.itemAt(i).widget()
                assert item.x() == 0 and item.width() == window.width()


def test_windows_resize_copy_flags(window, monkeypatch):
    from ctypes import addressof
    from ctypes.wintypes import MSG
    from plancheck.gui.resize_edges import WindowPos, handle_windows_resize

    data = WindowPos()
    msg = MSG()

    def send(code, edge=0):
        msg.message, msg.wParam, msg.lParam = code, edge, addressof(data)
        handle_windows_resize(window, addressof(msg))

    paints = []
    monkeypatch.setattr(window, "update", lambda: paints.append(window.size()))
    for edge in range(1, 9):
        send(0x0214, edge)
        window.resize(window.width() + int(edge not in (3, 6)),
                      window.height() + int(edge not in (1, 2)))
        assert len(paints) == edge and paints[-1] == window.size()
        for flags in (0x04, 0x05, 0x06):
            data.flags = flags
            send(0x0046)
            expected = flags if flags == 5 else flags | 0x100
            assert data.flags == expected
        send(0x0232)
        assert not window._interactive_resize


def test_hover_tooltips_suppressed_globally(app, window):
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QHelpEvent
    from PySide6.QtWidgets import QDialog, QToolTip

    dialog = QDialog(window)
    button = QToolButton(dialog)
    button.setToolTip("Hinweis")
    button.setAccessibleName("Bedienfeld")
    dialog.show()
    try:
        for target in (window.swap_button, button):
            assert target.toolTip()
            point = target.rect().center()
            app.sendEvent(target, QHelpEvent(QEvent.Type.ToolTip, point, target.mapToGlobal(point)))
            assert not QToolTip.isVisible()
        assert button.accessibleName() == "Bedienfeld"
    finally:
        dialog.close()


def test_zoom_wheel_accumulates_partial_steps(window):
    from PySide6.QtGui import QWheelEvent

    canvas = window.result.canvas
    canvas.sizes = [PageSize(100, 100, 1)]
    for delta, expected in [(60, 1), (60, 1.25), (240, 1.75), (-480, .9), (120, 1)]:
        event = QWheelEvent(QPointF(), QPointF(), QPoint(), QPoint(0, delta),
                            Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
                            Qt.ScrollPhase.ScrollUpdate, False)
        canvas.wheelEvent(event)
        assert canvas.zoom == expected


@pytest.mark.parametrize("native", [False, True])
@pytest.mark.parametrize("unit", [1, 2])
def test_selection_without_white_contour_at_crossing(app, tmp_path, native, unit):
    import pikepdf
    from plancheck.gui.backend import render_tiles
    from plancheck.gui.picking import LineSelection, ObjectGroupSelection

    path = tmp_path / "crossing.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        page.obj.UserUnit = unit
        page.Contents = pdf.make_stream(
            b"0 g 0 0 100 100 re f 1 w 10 50 m 90 50 l S 2 w 50 10 m 50 90 l S "
            b"0 1 0 RG 1 w 10 70 m 90 70 l S")
        pdf.save(path)
    selection = ObjectGroupSelection(((1,), (2,))) if native else LineSelection(
        (((10, 50), (90, 50)), ((50, 10), (50, 90))), stroke_paints=((1, 0, 0), (2, 0, 0)))
    size = PageSize(100, 100, unit)
    opts = dict(selected=selection, mark_color="#00ff00")
    image = render_region(path, 0, size, (0, 0, 100, 100), 8, **opts)
    assert all(image.pixelColor(x, 400).name() == "#00ff00" for x in range(370, 430))
    assert image.pixelColor(240, 403).name() == "#00ff00"
    assert image.pixelColor(240, 404).name() == "#000000"
    assert image.pixelColor(240, 404 + 4 // unit).red() < 40
    assert image.pixelColor(240, 245).name() == "#000000"
    tile, = render_tiles(path, 0, size, [(200, 404, 300, 450)], 8, **opts)
    assert tile.pixelColor(40, 0).name() == "#000000"


@pytest.mark.parametrize("mode", ["original", "black", "gray", "grayscale"])
def test_layer_highlight_without_contour(app, tmp_path, mode):
    import pikepdf
    from plancheck.gui.backend import inspect_plan, render_tiles
    from plancheck.gui.frame_base import FrameBases

    source = tmp_path / "layers.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        group = pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.OCG, Name=pikepdf.String("Grid")))
        pdf.Root.OCProperties = pikepdf.Dictionary(OCGs=[group], D=pikepdf.Dictionary(Order=[group]))
        page.Resources = pikepdf.Dictionary(Properties=pikepdf.Dictionary(Grid=group))
        page.Contents = pdf.make_stream(
            b"0 g 0 0 100 100 re f /OC /Grid BDC 1 w 10 50 m 90 50 l S "
            b"2 w 50 10 m 50 90 l S EMC 0.901961 0 0 RG 1 w 10 70 m 90 70 l S")
        pdf.save(source)
    info = inspect_plan(source)
    key = next(layer.key for layer in info.layers if layer.name == "Grid")
    for visible in (True, False):
        dest = tmp_path / f"preview-{visible}.pdf"
        FrameBases().write(source, dest, {key: visible}, {key}, mode, False)
        assert not dest.with_suffix(".white.pdf").exists()
        image = render_region(dest, 0, info.sizes[0], (0, 0, 100, 100), 8)
        base = image.pixelColor(240, 420)
        assert image.pixelColor(240, 245) == base
        if visible:
            assert all(image.pixelColor(x, 400).name() == "#e60000" for x in range(370, 430))
            assert image.pixelColor(240, 403).name() == "#e60000"
            assert image.pixelColor(240, 404) == base
            assert image.pixelColor(240, 409) == base
            tile, = render_tiles(dest, 0, info.sizes[0], [(200, 404, 300, 450)], 8)
            assert tile.pixelColor(40, 0) == base
        else:
            assert image.pixelColor(240, 400) == image.pixelColor(240, 404) == base


def test_plan_colors_join_stays_above_rows_on_repeated_clicks(app, window):
    dialog = SettingsDialog(window.prefs, window)
    dialog.show()
    field = dialog.mode
    popup = field.display_popup
    try:
        for t in (15, 75, 120, 250, 40, 250):
            click(field)
            popup.slide.setCurrentTime(t)
            assert popup.join.y() == 0
            assert popup.join.geometry().bottom() < popup.list_clip.y()
            click(field)
            popup.slide.setCurrentTime(t // 2)
            assert popup.join.y() == 0
            assert popup.join.geometry().bottom() < popup.list_clip.y()
            wait(app, lambda: not popup.isVisible())
        click(field)
        wait(app, lambda: popup.isVisible() and popup.mask().isEmpty())
        assert popup.choices.y() == 0
        assert popup.list_clip.rect().contains(popup.choices.geometry())
        assert field.currentText() == "Originalfarben"
    finally:
        field.hidePopup()
        dialog.close()


def test_display_frame_after_repeated_opening(app, window):
    field = window.display
    field.setCurrentIndex(field.findText("Nur Plan B"))
    popup = field.display_popup
    view = popup.choices
    reference = None
    for t in (250, 35, 115, 200, 15, 250):
        click(field)
        popup.slide.setCurrentTime(t)
        if t == 250:
            app.processEvents()
            assert popup.mask().isEmpty()
            assert view.pos() == QPoint()
            assert popup.list_clip.geometry().bottom() + 1 == popup.join.y()
            for row in range(field.count()):
                assert view.viewport().rect().contains(view.visualRect(field.model().index(row, 0)))
            image = popup.grab().toImage()
            if reference is not None:
                assert image == reference
            reference = image
        click(field)
        popup.slide.setCurrentTime(t // 2)
        assert popup.join.geometry().top() > popup.list_clip.geometry().bottom()
        wait(app, lambda: not popup.isVisible())
        assert field.currentText() == "Nur Plan B"


def test_start_menu_reopens_neutral_after_settings(app, window):
    from PySide6.QtCore import QEvent, QTimer
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QMenu

    button = window.findChild(QToolButton, "footerLogo")
    menu = button.findChild(QMenu, "startMenu")
    settings = menu.actions()[1]
    QTest.mouseMove(button, button.rect().center())
    click(button)
    wait(app, lambda: menu.isVisible() and menu.mask().isEmpty())
    neutral = menu.grab().toImage()
    position = menu.actionGeometry(settings).center()
    dialogs = []

    def dismiss():
        dialog = app.activeModalWidget()
        dialogs.append(dialog)
        dialog.reject()

    QTest.mouseMove(menu, position)
    assert menu.activeAction() == settings
    QTimer.singleShot(30, dismiss)
    QTest.mouseClick(menu, Qt.MouseButton.LeftButton, pos=position)
    assert isinstance(dialogs[0], SettingsDialog)
    assert not menu.isVisible()
    QTest.mouseMove(button, button.rect().center())
    click(button)
    # Simulate Qt restoring the previous action after popup() returns.
    QTimer.singleShot(0, lambda: menu.setActiveAction(settings))
    # While sliding, the masked part of the popup overlaps the button.
    pos = menu.mapFromGlobal(button.mapToGlobal(button.rect().center()))
    assert not menu.mask().contains(pos)
    assert menu.actionAt(pos) is not None
    app.sendEvent(menu, QMouseEvent(
        QEvent.Type.MouseMove, QPointF(pos), QPointF(menu.mapToGlobal(pos)),
        Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier,
    ))
    assert menu.activeAction() is None
    wait(app, lambda: menu.mask().isEmpty())
    assert menu.activeAction() is None
    assert menu.grab().toImage() == neutral
    QTest.keyClick(menu, Qt.Key.Key_Down)
    assert menu.activeAction() == menu.actions()[0]
    QTest.keyClick(menu, Qt.Key.Key_Escape)


def test_layer_icons_share_only_drawing_data(app):
    from plancheck.gui import theme
    from PySide6.QtGui import QIcon, QPixmap
    first = theme.icon("eye", theme.INK, 22)
    second = theme.icon("eye", theme.INK, 22)
    assert first is not second and first.cacheKey() == second.cacheKey()
    first.addPixmap(QPixmap(8, 8), QIcon.Mode.Disabled)
    assert second.cacheKey() == theme.icon("eye", theme.INK, 22).cacheKey()
    assert first.cacheKey() != second.cacheKey()
    assert theme.icon("eye", theme.DISABLED_CONTROL, 22).cacheKey() != second.cacheKey()


def test_incremental_layer_rows_reuse_and_reset(app, window):
    from plancheck.gui.backend import PlanInfo, PdfLayer

    layers = tuple(PdfLayer((n, 0), f"L{n:02}", True) for n in range(1, 51))
    window.plans[0] = PlanInfo((), layers)
    window._update_layer_rows()
    assert 0 < len(window.layer_eyes) <= 12
    first = window.layer_eyes["L01"][1]
    window.highlighted_layers.add("L01")
    window.layer_removed[0][layers[-1].key] = True
    window._update_layer_rows()
    wait(app, lambda: len(window.layer_eyes) == 50)
    assert window.layer_eyes["L01"][1] is first
    assert first.parentWidget().property("layerHighlighted")
    assert not window.layer_eyes["L50"][1].isEnabled()
    window.highlighted_layers.clear()
    window._update_layer_rows()
    assert not first.parentWidget().property("layerHighlighted")
    window.plans[0] = PlanInfo((), layers[:-1])
    window._update_layer_rows()
    window.plans[0] = None
    window._update_layer_rows()
    app.processEvents()
    assert not window._row_timer.isActive()
    assert not window.layer_eyes


def test_idle_canvas_rearms_lost_request_without_duplicate(window, monkeypatch):
    canvas = window.previews[0].canvas
    monkeypatch.setattr(canvas, "isVisible", lambda: True)
    monkeypatch.setattr(canvas, "is_sharp", lambda: False)
    monkeypatch.setattr(canvas, "_rect", lambda: None)
    monkeypatch.setattr(canvas, "_tile_view", lambda rect: (1, 2))
    monkeypatch.setattr(canvas, "sizes", (object(),))
    canvas.timer.stop()
    canvas.rendering = True
    canvas._recover_idle_view()
    assert not canvas.timer.isActive()
    canvas.rendering = False
    canvas._recover_idle_view()
    assert canvas.timer.isActive()
    canvas.timer.stop()
    canvas.recheck.stop()


def test_repeated_lost_requests_are_bounded(window, monkeypatch):
    canvas = window.previews[0].canvas
    monkeypatch.setattr(canvas, "isVisible", lambda: True)
    monkeypatch.setattr(canvas, "is_sharp", lambda: False)
    monkeypatch.setattr(canvas, "_rect", lambda: None)
    monkeypatch.setattr(canvas, "_tile_view", lambda rect: (1, 2))
    monkeypatch.setattr(canvas, "sizes", (object(),))
    canvas.failed.disconnect()
    errors = []
    canvas.failed.connect(errors.append)
    for _ in range(3):
        canvas.timer.stop()
        canvas._recover_idle_view()
        assert canvas.timer.isActive() and canvas.recheck.isActive()
    canvas.timer.stop()
    canvas.recheck.stop()
    canvas._recover_idle_view()
    assert len(errors) == 1 and not canvas.timer.isActive()
    canvas.invalidate()
    assert canvas.retries == 0
