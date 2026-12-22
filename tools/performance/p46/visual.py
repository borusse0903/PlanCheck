"""Private full-sheet and detail pixels. Compare hashes across two revisions."""

from pathlib import Path
import tempfile, sys, json, hashlib
import pikepdf
from plancheck.gui.backend import render_overview, render_region, page_sizes, LayerMark
from plancheck.gui.frame_base import FrameBases
from plancheck.pdf_layers import read_layers


def digest(image):
    # RGB888 rows may contain padding. Only compare actual pixel channels.
    pixels = image.convertToFormat(image.Format.Format_RGBA8888)
    assert pixels.bytesPerLine() == pixels.width() * 4
    return hashlib.sha256(pixels.constBits()).hexdigest()


files = sorted(Path(sys.argv[1]).glob("*.pdf"))
for n in map(int, sys.argv[2:]):
    src = files[n - 1]
    with pikepdf.open(src) as pdf:
        keys = [
            layer.key
            for layer in read_layers(pdf, include_unassigned=True)
            if layer.visible
        ]
    cache = FrameBases()
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "out.pdf"
        for mode in ("original", "black", "gray", "grayscale"):
            marks = frozenset([keys[0]])
            flags = {keys[-1]: False} if len(keys) > 1 else {}
            cache.write(src, out, flags, marks, mode, True)
            size = page_sizes(out)[0]
            mark = LayerMark(out.with_suffix(".white.pdf"))
            image = render_overview(out, 0, size, selected=mark)
            region = (
                0.4 * size.width,
                0.4 * size.height,
                0.2 * size.width,
                0.2 * size.height,
            )
            detail = render_region(out, 0, size, region, 1, selected=mark)
            print(
                json.dumps([n, mode, digest(image), digest(detail), cache.fallbacks]),
                flush=True,
            )
