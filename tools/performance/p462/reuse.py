"""Measure the upper bound of page reuse for the same unmarked overview."""
from pathlib import Path
import tempfile
import hashlib
import json
from time import process_time
import pikepdf
from plancheck.gui.backend import TileSession, page_sizes, render_overview
from plancheck.gui.frame_base import FrameBases
from plancheck.pdf_layers import read_layers

for n, src in enumerate(sorted(Path("pdf").glob("*.pdf")), 1):
    with pikepdf.open(src) as pdf:
        first = next(x.key for x in read_layers(pdf, include_unassigned=True) if x.visible)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "preview.pdf"
        base = FrameBases()
        base.write(src, path, {first: False}, frozenset(), "original", True)
        size = page_sizes(path)[0]
        session = TileSession()
        results = []
        try:
            for j in range(3):
                start = process_time()
                image = render_overview(path, 0, size, session=session)
                elapsed = process_time() - start
                rgb = image.convertToFormat(image.Format.Format_RGBA8888)
                results.append([elapsed, hashlib.sha256(rgb.constBits()).hexdigest()])
            assert len({r[1] for r in results}) == 1
            print(json.dumps([n, results]), flush=True)
        finally:
            session.close()
