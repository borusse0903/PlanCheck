"""Private preview optimizations must not affect export or operator boundaries."""
from pathlib import Path
import pikepdf
import pytest
from plancheck.preview_filter import _spans
from plancheck.pdf_layers import _LayerPruner, UNASSIGNED_LAYER
from plancheck.plan_frame import detach_frames
from plancheck.gui.backend import render_overview, page_sizes


@pytest.mark.parametrize('bad', [
    b'/OC /A BDC 1 1 m EMC 2 2 l S',
    b'1 1 m /OC /A BDC 2 2 l S EMC',
    b'/OC /A BDC BT EMC ET',
    b'BT /OC /A BDC ET EMC',
    b'/OC /A BDC /Tag BMC EMC EMC',
    b'/OC /A BDC /OC /B BDC EMC EMC',
    b'/OC /A BDC BI /W 1 ID a EI EMC',
    b'/OC /A BDC [ (x) ] TJ EMC',
    b'/OC /A BDC (missing EMC',
    b'/OC /A BDC (nested (abc)) Tj EMC',
    b'/OC /A BDC 1 2 m 2 3 l S',
    b'/OC /A BDC 1 2 m 2 3 l S EMC EMC',
    b'/Tag /X BDC 1 1 m S EMC',
    b'/OC /A BDC 1 2 m W EMC n',
])
def test_splice_rejects_ambiguous_streams(bad):
    assert not _spans(bad)


def test_literals_cannot_supply_a_boundary():
    group=b'/OC /A BDC BT (x EMC \\( ) Tj ET EMC'
    data=b'% /OC /A BDC EMC\n'+group+b'\n'
    assert [data[a:b] for a,b in _spans(data)]==[group]


def raster(path):
    img=render_overview(path,0,page_sizes(path)[0])
    rgba = img.convertToFormat(img.Format.Format_RGBA8888)
    return bytes(rgba.constBits())


@pytest.mark.parametrize("split", [True,False])
@pytest.mark.parametrize("rotation", [0,90,180,270])
def test_frame_and_filter_equivalent(tmp_path,split,rotation):
    src=tmp_path/"test.pdf"
    with pikepdf.new() as pdf:
        page=pdf.add_blank_page(page_size=(310,210))
        page.Rotate=rotation
        group=pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.OCG,Name="A"))
        pdf.Root.OCProperties=pikepdf.Dictionary(OCGs=[group],D=pikepdf.Dictionary(ON=[group]))
        form=pdf.make_stream(b"50 50 40 60 re f")
        form.Subtype=pikepdf.Name.Form
        form.BBox=[0,0,310,210]
        page.Resources=pikepdf.Dictionary(Properties=pikepdf.Dictionary(A=group),XObject=pikepdf.Dictionary(F=form))
        data=(b'10 10 290 190 re S 20 20 m 30 30 l S\n/OC /A BDC\n'
              b'q 40 40 60 60 re W n /F Do Q\n' + b'40 40 m 100 50 l S\n'*30 +
              b'EMC\nq 1 0 0 1 150 0 cm /F Do Q')
        page.Contents=(pikepdf.Array([pdf.make_stream(data[:16]),pdf.make_stream(data[16:])])
                       if split else pdf.make_stream(data))
        pdf.save(src)
    dest=[]
    for fast in [False,True]:
        with pikepdf.open(src) as pdf:
            detach_frames(pdf,src,preview=fast)
            if fast:
                assert _spans(pdf.pages[0].Contents.read_bytes())
            _LayerPruner(pdf,{UNASSIGNED_LAYER}).run(preview=fast)
            dest.append(tmp_path/f"out{fast}.pdf")
            pdf.save(dest[-1])
    assert raster(dest[0])==raster(dest[1])!=raster(src)
