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


def test_file_dialog_comparison_preview_and_vector_save(app, window, monkeypatch, tmp_path):
    a, b = (PAIR / f"aenderungen-{rev}.pdf" for rev in ("alt", "neu"))
    original = a.read_bytes(), b.read_bytes()
    selection = iter([a, b])
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *args: (str(next(selection)), ""))
    for name in ("openA", "openB"):
        click(window.findChild(QToolButton, name))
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
    for mode, visibility in ((1, (True, False)), (2, (False, True)), (0, (True, True))):
        click(display)
        popup = display.view()
        wait(app, popup.isVisible)
        QTest.keyClick(popup, Qt.Key.Key_Home)
        for _ in range(mode):
            QTest.keyClick(popup, Qt.Key.Key_Down)
        QTest.keyClick(popup, Qt.Key.Key_Return)
        wait(app, lambda: not popup.isVisible())
        assert display.currentIndex() == mode
        assert tuple(preview.isVisible() for preview in window.previews) == visibility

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
    window.layer_removed[1].add("test")
    window.layer_excluded.add("test")
    window.highlighted_layers.add("test")
    click(start)
    wait(app, menu.isVisible)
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
        view = mode.view()
        wait(app, view.isVisible)
        popup_top = view.window().mapToGlobal(QPoint()).y()
        field_bottom = mode.mapToGlobal(QPoint(0, mode.height())).y()
        assert abs(popup_top - field_bottom) <= 2
        assert all(view.viewport().rect().contains(view.visualRect(mode.model().index(i, 0)))
                   for i in range(mode.count()))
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
    assert prefs.comparison().exclude == {"area", "image", "hatch", "dimension", "text"}
    assert prefs.export().hide_excluded == {"area"}
    assert prefs.export().plan_mode == "grayscale"
    hatch[0].setChecked(True)
    image[0].setChecked(True)
    row[0].setChecked(True)
    store_preferences(window.settings, dialog.preferences())
    assert load_preferences(window.settings).excluded == {"dimension", "text"}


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
        assert tuple(dialog.types) == ("line", "curve", "hatch", "area", "text", "dimension", "image")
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
    wait(app, menu.isVisible)
    settings = next(action for action in menu.actions() if action.text() == "Einstellungen")
    QTimer.singleShot(0, accept)
    QTest.mouseClick(menu, Qt.MouseButton.LeftButton, pos=menu.actionGeometry(settings).center())
    assert window.prefs.plan_mode == "black"
    assert window.prefs.excluded == {"area", "image", "dimension"}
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
    assert prefs.excluded == {"curve", "image"}
    assert prefs.hidden == {"curve"}
    assert load_preferences(settings) == prefs
    choice = replace(prefs, excluded=prefs.excluded | {"hatch"})
    store_preferences(settings, choice)
    assert load_preferences(settings) == choice


@pytest.mark.parametrize("width", [880, 1440, 1701])
def test_compare_button_aligns_with_pdf_fields(app, window, width):
    from PySide6.QtWidgets import QFrame

    window.resize(width, 580)
    app.processEvents()
    button = window.compare_button
    panels = [field.findChild(QFrame, "fileField") for field in window.fields]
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
    wait(app, menu.isVisible)
    assert menu.pos().x() == window.mapToGlobal(QPoint(8, 0)).x()
    assert menu.geometry().bottom() + 1 == window.mapToGlobal(QPoint(0, window.height() - 81)).y()
    actions = menu.actions()
    assert [action.text() for action in actions] == [
        "Neuer Vergleich", "Einstellungen", "Über PlanCheck", "Beenden",
    ]
    QTest.keyClick(menu, Qt.Key.Key_Escape)
    assert not menu.isVisible()
    click(button)
    wait(app, menu.isVisible)
    QTest.mouseClick(menu, Qt.MouseButton.LeftButton, pos=menu.actionGeometry(actions[2]).center())
    assert calls == ["Über PlanCheck"]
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
    wait(app, lambda: all(view.canvas.image is not None for view in window.previews))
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
    click(window.findChild(QToolButton, "layerDelete_0"))
    window.start_comparison()
    wait(app, lambda: window.result_file is not None)
    assert window.report.marked_changes == window.report.uncertain_changes == 0
    assert [layer.name for layer in inspect_plan(window.result_file).layers] == ["Ohne Ebenenzuordnung"]
    assert len(analyze_pdf(window.result_file).pages[0].elements) == 1

    window.back()
    click(window.findChild(QToolButton, "layerDelete_1"))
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
    wait(app, lambda: all(view.canvas.image is not None for view in window.previews))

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
    wait(app, lambda: canvas.selected == (0,) and canvas.image != original)
    assert window.element_selection[3] == "Wände"
    assert color_at(40, 40) == (230, 0, 0)
    assert color_at(40, 60) == (0, 0, 0)
    eye = window.findChild(QToolButton, "layerEye_1")
    assert eye.icon().pixmap(eye.iconSize()).toImage() == theme.icon(
        "eye-mixed", theme.LAYER_MASTER_RED, 22,
    ).pixmap(eye.iconSize()).toImage()

    click_at(110, 108)
    wait(app, lambda: canvas.selected == (2,) and color_at(40, 40) == (0, 0, 0))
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
    wait(app, lambda: isinstance(canvas.selected, LineSelection) and canvas.image != original)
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
