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


start = clock()
j = 0
while clock() - start < 1800 or j < 5:
    pair = [(9, 3), (4, 8), (0, 7), (6, 9), (3, 0)][j % 5]
    wait("pair", lambda: [w.set_file(k, files[n]) for k, n in enumerate(pair)])
    w.sync.setChecked(True)
    c = cs[0]
    group = [(0, next(l for l in w.plans[0].layers if l.visible))]

    def zoom_off():
        w._set_layer_previews(group, False)
        c.set_view(2, QPointF(0.45, 0.5))

    wait("zoom_off", zoom_off)
    assert not w._visible(group)
    wait("restore", lambda: w._set_layer_previews(group, True))
    wait("burst", lambda: [w._set_layer_previews(group, k % 2 == 1) for k in range(20)])
    assert w._visible(group)
    wait("trash", lambda: w._toggle_layer_removal(group, True))
    for k in range(2):
        wait("global", w._toggle_all_layer_previews)
        assert not w._visible(group)
    wait("recover", lambda: w._toggle_layer_removal(group, False))
    assert w._visible(group)
    for k in range(20):
        wait("cached", lambda: w._set_layer_previews(group, k % 2 == 1))
        assert w._visible(group) == (k % 2 == 1)
    wait("reset", w._new_comparison, lambda: not w.jobs.busy)
    j += 1
w.close()
