"""Private diagnostic A/B. First argument is the absolute directory containing original files."""

import time, sys, json, random
from pathlib import Path
from types import SimpleNamespace
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QPointF
from PySide6.QtGui import QImage
from plancheck.gui.backend import _draw_selected_lines, page_sizes
from plancheck.gui.jobs import Jobs
from plancheck.gui.preview import Canvas

clock = time.perf_counter
app = QApplication([])
rng = random.Random(45)
image = QImage(1024, 768, QImage.Format.Format_RGB32)
pos = SimpleNamespace(to_page=lambda x, y: (x, y))
line = SimpleNamespace(
    segments=[
        (
            (rng.randrange(950), rng.randrange(700)),
            (rng.randrange(950), rng.randrange(700)),
        )
        for _ in range(500)
    ],
    stroke_paints=[],
)
for j in range(6):
    for halo in [j % 2, 1 - j % 2]:
        image.fill(0xFFFFFFFF)
        t = clock()
        cpu = time.process_time()
        _draw_selected_lines(image, pos, line, (230, 0, 0), halo)
        print(
            json.dumps(["halo", j, halo, clock() - t, time.process_time() - cpu]),
            flush=True,
        )
files = sorted(Path(sys.argv[1]).glob("*.pdf"))
for i in map(int, sys.argv[2:]):
    for j in range(5):
        configs = ["default", "off", "48MiB"]
        rng.shuffle(configs)
        for label in configs:
            c = Canvas(Jobs())
            c.resize(800, 580)
            c.show()
            if label == "off":
                c.prefetch_timer.blockSignals(True)
            if label == "48MiB":
                c.tile_cache.budget = 48 * 1024**2
            c.set_document(files[i - 1], page_sizes(files[i - 1]))

            def wait():
                t = clock()
                app.processEvents()
                while not c.is_sharp() or c.jobs.busy:
                    app.processEvents()
                    time.sleep(0.003)
                    if clock() - t > 180:
                        raise TimeoutError()
                return clock() - t

            opening = wait()
            times = []
            for x in [0.5, 0.63, 0.75, 0.63, 0.5]:
                c.set_view(5, QPointF(x, 0.5))
                times.append(wait())
                end = clock() + 0.35
                while clock() < end:
                    app.processEvents()
                    time.sleep(0.005)
            print(
                json.dumps(
                    ["cache", i, j, label, opening, times, c.tile_cache.bytes_used]
                ),
                flush=True,
            )
            c.set_document(None)
            while c.jobs.busy:
                app.processEvents()
            c.close()
            c.deleteLater()
