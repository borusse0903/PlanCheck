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
    print(json.dumps([j, label, t, returned, stable - t, gap, frames]), flush=True)


for j in range(5):
    wait("pair", lambda: [w.set_file(k, files[n]) for k, n in enumerate([9, 3])])
    c = cs[0]
    w._set_hand(False)
    pts = json.load(open("p512/probe10.json"))
    pos = pts[0]["position"]
    for label, point in [
        ("immediate", pos),
        ("different", next(x["position"] for x in pts if x["position"] != pos)),
        ("repeat", next(x["position"] for x in pts if x["position"] != pos)),
    ]:
        wait(
            label,
            lambda: w._pick_plan_element(0, point, 0.6),
            lambda: not w.analysis.active and not w.analysis.waiting and c.is_sharp(),
        )
    w.sync.setChecked(True)
    wait("sync", lambda: c.set_view(5, QPointF(0.45, 0.5)))
    wait("resize", lambda: w.resize(1180 + 10 * j, 820))
    layer = next(l for l in w.plans[0].layers if l.visible)
    group = [(0, layer)]
    wait("trash", lambda: w._toggle_layer_removal(group, True))
    for k in range(2):
        wait("global", w._toggle_all_layer_previews)
        assert not w._visible(group)
    wait("restore", lambda: w._toggle_layer_removal(group, False))
    assert w._visible(group)
    wait("burst", lambda: [w._set_layer_previews(group, k % 2 == 1) for k in range(10)])
    wait("reset", w._new_comparison, lambda: not w.jobs.busy)
w.close()
