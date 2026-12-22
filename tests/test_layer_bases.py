"""Frame and unassigned preview checks with synthetic PDF content."""
import pikepdf
import pytest

from plancheck.gui.frame_base import FrameBases, generation
from plancheck.pdf_layers import UNASSIGNED_LAYER, read_layers, write_layer_preview
from plancheck.preview_strokes import detach_tagged


def sample(path, extra=b""):
    with pikepdf.new() as pdf:
        group = pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.OCG, Name="Layer"))
        pdf.Root.OCProperties = pikepdf.Dictionary(
            OCGs=[group], D=pikepdf.Dictionary(ON=[group], OFF=[]))
        page = pdf.add_blank_page(page_size=(310, 210))
        page.Resources = pikepdf.Dictionary(Properties=pikepdf.Dictionary(A=group))
        page.Contents = pdf.make_stream(
            b"/OC /A BDC 10 10 290 190 re S 80 10 m 80 15 l S 80 200 m 80 195 l S "
            b"70 70 30 35 re f EMC 80 80 m 110 110 l S " + extra)
        pdf.save(path)


@pytest.mark.parametrize("extra", [
    b"", b"q [3 1] 0 d 16 16 278 178 re S Q",
    b"q 0 0 10 10 re W n 16 16 278 178 re S Q",
    b"4 4 302 202 re S", b"10 10 m 15 11 l S",
])
def test_tagged_matches_two_pass(tmp_path, extra):
    source = tmp_path / "frame.pdf"
    sample(source, extra)
    from plancheck.plan_frame import preview_frames
    from plancheck.preview_strokes import rewrite_preview
    with pikepdf.open(source) as a, pikepdf.open(source) as b:
        frame = preview_frames(source).pages[0].elements
        assert frame and rewrite_preview(a, {0: frame})
        assert detach_tagged(b)
        assert a.pages[0].Contents.read_bytes() == b.pages[0].Contents.read_bytes()


def test_ambiguous_offsets_leave_source_intact(tmp_path):
    source = tmp_path / "frame.pdf"
    sample(source, b"/Tag << /K ( S ) >> BDC EMC")
    with pikepdf.open(source) as pdf:
        before = pdf.pages[0].Contents.read_bytes()
        assert not detach_tagged(pdf)
        assert pdf.pages[0].Contents.read_bytes() == before


def test_pruned_base_is_bounded_and_revision_specific(tmp_path):
    src, dest, ref = [tmp_path / (name + ".pdf") for name in ("source", "out", "ref")]
    sample(src)
    bases = FrameBases()
    with pikepdf.open(src) as pdf:
        key = read_layers(pdf)[0].key
    for visible in (False, True):
        flags = {UNASSIGNED_LAYER: False, key: visible}
        bases.write(src, dest, flags, set(), "original", True)
        write_layer_preview(src, ref, flags)
        with pikepdf.open(dest) as a, pikepdf.open(ref) as b:
            assert read_layers(a)[0].visible == read_layers(b)[0].visible == visible
            assert a.pages[0].Contents.read_bytes() == b.pages[0].Contents.read_bytes()
            assert "/PlanCheckLayerOrigins" not in a.Root
        assert len(bases.pruned) == 1 and not bases.fallbacks
    old = generation(src)
    bases.budget = bases._size()
    sample(src, b"20 20 m 50 50 l S")
    bases.prepare(src)
    assert old not in bases.pruned and bases._size() <= bases.budget


@pytest.mark.parametrize("data", [
    b"( l S ) Tj", b"% l S \n", b"/l S ", b"BI /W 1 ID l S EI",
    b"(nested ( l S ) )", b"[ l S ]", b"< l S >", b" q l Sh ",
])
def test_probe_never_tags_literal_or_partial_operator(data):
    from plancheck.preview_strokes import _simple_offsets
    assert not _simple_offsets(data)
