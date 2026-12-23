"""Private root; stable latency to paint and readiness during two-document work."""

import time, sys, json, tempfile
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QSettings, QPointF, QCoreApplication, QEvent
from plancheck.gui.app import Window
from plancheck.gui.preview import Canvas

clock = time.perf_counter
app = QApplication([])
tmp = tempfile.TemporaryDirectory()
w = Window(QSettings(tmp.name + "/settings.ini", QSettings.IniFormat))
w.show()
errors = []
w._error = lambda *args: errors.append(str(args))
cs = [p.canvas for p in w.previews]
paint = Canvas.paintEvent
frames = []


def observe(self, event):
    paint(self, event)
    if self in cs and self.sizes:
        frames.append([clock(), cs.index(self), self.is_sharp()])


Canvas.paintEvent = observe
files = sorted(Path("p2/01-Originale").resolve().glob("*.pdf"))


def wait(
    label,
    fn,
    done=lambda: all(w.plans)
    and all(c.is_sharp() for c in cs)
    and not w.pending_layers,
):
    t = prev = clock()
    frames.clear()
    gap = 0
    fn()
    returned = clock() - t
    stable = None
    while True:
        app.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        now = clock()
        gap = max(gap, now - prev)
        prev = now
        if errors:
            raise RuntimeError(errors)
        if done():
            if stable is None:
                stable = now
            if now - stable > 0.05:
                break
        else:
            stable = None
        if now - t > 400:
            raise TimeoutError(label)
        time.sleep(0.005)
    memory = int(Path("/proc/self/statm").read_text().split()[1]) * 4
    print(
        json.dumps(
            [
                j,
                label,
                t,
                returned,
                stable - t,
                gap,
                frames,
                memory,
                w.layer_hits,
                w.layer_fallbacks,
                len(w.layer_cache),
            ]
        ),
        flush=True,
    )


import gc, os
import tracemalloc
import pypdfium2 as pdfium
from PySide6.QtCore import QTimer


def sample(label):
    files = list(Path(w.workspace.name).glob("*"))
    obj = gc.get_objects()
    stats = {}
    for pid in [os.getpid()] + [
        lane.worker.process.pid
        for lane in (w.documents, w.analysis)
        if lane.worker.process
    ]:
        d = Path("/proc") / str(pid)
        try:
            mem = {
                k: int(v.split()[0])
                for k, v in (
                    line.split(":", 1)
                    for line in (d / "smaps_rollup").read_text().splitlines()[1:]
                )
            }
            stats[pid] = [
                mem["Rss"],
                mem["Pss"],
                mem["Private_Clean"] + mem["Private_Dirty"],
                len(list((d / "fd").iterdir())),
            ]
        except OSError:
            pass
    print(
        json.dumps(
            dict(
                j=j,
                label=label,
                processes=stats,
                widgets=len(app.allWidgets()),
                pages=sum(isinstance(o, pdfium.PdfPage) for o in obj),
                docs=sum(isinstance(o, pdfium.PdfDocument) for o in obj),
                heap=tracemalloc.get_traced_memory(),
                cache=sum(c.tile_cache.bytes_used for c in cs),
                tmp=sum(f.stat().st_size for f in files if f.is_file()),
                files=len(files),
                entries=len(w.layer_cache),
                tasks=len(w.jobs._callbacks),
            )
        ),
        file=log,
        flush=True,
    )


def idle(seconds):
    until = clock() + seconds
    while clock() < until:
        app.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        time.sleep(0.01)


import os

mode = sys.argv[1]
log = open(mode + ".memory", "w")
start = clock()
if mode == "memory":
    tracemalloc.start(1)
j = 0
while j < 20 if mode == "memory" else clock() - start < 1800:
    if mode == "memory":
        pair = (
            [(9,)] * 5
            + [(4,)] * 5
            + [(9, 3)] * 5
            + [(i, i + 1) for i in range(0, 10, 2)]
        )[j]
    else:
        pair = [(9, 3), (4, 8), (0, 7), (2, 5), (6, 1)][j % 5]

    def ready():
        return (
            all(w.plans[k] and cs[k].is_sharp() for k in range(len(pair)))
            and not w.pending_layers
        )

    wait("load", lambda: [w.set_file(k, files[n]) for k, n in enumerate(pair)], ready)
    sample("loaded")
    c = cs[0]
    group = [(0, next(l for l in w.plans[0].layers if l.visible))]
    if mode == "normal":
        w.sync.setChecked(True)
        idle(1.5)
        wait("zoom", lambda: c.set_view(3, QPointF(0.45, 0.5)), ready)
        idle(1)
        wait("pan", lambda: c.set_view(3, QPointF(0.55, 0.5)), ready)
        idle(1)
        wait("off", lambda: w._set_layer_previews(group, False), ready)
        idle(1)
        wait("on", lambda: w._set_layer_previews(group, True), ready)
        if j % 5 == 0:
            wait("global", w._toggle_all_layer_previews, ready)
            wait("global", w._toggle_all_layer_previews, ready)
        idle(1.5)
    elif j in (0, 10):
        for k in range(100):
            wait("repeat", lambda: w._set_layer_previews(group, bool(k % 2)), ready)
    sample("active")
    wait("reset", w._new_comparison, lambda: not w.jobs.busy)
    idle(0.25)
    sample("reset")
    j += 1
w.close()
