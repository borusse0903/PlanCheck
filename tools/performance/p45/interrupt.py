"""Measure request to worker and first completed paint from committed state."""

from pathlib import Path
import tempfile, time, json, sys
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QSettings, QCoreApplication, QEvent, QPointF
from plancheck.gui.app import Window
from plancheck.gui.preview import Canvas

clock = time.perf_counter
app = QApplication([])
files = sorted(Path("p2/01-Originale").resolve().glob("*.pdf"))
orig = Canvas.paintEvent
frames = []


def painted(self, e):
    orig(self, e)
    if self is c:
        frames.append(
            (
                clock(),
                self.document_revision,
                self.selected is not None,
                self.is_sharp(),
            )
        )


Canvas.paintEvent = painted


def pump(done):
    last = t = clock()
    worst = 0
    while not done():
        app.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        now = clock()
        worst = max(worst, now - last)
        last = now
        if errors:
            raise RuntimeError(errors)
        if now - t > 480:
            raise TimeoutError()
        time.sleep(0.005)
    return worst


for i in map(int, sys.argv[1:]):
    for label in ("layer", "pick"):
        with tempfile.TemporaryDirectory() as d:
            w = Window(QSettings(d + "/x.ini", QSettings.IniFormat))
            errors = []
            w._error = lambda *args: errors.append(str(args))
            c = w.previews[0].canvas
            w.show()
            w.set_file(0, files[i - 1])
            pump(lambda: w.plans[0] and c.is_sharp())
            w._set_hand(False)
            w._prepare_plan_selection(0)
            start = clock()
            pump(lambda: clock() - start > 0.5)
            layer = next(x for x in w.plans[0].layers if x.visible)
            position = json.load(open(f"p512/probe{i}.json"))[0]["position"]
            workers = []
            call = w.analysis.worker.call

            def measured(op, *a, **kw):
                before = clock()
                try:
                    return call(op, *a, **kw)
                finally:
                    workers.append((op, before, clock()))

            w.analysis.worker.call = measured
            active = bool(w.analysis.active)
            frames.clear()
            rev = c.document_revision
            t = clock()
            if label == "layer":
                w._set_layer_previews([(0, layer)], False)
                gap = pump(lambda: frames and frames[-1][1] > rev and frames[-1][3])
            else:
                w._pick_plan_element(0, position, 0.6)
                gap = pump(
                    lambda: frames
                    and frames[-1][2]
                    and frames[-1][3]
                    and not w.analysis.active
                )
            print(
                json.dumps([i, label, active, t, clock() - t, gap, frames, workers]),
                flush=True,
            )
            w.close()
            pump(lambda: not w.isVisible() and not w.jobs.busy)
