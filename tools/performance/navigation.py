"""Log local navigation timing without storing drawings, text or file paths."""
import json
from pathlib import Path
import subprocess
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from PySide6.QtCore import QEvent, QObject, QSettings, QTimer
from PySide6.QtWidgets import QApplication
from plancheck.gui.app import Window
from probe import describe


def metadata(app):
    info = describe()
    project = Path(__file__).resolve().parents[2] / "pyproject.toml"
    if project.exists():
        import tomllib
        info["plancheck"] = tomllib.loads(project.read_text(encoding="utf-8"))["project"]["version"]
    try:
        info["commit"] = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=Path(__file__).resolve().parents[2],
            timeout=3, stderr=subprocess.DEVNULL, text=True).strip()
    except (OSError, subprocess.SubprocessError):
        info["commit"] = None
    info["screens"] = [
        [s.size().width(), s.size().height(), s.devicePixelRatio(), s.refreshRate()]
        for s in app.screens()
    ]
    return info


class Trace(QObject):
    def __init__(self, window, output):
        super().__init__(window)
        self.stream = output
        self.start = time.perf_counter()
        self.views = [v.canvas for v in (*window.previews, window.result)]
        for canvas in self.views:
            canvas.installEventFilter(self)
        self.paint = {}
        self.layer_state = None
        self.last_sample = self.last = self.start
        self.timer = QTimer(self, interval=16)
        self.timer.timeout.connect(self.tick)
        self.timer.start()

    def tick(self):
        now = time.perf_counter()
        win = self.parent()
        state = (tuple(win.layer_preview_revision), tuple(sorted(win.pending_layers)),
                 win.layer_hits, win.layer_fallbacks, win.documents.started)
        if state != self.layer_state:
            self.layer_state = state
            print(json.dumps(dict(event="layers", t=now-self.start, revisions=state[0],
                                  pending=state[1], hits=state[2], fallbacks=state[3],
                                  started=state[4])), file=self.stream)
        if now - self.last > .050:
            self.write("gap", None, now - self.last)
        if now - self.last_sample >= 1:
            self.write("sample", None)
            self.last_sample = now
        self.last = now

    def write(self, event, canvas, duration=None):
        row = dict(t=time.perf_counter()-self.start, event=event)
        if event == "sample":
            row.update(cpu_seconds=time.process_time(), pending=len(self.parent().jobs._callbacks))
            try:
                import psutil
                proc = psutil.Process()
                row["rss"] = proc.memory_info().rss
                row["children"] = len(proc.children(recursive=True))
            except ImportError:
                pass
            except psutil.Error:
                row["sample_error"] = True
        if event == "Paint":
            previous = self.paint.get(canvas)
            self.paint[canvas] = row["t"]
            if previous is not None:
                row["paint_interval"] = row["t"] - previous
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
        print(json.dumps(dict(event="system", **metadata(app))), file=output)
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
