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


@pytest.mark.parametrize("rotate", [False, True])
def test_direct_axis_label_defers_full_normalization(tmp_path, rotate):
    from plancheck.gui import picking

    select = drawing(tmp_path, rotate=rotate)
    label = select(20, 50)
    state = picking._selection_page(tmp_path / "train.pdf", 0)
    assert isinstance(label, AxisSelection)
    assert state.pending is not None
    assert select(33, 50) == label
    assert state.pending is None
    assert select(20, 50) == label


@pytest.mark.parametrize("name", ["2", "cm", "1.5", "23m"])
def test_possible_dimension_labels_require_full_context(name):
    from types import SimpleNamespace
    from plancheck.gui.picking import _early_labels

    texts = {(1,): SimpleNamespace(text=name), (2,): SimpleNamespace(text="K")}
    assert not _early_labels([((1,), (2,))], texts, {(2,)})


def test_same_size_replacement_invalidates_groups(tmp_path):
    from plancheck.gui.picking import _selection_page

    path = tmp_path / "train.pdf"
    drawing(tmp_path)
    stamp = path.stat()
    original = _selection_page(path, 0)
    drawing(tmp_path, label="J")
    os.utime(path, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    assert _selection_page(path, 0) is not original


def test_two_label_fragments_match_full_selection(tmp_path):
    select = drawing(tmp_path, overlay="BT /F 6 Tf 18 48 Td (X) Tj ET")
    assert select(20, 50) == select(33, 50)


def test_overlapping_foreign_text_keeps_priority(tmp_path):
    select = drawing(tmp_path, overlay="BT /F 6 Tf 18 48 Td (X-long-foreign-text) Tj ET")
    assert not isinstance(select(20, 50), AxisSelection)


@pytest.mark.parametrize("scale,width", [(0.92, 0.35), (1.0, 0.5), (1.04, 0.6)])
def test_interior_fill_does_not_extend_train(tmp_path, scale, width):
    drawing(tmp_path, overlay="63 49.7 m 63.3 50 l 63 50.3 l 62.7 50 l h f")
    path = tmp_path / "train.pdf"
    with pikepdf.open(path) as pdf:
        page = pdf.pages[0]
        data = page.Contents.read_bytes().replace(b".5 w", f"{width} w".encode(), 1)
        page.Contents = pdf.make_stream(f"{scale} 0 0 {scale} 5 1 cm ".encode() + data)
        pdf.save(tmp_path / "variant.pdf")
    result, _ = pick_element(tmp_path / "variant.pdf", 0, ((33*scale+5)/200, 1-(50*scale+1)/100), .4)
    assert isinstance(result, AxisSelection)
    assert (17,) not in result.object_paths


def test_touching_named_trains_remain_independent(tmp_path):
    drawing(tmp_path)
    with pikepdf.open(tmp_path / "train.pdf") as pdf:
        page = pdf.pages[0]
        page.MediaBox = [0, 0, 340, 120]
        data = page.Contents.read_bytes()
        page.Contents = pdf.make_stream(data + b" q -0.98 -0.2 0.2 -0.98 318.68 132.2 cm " + data + b" Q")
        pdf.save(tmp_path / "touch.pdf")
    path = tmp_path / "touch.pdf"
    first, _ = pick_element(path, 0, (33/340, 1-50/120), .4)
    second, _ = pick_element(path, 0, (296.34/340, 1-76.6/120), .4)
    assert isinstance(first, AxisSelection) and isinstance(second, AxisSelection)
    assert set(first.object_paths).isdisjoint(second.object_paths)


@pytest.mark.parametrize("position,label", [((.1, .5), "K"), ((.825, .5), "K"), ((.1, .5), "2")])
def test_layer_partition_includes_distant_train_and_skips_neighbor(tmp_path, monkeypatch, position, label):
    from plancheck.gui import picking

    drawing(tmp_path, label=label)
    target = tmp_path / "marked.pdf"
    with pikepdf.open(tmp_path / "train.pdf") as pdf:
        page = pdf.pages[0]
        groups = [pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.OCG, Name=name))
                  for name in ("Ink", "Other")]
        page.Resources.Properties = pikepdf.Dictionary(First=groups[0], Second=groups[1])
        pdf.Root.OCProperties = pikepdf.Dictionary(OCGs=groups, D=pikepdf.Dictionary())
        page.Contents = pdf.make_stream(b"/OC /First BDC " + page.Contents.read_bytes() +
                                        b" EMC /OC /Second BDC 30 55 m 170 55 l S 0 0 200 100 re f EMC")
        pdf.save(target)

    session = picking.PickSession()
    try:
        with monkeypatch.context() as patch:
            patch.setattr(picking, "_selection_page", lambda *_: pytest.fail("unexpected full extraction"))
            result = pick_element(target, 0, position, .4, session=session)
        assert isinstance(result[0], AxisSelection)
        assert len(result[0].object_paths) == 17
        picking.prepare_selection(target, 0)
        assert pick_element(target, 0, (.1, .5), .4) == result
        assert pick_element(target, 0, (.825, .5), .4) == result
    finally:
        session.close()
