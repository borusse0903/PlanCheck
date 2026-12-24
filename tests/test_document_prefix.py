import pikepdf
import pytest

from plancheck.pdf_layers import _free_paint_prefix, _has_unassigned_content
from plancheck.gui.frame_base import FrameBases


@pytest.mark.parametrize("data, direct, free", [
    (b"q 0 0 m 1 1 l S Q", True, True),
    (b"/OC /L BDC 1 2 3 4 re f EMC", False, False),
    (b"( S ) Tj", False, True),
    (b"BT ( S ) Tj ET", True, True),
    (b"BT (nested ( S )) Tj ET", False, True),
    (b"BT ( S ) MP ET", False, False),
    (b"BT (a\\)b) Tj ET", True, True),
    (b"% S \nq Q", False, False),
    (b"/S MP ", False, False),
    (b" " * 8191 + b"S ", False, True),
    (b"0 0 2 2 re f*", False, True),
])
def test_witness(tmp_path, data, direct, free):
    path = tmp_path / "input.pdf"
    with pikepdf.new() as pdf:
        pdf.add_blank_page().Contents = pdf.make_stream(data)
        pdf.save(path)
    with pikepdf.open(path) as pdf:
        assert _free_paint_prefix(pdf) is direct
        assert _has_unassigned_content(pdf) is free


def test_generation_bound_inspection(tmp_path):
    bases = FrameBases()
    for i in range(3):
        path = tmp_path / "same.pdf"
        with pikepdf.new() as pdf:
            pdf.add_blank_page(page_size=(120 + i, 100))
            pdf.save(path)
        current = bases.inspect(path)
        assert current is bases.inspect(path)
        assert not i or previous != current
        previous = current
    assert len(bases.metadata) <= 2


def test_native_matches_reference(monkeypatch):
    from random import Random
    from plancheck import preview_native as native
    from plancheck.preview_strokes import _simple_offsets
    from plancheck.preview_filter import _spans
    if not native.library():
        pytest.skip("Optional native scanner absent")
    rng = Random(48)
    blocks = [b" m S ", b" re s ", b" l\nS ", b" ( l S ) ", b"\\", b"% m S \n",
              b" (\\) s) ", b" (", b" BI ", b" S", b" ", b"\0", b"\f", b"\t"]
    for _ in range(2000):
        data = bytearray(b"/OC /L BDC " + b"".join(rng.choices(blocks, k=12)) + b" EMC ")
        result = _simple_offsets(data), _spans(data)
        with monkeypatch.context() as m:
            m.setattr(native, "library", lambda: None)
            assert result == (_simple_offsets(data), _spans(data))
