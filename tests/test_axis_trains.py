"""Public synthetic PDF cases for interactive axis selection."""

import os

import pikepdf
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication

from plancheck.gui.picking import AxisSelection, pick_element


@pytest.fixture(scope="module", autouse=True)
def application():
    yield QApplication.instance() or QApplication([])


def drawing(
    tmp_path, *, label="K", lower=True, gap=False, rotate=False, overlay="", crossing=False, clip=False
):
    target = tmp_path / "train.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(200, 100))
        page.Resources = pikepdf.Dictionary(
            Font=pikepdf.Dictionary(
                F=pikepdf.Dictionary(
                    Type=pikepdf.Name.Font, Subtype=pikepdf.Name.Type1, BaseFont=pikepdf.Name.Helvetica
                )
            )
        )
        upper = "30 50 m 30 55.523 25.523 60 20 60 c 14.477 60 10 55.523 10 50 c S"
        bottom = "10 50 m 10 44.477 14.477 40 20 40 c 25.523 40 30 44.477 30 50 c S"
        code = [".5 w", upper, bottom if lower else upper, f"BT /F 6 Tf 18 48 Td ({label}) Tj ET"]
        if clip:
            code += ["q 40 40 80 20 re W n"]
        for n in range(14):
            x = 30 + 10 * n
            if gap and n == 7:
                continue
            code.append(f"{x} 50 m {x+6} 50 l S")
        if clip:
            code += ["Q"]
        if crossing:
            code += ["0 0 1 RG 63 10 m 63 90 l S"]
        code.append(overlay)
        if rotate:
            page.Rotate = 90
        page.Contents = pdf.make_stream(" ".join(code).encode())
        pdf.save(target)

    def select(x, y):
        pos = (y / 100, x / 200) if rotate else (x / 200, 1 - y / 100)
        result = pick_element(target, 0, pos, 0.4)
        return result[0] if result else None

    return select


@pytest.mark.parametrize("rotate", [False, True])
def test_split_marker_and_train_are_one_selection(tmp_path, rotate):
    select = drawing(tmp_path, rotate=rotate, crossing=True)
    axis = select(33, 50)
    assert isinstance(axis, AxisSelection)
    assert len(axis.object_paths) == 17
    for p in [(20, 60), (20, 40), (20, 50), (63, 50), (165, 50)]:
        assert select(*p) == axis
    assert not isinstance(select(63, 55), AxisSelection)


@pytest.mark.parametrize("case", [dict(lower=False), dict(label=""), dict(gap=True), dict(clip=True)])
def test_incomplete_or_clipped_axis_is_not_extended(tmp_path, case):
    assert not isinstance(drawing(tmp_path, **case)(33, 50), AxisSelection)


def test_between_digits_keeps_digit_ink(tmp_path):
    # A two-digit dimension crosses one dash. The whitespace between
    # characters is eligible, neither of the characters is.
    select = drawing(tmp_path, overlay="BT /F 8 Tf 58.55 47 Td (23) Tj ET")
    axis = select(33, 50)
    assert isinstance(axis, AxisSelection)
    assert select(63, 50) == axis
    for x in (61, 65):
        assert not isinstance(select(x, 50), AxisSelection)


def test_terminal_fill_is_selected_without_crossing_line(tmp_path):
    select = drawing(tmp_path, overlay="166 49.7 m 166.3 50 l 166 50.3 l 165.7 50 l h f "
                     "166 30 m 166 70 l S")
    result = select(166, 50)
    assert isinstance(result, AxisSelection)
    assert len(result.object_paths) == 18
    assert result == select(20, 40)
    assert not isinstance(select(166, 55), AxisSelection)


def test_conflicting_head_labels(tmp_path):
    select = drawing(tmp_path, overlay="q 1 0 0 1 156 0 cm "
                     "30 50 m 30 55.523 25.523 60 20 60 c 14.477 60 10 55.523 10 50 c S "
                     "10 50 m 10 44.477 14.477 40 20 40 c 25.523 40 30 44.477 30 50 c S "
                     "BT /F 6 Tf 18 48 Td (M) Tj ET Q")
    assert not isinstance(select(33, 50), AxisSelection)


def test_preview_does_not_hide_changes_in_export(tmp_path):
    from plancheck.compare import ComparisonOptions, compare_pdfs
    from plancheck.pdf_export import PdfExportOptions, export_pdf_result

    select = drawing(tmp_path)
    assert isinstance(select(33, 50), AxisSelection)
    source = tmp_path / "train.pdf"
    changed = tmp_path / "changed.pdf"
    with pikepdf.open(source) as pdf:
        page = pdf.pages[0]
        page.Contents = pdf.make_stream(b"1 0 0 1 0 6 cm " + page.Contents.read_bytes())
        pdf.save(changed)
    for exclude in (set(), {"axis"}):
        options = ComparisonOptions(exclude=exclude)
        page, = compare_pdfs(source, changed, options).pages
        assert page.before_elements and not any(e.kind == "axis" for e in page.before_elements)
        output = tmp_path / f"export-{len(exclude)}.pdf"
        result = export_pdf_result(source, changed, output, options, PdfExportOptions(hide_excluded=exclude))
        assert result.marked_changes
        with pikepdf.open(output) as pdf:
            assert len(pdf.pages) >= 1


def test_gap_in_front_of_background_fill(tmp_path):
    select = drawing(tmp_path, overlay="q 1 g 55 42 17 20 re f Q BT /F 8 Tf 58.55 47 Td (23) Tj ET")
    axis = select(33, 50)
    assert isinstance(axis, AxisSelection)
    assert select(63, 50) == axis
    assert not isinstance(select(65, 50), AxisSelection)


def test_second_stroke_blocks_text_gap_override(tmp_path):
    select = drawing(tmp_path, crossing=True, overlay="BT /F 8 Tf 58.55 47 Td (23) Tj ET")
    assert not isinstance(select(63, 50), AxisSelection)


def test_transparent_text_edge_and_solid_stem(tmp_path):
    select = drawing(tmp_path, overlay="BT /F 12 Tf 61 49 Td (T) Tj ET")
    axis = select(33, 50)
    assert isinstance(axis, AxisSelection)
    assert select(61.6, 50) == axis
    assert not isinstance(select(64.65, 50), AxisSelection)


@pytest.mark.parametrize("label,offset,joins", [("K", 0, True), ("M", 0, False), ("K", 2, False)])
def test_two_stroke_offset_requires_matching_head_and_contact(tmp_path, label, offset, joins):
    select = drawing(
        tmp_path, overlay=f"189 55 m 186 55 l S {166 + offset} 50 m 186 55 l S "
        "q 1 0 0 1 179 5 cm "
        "30 50 m 30 55.523 25.523 60 20 60 c 14.477 60 10 55.523 10 50 c S "
        "10 50 m 10 44.477 14.477 40 20 40 c 25.523 40 30 44.477 30 50 c S "
        f"BT /F 6 Tf 18 48 Td ({label}) Tj ET Q")
    axis = select(33, 50)
    assert isinstance(axis, AxisSelection)
    assert (select(176, 52.5) == axis) == joins
    assert (select(188, 55) == axis) == joins


def test_spatial_cache_invalidated_after_replacement(tmp_path):
    from plancheck.gui.picking import _pick_source
    first = drawing(tmp_path)
    assert isinstance(first(33, 50), AxisSelection)
    count = _pick_source.cache_info().hits
    assert isinstance(first(133, 50), AxisSelection)
    assert _pick_source.cache_info().hits > count
    drawing(tmp_path, gap=True)
    assert not isinstance(first(33, 50), AxisSelection)
