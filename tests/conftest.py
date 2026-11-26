import pikepdf
import pytest


@pytest.fixture
def drawing(tmp_path):
    source = tmp_path / "drawing.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(400, 500))
        page.obj.UserUnit = 2
        page.obj.Rotate = 90
        page.obj.CropBox = pikepdf.Array([5, 10, 380, 480])
        image = pdf.make_stream(b"\xff\x00\x00")
        image.Type = pikepdf.Name.XObject
        image.Subtype = pikepdf.Name.Image
        image.Width = image.Height = 1
        image.BitsPerComponent = 8
        image.ColorSpace = pikepdf.Name.DeviceRGB
        font = pikepdf.Dictionary(
            Type=pikepdf.Name.Font, Subtype=pikepdf.Name.Type1, BaseFont=pikepdf.Name.Helvetica,
        )
        inner = pdf.make_stream(
            b"1 0 0 RG 0 1 0 rg 2 w [3 4] 1 d 1 J 2 j "
            b"1 2 m 3 4 l 5 6 7 8 9 10 c h B*\n"
            b"BT /F1 12 Tf 3 4 Td (Plan) Tj ET\n"
            b"q 4 0 0 5 6 7 cm /Im Do Q\n"
        )
        inner.Type = pikepdf.Name.XObject
        inner.Subtype = pikepdf.Name.Form
        inner.BBox = pikepdf.Array([0, 0, 100, 100])
        inner.Matrix = pikepdf.Array([1, 0, 0, 1, 10, 20])
        inner.Resources = pikepdf.Dictionary(
            XObject=pikepdf.Dictionary(Im=image), Font=pikepdf.Dictionary(F1=font),
        )
        outer = pdf.make_stream(b"q 2 0 0 3 5 7 cm /Inner Do Q")
        outer.Type = pikepdf.Name.XObject
        outer.Subtype = pikepdf.Name.Form
        outer.BBox = pikepdf.Array([0, 0, 350, 350])
        outer.Resources = pikepdf.Dictionary(XObject=pikepdf.Dictionary(Inner=inner))
        page.Resources = pikepdf.Dictionary(XObject=pikepdf.Dictionary(Outer=outer))
        page.Contents = pdf.make_stream(
            b"0 0 m 20 10 l S\n"
            b"q 0 1 -1 0 200 20 cm /Outer Do Q\n"
            b"q 1 0 0 1 100 100 cm /Outer Do Q\n"
        )
        pdf.add_blank_page()
        pdf.save(source)
    return source
