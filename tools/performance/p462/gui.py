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


from PySide6.QtCore import QTimer, QObject


class EyeObserver(QObject):
    def eventFilter(self, obj, event):
        if event.type() == QEvent.Paint and obj.objectName().startswith("layerEye_"):
            eye.append(clock())
        return False


eye = []
observer = EyeObserver()
app.installEventFilter(observer)
ticks = []
timer = QTimer()
timer.timeout.connect(lambda: ticks.append(clock()))
timer.start(16)


def wait(
    label,
    fn,
    done=lambda: w.plans[0] and cs[0].is_sharp() and not w.pending_layers,
):
    t = prev = clock()
    eye.clear()
    ticks.clear()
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
    if sys.platform == "win32":
        import psutil
        memory = psutil.Process().memory_info().rss // 1024
    else:
        memory = int(Path("/proc/self/statm").read_text().split()[1]) * 4
    print(
        json.dumps(
            dict(
                sheet=j,
                state=label,
                returned=returned,
                ticks=[round((b - a) * 1000, 2) for a, b in zip([t] + ticks, ticks)],
                eye=eye[0] - t if eye else None,
                updated=next(
                    (x[0] - t for x in frames if x[3] == cs[0].document_revision), None
                ),
                cache=len(w.layer_cache),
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
import os
if os.getenv("MODE") == "all":
    wait("fresh_global", w._toggle_all_layer_previews)
    wait("fresh_return", w._toggle_all_layer_previews)
else:
    for label, visible in [("cold", False), ("back", True), ("repeat", False)]:
        rev = c.document_revision
        wait(label, lambda: w._set_layer_previews([(0, layer)], visible))
        assert w._visible([(0, layer)]) == visible
    wait("zoom", lambda: c.set_view(2, QPointF(0.45, 0.5)))
    wait("pan", lambda: c.set_view(2, QPointF(0.55, 0.5)))
    wait("restore", lambda: w._set_layer_previews([(0, layer)], True))
    if not all(w._layer_eye_values()):
        wait("enable", w._toggle_all_layer_previews)
    wait("global", w._toggle_all_layer_previews)
    assert not any(w._layer_eye_values())
    wait("show", w._toggle_all_layer_previews)
    assert all(w._layer_eye_values())
    active = [x for x in w.plans[0].layers if x.visible]
    if len(active) > 2:
        wait("pair", lambda: w._set_layer_previews([(0, x) for x in active[:2]], False))
        assert not any(w._visible([(0,x)]) for x in active[:2])
w.close()
end = clock() + 90
while w.isVisible() or w.jobs.busy:
    app.processEvents()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    assert clock() < end
    time.sleep(0.005)
assert w.jobs.pool.waitForDone(5000)
