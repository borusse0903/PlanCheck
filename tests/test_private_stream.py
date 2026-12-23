from io import BytesIO

import pikepdf
import pytest

from plancheck.preview_strokes import preview_stream


@pytest.mark.parametrize("size", [0, 262143, 262144, 1048576])
def test_private_stream_roundtrip(size):
    data = bytes(range(256)) * (size // 256) + bytes(range(size % 256))
    buf = BytesIO()
    with pikepdf.new() as pdf:
        page = pdf.add_blank_page()
        page.Contents = preview_stream(pdf, data)
        assert page.Contents.read_bytes() == data
        assert ("/Filter" in page.Contents) == (size >= 262144)
        pdf.save(buf)
    with pikepdf.open(buf) as reopened:
        assert reopened.pages[0].Contents.read_bytes() == data
