"""Cross-check optional PDFium batching with the original traversal."""
import io
import pikepdf
import pypdfium2 as pdfium
import pytest

from plancheck import preview_native as native
from plancheck.gui import picking


def test_span_fallback(monkeypatch):
    monkeypatch.setattr(native, "library", lambda: None)
    assert native.fills(b"/P scn 0 0 m 3 3 l f") is None
    assert native.root_boxes(None, 4000, None) is None
    assert native.layer_runs(None, 0, 100, None) is None


@pytest.mark.skipif(not hasattr(native.library(), "pc_fills"), reason="optional probe")
def test_flat_fill():
    path = b"0 0 m 3 3 l 2 4 l f"
    data = b"/Pattern cs /P scn " + path
    ((a, b, start, end, safe),) = native.fills(data)
    assert (data[a:b], data[start:end], safe) == (b"/P", path, 1)
    for extra in (b" q", b" BI", b" 4 5 m 6 7 l S", b" Q"):
        assert native.fills(data + extra) is None


@pytest.mark.skipif(not hasattr(native.library(), "pc_boxes"), reason="optional probe")
def test_candidates_and_marks(monkeypatch):
    buf = io.BytesIO()
    with pikepdf.new() as pdf:
        page = pdf.add_blank_page()
        page.Contents = pdf.make_stream(
            b"/OC /L BDC\n" + b"-32 0 m 32 32 l S\n" * 2048 +
            b"EMC\n0 0 m 3000 100 l S"
        )
        page.Resources = pikepdf.Dictionary(
            Properties=pikepdf.Dictionary(L=pikepdf.Dictionary(Type=pikepdf.Name.OCG, Name="Layer")))
        pdf.save(buf)
    with pdfium.PdfDocument(buf.getvalue()) as pdf:
        page = pdf[0]
        assert native.layer_runs(page, 0, 2049, picking.raw) == [(0, 2048, "Layer"), (2048, 2049, None)]
        def indices(grid):
            return [[i for i, _ in picking._nearby(page, None, picking.QPointF(*pt), .1, grid)]
                    for pt in ((-32, 0), (32, 32), (250, 450))]
        grid = {}
        batch = indices(grid)
        assert "boxes" in grid
        monkeypatch.setattr(native, "library", lambda: None)
        assert indices({}) == batch
