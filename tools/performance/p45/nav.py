"""Offscreen. Measures Qt paint callbacks, not monitor presentation."""

import sys, time, json, resource
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QPointF
from plancheck.gui import preview
from plancheck.gui.jobs import Jobs
from plancheck.gui.backend import page_sizes

clock = time.perf_counter
app = QApplication([])
events = []
original = preview.render_tiles


def tiles(*args, **kwargs):
    boxes = args[3]
    requested = sum((r - l) * (b - t) for l, t, r, b in boxes)
    union = (max(b[2] for b in boxes) - min(b[0] for b in boxes)) * (
        max(b[3] for b in boxes) - min(b[1] for b in boxes)
    )
    t = clock()
    res = ()
    try:
        res = original(*args, **kwargs)
        return res
    finally:
        events.append([t, clock() - t, len(boxes), requested, union, len(res)])


preview.render_tiles = tiles


class View(preview.Canvas):
    def paintEvent(self, e):
        super().paintEvent(e)
        if self.sizes:
            frames.append([clock(), self.is_sharp()])


frames = []
c = View(Jobs())
c.resize(800, 580)
c.show()
c.failed.connect(lambda msg: print(msg, file=sys.stderr))


def run(name, seq):
    frames.clear()
    events.clear()
    gaps = []
    start = last = clock()

    def tick():
        nonlocal last
        app.processEvents()
        now = clock()
        gaps.append(now - last)
        last = now
        if now - start > 160:
            raise TimeoutError(name)
        time.sleep(0.004)

    for z, x, y in seq:
        if z:
            c.set_view(z, QPointF(x, y))
        else:
            c.set_document(f, page_sizes(f))
        action = clock()
        tick()
        while len(seq) > 1 and clock() - action < 0.034:
            tick()
    while not (c.is_sharp() and not c.jobs.busy):
        tick()
    tick()
    print(
        json.dumps(
            [
                i,
                j,
                name,
                start,
                action - start,
                last - start,
                max(gaps),
                frames,
                events,
                c.tile_cache.bytes_used,
                resource.getrusage(0).ru_maxrss,
            ]
        ),
        flush=True,
    )


files = sorted(Path(sys.argv[1]).glob("*.pdf"))
for j in range(1, int(sys.argv[2]) + 1):
    for i in map(int, sys.argv[3:]):
        f = files[i - 1]
        run("open", [(0, 0, 0)])
        run("zoom", [(3, 0.5, 0.5)])
        for label in ("pan", "return", "warm"):
            run(
                label,
                [
                    (3, 0.5 + 0.009 * k, 0.5 + 0.003 * k)
                    for k in (range(20, -1, -1) if label == "return" else range(21))
                ],
            )
        run(
            "reverse",
            [
                (3, 0.5 + 0.008 * k, 0.5)
                for k in [20, 15, 10, 5, 0, 5, 10, 15, 20, 10, 0]
            ],
        )
        run("all", [(z, 0.5, 0.5) for z in c.ZOOM_LEVELS])
        run("back", [(z, 0.5, 0.5) for z in reversed(c.ZOOM_LEVELS) if z >= 1])
        c.set_document(None)
        app.processEvents()
