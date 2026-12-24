"""Cross-check a live, non-tagged source against the tagged reference."""
from io import BytesIO

import pikepdf as q
import pytest

from plancheck.gui.backend import TileSession
from plancheck.gui.frame_base import generation, _build
from plancheck.gui.frame_hint import hint, apply_hint, _pair
from plancheck.preview_native import library


FRAME = (b"10 10 m 155 10 l S 155 10 m 300 10 l S 300 10 m 300 200 l S "
         b"300 200 m 10 200 l S 10 200 m 10 10 l S ")


def make(path, data):
    with q.new() as pdf:
        group = pdf.make_indirect(q.Dictionary(Type=q.Name.OCG, Name="Layer"))
        pdf.Root.OCProperties = q.Dictionary(OCGs=[group], D=q.Dictionary(Order=[group]))
        page = pdf.add_blank_page(page_size=(310, 210))
        page.Resources = q.Dictionary(Properties=q.Dictionary(A=group))
        page.Contents = pdf.make_stream(data)
        pdf.save(path)


def require_native():
    if not hasattr(library(), "pc_pair"):
        pytest.skip("Optional native probe unavailable")


def contents(buf):
    with q.open(BytesIO(buf)) as doc:
        return doc.pages[0].Contents.read_bytes()


@pytest.mark.parametrize("prefix", [b"", b"/OC /A BDC ", b"q 1 0 0 1 0 0 cm "])
def test_direct_equivalence(tmp_path, prefix):
    require_native()
    path = tmp_path / "page.pdf"
    suffix = {b"/": b"EMC ", b"q": b"Q "}.get(prefix[:1], b"")
    make(path, prefix + FRAME + suffix + b"70 70 m 80 70 l S 70 70 m 80 70 l S ")
    s = TileSession()
    try:
        s.acquire(path, 0)
        stamp = generation(path)
        result = hint(s, stamp)
        assert result and len(result[1]) == 5
        assert hint(s, stamp) is result
        assert contents(_build(path, result)[0]) == contents(_build(path)[0])
        make(path, FRAME)
        assert hint(s, generation(path)) is None
        with q.open(path) as pdf:
            assert not apply_hint(pdf, result)
        s.retired = True
        assert hint(s, stamp) is None
    finally:
        s.close()


@pytest.mark.parametrize("extra", [
    b"q ", b"EMC ", b" /OC /A BDC /OC /A BDC EMC EMC ",
    b"20 20 30 30 re S ", b"[1 2] 0 d ", b"10 10 m 300 10 l B ",
])
def test_ineligible_syntax(tmp_path, extra):
    require_native()
    path = tmp_path / "page.pdf"
    make(path, FRAME + extra)
    session = TileSession()
    try:
        page = session.acquire(path, 0)
        assert _pair(page, FRAME + extra) is None
        assert _pair(page, FRAME.replace(b"155", b"120")) is None
    finally:
        session.close()


def test_reject_stale_or_invalid_offsets(tmp_path):
    from hashlib import sha256
    path = tmp_path / "page.pdf"
    make(path, FRAME)
    with q.open(path) as pdf:
        for offsets in [[], [0], [-1], [len(FRAME)], [FRAME.index(b"S")]*2]:
            assert not apply_hint(pdf, (sha256(FRAME).hexdigest(), offsets, ""))
        assert pdf.pages[0].Contents.read_bytes() == FRAME


def test_disabled_native_and_closed_session(tmp_path, monkeypatch):
    from plancheck.gui import frame_hint
    path = tmp_path / "page.pdf"
    make(path, FRAME)
    stamp = generation(path)
    session = TileSession()
    session.acquire(path, 0)
    try:
        monkeypatch.setattr(frame_hint, "library", lambda: None)
        assert hint(session, stamp) is None
    finally:
        session.close()
    assert hint(session, stamp) is None


def test_hint_bytes_strict_flate_and_fallback(tmp_path):
    import zlib
    from plancheck.gui.frame_hint import _hint_bytes

    with q.new() as pdf:
        raw = FRAME * 100
        stream = pdf.make_stream(b"")
        for suffix in (b"", b"trailing"):
            stream.write(zlib.compress(raw) + suffix, filter=q.Name.FlateDecode)
            if suffix:
                assert _hint_bytes(stream) is None
            else:
                assert _hint_bytes(stream) == stream.read_bytes() == raw
                assert _hint_bytes(stream, len(raw)-1) is None
        stream.write(zlib.compress(raw)[:-1], filter=q.Name.FlateDecode)
        assert _hint_bytes(stream) is None
        stream.write(raw)
        assert _hint_bytes(stream) == raw
