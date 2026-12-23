"""Xvfb-only optional smoke test. Never capture the user's desktop."""

import sys, time, hashlib, tempfile, json
from pathlib import Path
from PySide6.QtCore import QSettings, QPoint, QPointF, QTimer
from PySide6.QtWidgets import QApplication
from plancheck.gui.app import Window

if "--isolated-xvfb" not in sys.argv:
    raise SystemExit("Dedicated Xvfb display required")
app = QApplication([])
if app.platformName() != "xcb":
    raise SystemExit("Requires xcb")
tmp = tempfile.TemporaryDirectory()
w = Window(QSettings(tmp.name + "/s.ini", QSettings.IniFormat))
w.show()
c = w.previews[0].canvas
clock = time.monotonic
errors = []
w._error = lambda *args: errors.append(str(args))


def wait(fn):
    start = clock()
    while not fn():
        app.processEvents()
        if errors:
            raise RuntimeError(errors)
        if clock() - start > 300:
            raise TimeoutError()
        time.sleep(0.005)


def digest(widget):
    point = widget.mapToGlobal(QPoint(0, 0))
    image = (
        widget.screen()
        .grabWindow(0, point.x(), point.y(), widget.width(), widget.height())
        .toImage()
    )
    assert not image.isNull()
    return hashlib.sha256(image.constBits()).digest()


for sheet in (10, 5, 9):
    w.set_file(0, sorted(Path("pdf").resolve().glob("*.pdf"))[sheet - 1])
    wait(lambda: w.plans[0] and c.is_sharp() and not w.pending_layers)
    app.processEvents()
    group, eye, _, _ = next(
        item
        for item in w.layer_eyes.values()
        if item[1].isEnabled() and w._visible(item[0])
    )
    w.layers.scroll.ensureWidgetVisible(eye)
    app.processEvents()
    before = digest(eye)
    plan = digest(c)
    rev = c.document_revision
    t = clock()
    eye.click()
    wait(lambda: digest(eye) != before)
    seen = clock() - t
    wait(lambda: c.document_revision > rev and c.is_sharp() and not w.pending_layers)
    app.processEvents()
    print(json.dumps([sheet, seen, clock() - t, digest(c) != plan]), flush=True)
    # New input while a fresh filter is running. Abort a real pending job.
    w._toggle_all_layer_previews()
    wait(lambda: not w.pending_layers)
    w._toggle_all_layer_previews()
    start = clock()
    wait(lambda: clock() - start > 0.12)
    c.set_view(3, QPointF(0.45, 0.5))
    QTimer.singleShot(
        100, lambda: app.activeModalWidget() and app.activeModalWidget().reject()
    )
    w.configure()
    w._set_layer_previews(group, True)
    wait(lambda: not w.pending_layers and c.is_sharp() and not w.documents.active)
    assert w._visible(group)
    w._new_comparison()
    wait(lambda: not w.jobs.busy)
w.close()
