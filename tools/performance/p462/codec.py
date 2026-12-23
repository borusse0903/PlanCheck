"""Interleaved serialization control. Do not retain source bytes in logs."""
from io import BytesIO
from pathlib import Path
from time import process_time
import json
import pikepdf
from plancheck.preview_strokes import preview_stream

for n, path in enumerate(sorted(Path("pdf").glob("*.pdf")), 1):
    with pikepdf.open(path) as source:
        page = source.pages[0]
        page.contents_coalesce()
        data = page.Contents.read_bytes()
    for j in range(5):
        for fast in (j % 2, 1 - j % 2):
            out = BytesIO()
            with pikepdf.new() as pdf:
                page = pdf.add_blank_page()
                start = process_time()
                page.Contents = preview_stream(pdf, data) if fast else pdf.make_stream(data)
                pdf.save(out)
                elapsed = process_time() - start
            with pikepdf.open(out) as check:
                assert check.pages[0].Contents.read_bytes() == data
            print(json.dumps([n, j, fast, elapsed, out.tell()]), flush=True)
