import sys, os, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
start = Path.cwd()
from plancheck.gui.backend import page_sizes, render_region
from pathlib import Path
import subprocess as sp, time, statistics as st
from PySide6.QtGui import QImage

inputs = [Path(arg).resolve() for arg in sys.argv[1:]]
for i, f in enumerate(inputs):
    with tempfile.TemporaryDirectory() as h:
        os.chdir(h)
        s = page_sizes(f)[0]
        w, h = s.width, s.height
        times = [[], [], []]

        def pc():
            if not render_region(f, 0, s, (0, 0, w, h), 1599.999999 / max(w, h)).save(
                "pc.png"
            ):
                raise IOError("PNG")

        ops = [
            pc,
            lambda: sp.run(
                ["pdftoppm", "-singlefile", "-scale-to", "1600", "-png", f, "pop"],
                check=True,
            ),
            lambda: sp.run(
                [
                    "mutool",
                    "draw",
                    "-q",
                    "-o",
                    "mu.png",
                    "-w",
                    "1600",
                    "-h",
                    "1600",
                    f,
                    "1",
                ],
                check=True,
            ),
        ]
        for k in range(3):
            for j in range(3):
                a = (k + j) % 3
                t = time.monotonic()
                ops[a]()
                times[a].append(round(1000 * (time.monotonic() - t)))
        print(
            i + 1,
            *[st.median(v) for v in times],
            *[QImage(x + ".png").size().toTuple() for x in ("pc", "pop", "mu")],
            times,
            flush=True,
        )
        os.chdir(start)
