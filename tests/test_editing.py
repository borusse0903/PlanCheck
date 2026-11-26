"""Roundtrip-Proben für Objektänderungen, unabhängig von der Analyse-API."""

import pikepdf
import pypdfium2
import pytest
from pypdfium2 import raw

from plancheck import analyze_pdf

BLUE = (0, 0, 255, 255)
RED = (255, 0, 0, 255)
BLACK = (0, 0, 0, 255)
WHITE = (255, 255, 255)


@pytest.fixture
def editable_pdf(tmp_path):
    source = tmp_path / "original.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(100, 100))
        form = pdf.make_stream(b"0 0 1 RG 2 w 5 10 m 25 10 l S 5 20 m 25 20 l S")
        form.Type = pikepdf.Name.XObject
        form.Subtype = pikepdf.Name.Form
        form.BBox = pikepdf.Array([0, 0, 30, 30])
        form.Resources = pikepdf.Dictionary()
        page.Resources = pikepdf.Dictionary(XObject=pikepdf.Dictionary(Fm=form))
        page.Contents = pdf.make_stream(
            b"2 w 5 5 m 25 5 l S 5 15 m 25 15 l S\n"
            b"q 1 0 0 1 0 30 cm /Fm Do Q\n"
            b"q 1 0 0 1 40 30 cm /Fm Do Q\n"
        )
        pdf.save(source)
    return source


def _strokes(path):
    return {
        element.segments[0].points[0]: element.style.stroke_rgba
        for element in analyze_pdf(path).pages[0].elements
    }


def _pixels(path, *points):
    with pypdfium2.PdfDocument(path) as pdf:
        page = pdf[0]
        try:
            bitmap = page.render(scale=1)
            try:
                image = bitmap.to_pil().convert("RGB")
                return [image.getpixel((x, image.height - 1 - y)) for x, y in points]
            finally:
                bitmap.close()
        finally:
            page.close()


def test_pdfium_direct_edits_survive_save_and_reopen(editable_pdf, tmp_path):
    output = tmp_path / "direct.pdf"
    with pypdfium2.PdfDocument(editable_pdf) as pdf:
        page = pdf[0]
        try:
            paths = list(page.get_objects([raw.FPDF_PAGEOBJ_PATH], max_depth=1))
            assert raw.FPDFPageObj_SetStrokeColor(paths[0], *RED)
            page.remove_obj(paths[1])
            paths[1].close()
            page.gen_content()
            pdf.save(output)
        finally:
            page.close()
    strokes = _strokes(output)
    assert strokes[(5, 5)] == RED
    assert (5, 15) not in strokes
    assert _pixels(output, (10, 5), (10, 15)) == [RED[:3], WHITE]


def test_pdfium_nested_edits_are_lost_on_roundtrip(editable_pdf, tmp_path):
    output = tmp_path / "nested.pdf"
    with pypdfium2.PdfDocument(editable_pdf) as pdf:
        page = pdf[0]
        try:
            first, second = list(page.get_objects([raw.FPDF_PAGEOBJ_PATH]))[2:4]
            assert raw.FPDFPageObj_SetStrokeColor(first, *RED)
            page.remove_obj(second)
            second.close()
            assert len(list(page.get_objects([raw.FPDF_PAGEOBJ_PATH]))) == 5
            page.gen_content()
            pdf.save(output)
        finally:
            page.close()
    assert _strokes(output) == _strokes(editable_pdf)


def test_pikepdf_edit_isolated_form_instance(editable_pdf, tmp_path):
    output = tmp_path / "isolated.pdf"
    with pikepdf.open(editable_pdf) as pdf:
        page = pdf.pages[0]
        resources = page.Resources.XObject
        original = resources.Fm
        instructions = pikepdf.parse_content_stream(original)
        assert [str(item.operator) for item in instructions] == [
            "RG", "w", "m", "l", "S", "m", "l", "S",
        ]

        # Diese synthetische Form hat genau zwei unabhängige Striche.
        instructions[0] = pikepdf.ContentStreamInstruction([1, 0, 0], pikepdf.Operator("RG"))
        clone = pdf.make_stream(pikepdf.unparse_content_stream(instructions[:5]))
        for key in ("/Type", "/Subtype", "/BBox", "/Resources"):
            clone[key] = original[key]
        resources.Edited = clone

        instructions = pikepdf.parse_content_stream(page)
        first_placement = next(
            index for index, item in enumerate(instructions) if str(item.operator) == "Do"
        )
        instructions[first_placement] = pikepdf.ContentStreamInstruction(
            [pikepdf.Name.Edited], pikepdf.Operator("Do"),
        )
        page.Contents = pdf.make_stream(pikepdf.unparse_content_stream(instructions))
        pdf.save(output)

    assert _strokes(output) == {
        (5, 5): BLACK, (5, 15): BLACK, (5, 40): RED, (45, 40): BLUE, (45, 50): BLUE,
    }
    assert _pixels(output, (10, 40), (10, 50), (50, 40), (50, 50)) == [
        RED[:3], WHITE, BLUE[:3], BLUE[:3],
    ]
