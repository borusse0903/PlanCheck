"""Measure a fresh Qt window through a sharp paint of the requested revision."""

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
        frames.append(
            [clock(), cs.index(self), self.is_sharp(), self.document_revision]
        )


Canvas.paintEvent = observe
files = sorted(Path("p2/01-Originale").resolve().glob("*.pdf"))


def wait(
    label,
    fn,
    done=lambda: w.plans[0] and cs[0].is_sharp() and not w.pending_layers,
):
    t = prev = clock()
    frames.clear()
    gap = 0
    calls.clear()
    starts.clear()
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
        if (
            done()
            and (
                label not in ("cold", "back", "repeat") or cs[0].document_revision > rev
            )
            and any(f[2] and f[3] == cs[0].document_revision for f in frames)
        ):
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
            dict(
                sheet=j,
                state=label,
                returned=returned,
                first=frames[0][0] - t,
                total=stable - t,
                ts=t,
                calls=calls,
                queue=[a - t for a in starts],
                gap=gap,
                rss=memory,
                hits=w.layer_hits,
                fallback=w.layer_fallbacks,
                paints=len(frames),
            )
        ),
        flush=True,
    )


calls = []
starts = []
call = w.documents.worker.call


def observe_call(op, *args, **kw):
    before = clock()
    try:
        return call(op, *args, **kw)
    finally:
        calls.append([op, before, clock() - before])


w.documents.worker.call = observe_call
submit = w.documents.submit


def observe_submit(key, run, ready, *args, **kwargs):
    def begin():
        starts.append(clock())
        return run()

    return submit(key, begin, ready, *args, **kwargs)


w.documents.submit = observe_submit
j = int(sys.argv[1])
c = cs[0]
wait("open", lambda: w.set_file(0, files[j - 1]))
layer = next(x for x in w.plans[0].layers if x.visible)
for label, visible in [("cold", False), ("back", True), ("repeat", False)]:
    rev = c.document_revision
    wait(label, lambda: w._set_layer_previews([(0, layer)], visible))
    assert w._visible([(0, layer)]) == visible
wait("zoom", lambda: c.set_view(2, QPointF(0.45, 0.5)))
wait("pan", lambda: c.set_view(2, QPointF(0.55, 0.5)))
w.close()
end = clock() + 90
while w.isVisible() or w.jobs.busy:
    app.processEvents()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    assert clock() < end
    time.sleep(0.005)
assert w.jobs.pool.waitForDone(5000)
