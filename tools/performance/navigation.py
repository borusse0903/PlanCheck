"""Log local navigation timing without storing drawings, text or file paths."""
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from PySide6.QtCore import QEvent, QObject, QSettings, QTimer
from PySide6.QtWidgets import QApplication
from plancheck.gui.app import Window


class Trace(QObject):
    def __init__(self, window, output):
        super().__init__(window)
        self.stream = output
        self.start = time.perf_counter()
        self.views = [v.canvas for v in (*window.previews, window.result)]
        for canvas in self.views:
            canvas.installEventFilter(self)
        self.last = self.start
        self.timer = QTimer(self, interval=16)
        self.timer.timeout.connect(self.tick)
        self.timer.start()

    def tick(self):
        now = time.perf_counter()
        if now - self.last > .050:
            self.write("gap", None, now - self.last)
        self.last = now

    def write(self, event, canvas, duration=None):
        row = dict(t=time.perf_counter()-self.start, event=event)
        if duration is not None:
            row["interval"] = duration
        if canvas is not None:
            row.update(view=self.views.index(canvas), zoom=canvas.zoom,
                       revision=canvas.document_revision, rendering=canvas.rendering,
                       sharp=canvas.is_sharp(), cache=canvas.tile_cache.bytes_used,
                       dpr=canvas.devicePixelRatioF())
        print(json.dumps(row), file=self.stream)

    def eventFilter(self, obj, event):
        kind = event.type()
        if kind in (QEvent.Type.Paint, QEvent.Type.Wheel, QEvent.Type.Resize,
                    QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease):
            self.write(kind.name, obj)
        elif kind == QEvent.Type.MouseMove and obj.drag is not None:
            self.write("drag", obj)
        return False


def main():
    app = QApplication([])
    path = Path.home() / f"PlanCheck-Navigation-{time.time_ns()}.jsonl"
    print(path, flush=True)
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as folder, path.open("x", encoding="utf-8") as output:
        win = Window(QSettings(str(Path(folder)/"test.ini"), QSettings.IniFormat))
        trace = Trace(win, output)
        win.show()
        for index, name in enumerate(sys.argv[1:3]):
            win.set_file(index, Path(name).resolve(strict=True))
        result = app.exec()
        trace.timer.stop()
        for canvas in trace.views:
            canvas.removeEventFilter(trace)
        return result


if __name__ == "__main__":
    sys.exit(main())
