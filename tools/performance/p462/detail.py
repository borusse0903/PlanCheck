"""Private full-sheet and detail pixels. Compare hashes across two revisions."""

from pathlib import Path
import tempfile, sys, json, hashlib
import subprocess
from concurrent.futures import ThreadPoolExecutor


def collect(sheet):
    return subprocess.check_output([sys.executable, __file__, sys.argv[1], sheet])


if len(sys.argv) > 3:
    with ThreadPoolExecutor(max_workers=3) as pool:
        for chunk in pool.map(collect, sys.argv[2:]):
            sys.stdout.buffer.write(chunk)
            sys.stdout.buffer.flush()
    sys.exit(0)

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
            fit = min(960 / size.width, 600 / size.height)
            for zoom in (.3, 1, 5, 25):
                scale = fit * zoom
                dx, dy = min(size.width, 480 / scale), min(size.height, 320 / scale)
                region = ((size.width - dx) / 2, (size.height - dy) / 2, dx, dy)
                image = render_region(out, 0, size, region, scale, selected=mark)
                print(json.dumps([n, mode, zoom, digest(image)]), flush=True)
