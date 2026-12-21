"""Measure the production window locally without recording document data."""
import json
from collections import defaultdict
from threading import Lock
from pathlib import Path
import platform
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from PySide6.QtCore import QCoreApplication, QEvent, QSettings
from PySide6.QtWidgets import QApplication, QFileDialog
from plancheck.gui.app import Window

try:
    import psutil
except ImportError:
    psutil = None


def measure(app, path, log):
    with tempfile.TemporaryDirectory() as folder:
        win = Window(QSettings(str(Path(folder) / "probe.ini"), QSettings.IniFormat))
        win.show()
        canvas = win.previews[0].canvas
        errors = []
        win._error = lambda *_: errors.append(True)
        process = psutil.Process() if psutil else None
        clock = time.perf_counter

        durations = defaultdict(list)
        guard = Lock()
        call = win.analysis.worker.call

        def observe_worker(operation, *args, **kwargs):
            start = clock()
            try:
                return call(operation, *args, **kwargs)
            finally:
                with guard:
                    durations[operation].append(clock()-start)

        win.analysis.worker.call = observe_worker
        applied = None
        original = canvas.select_object

        def observe(value):
            nonlocal applied
            applied = clock()
            return original(value)

        canvas.select_object = observe

        def step(name, action, done):
            nonlocal applied
            applied = None
            start = previous = clock()
            first = None
            peak = gap = sampled = 0
            cpus = {}
            action()
            while True:
                app.processEvents()
                QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
                now = clock()
                gap = max(gap, now-previous)
                previous = now
                if first is None and canvas.image is not None:
                    first = now-start
                if process and now-sampled >= .25:
                    sampled = now
                    rss = 0
                    try:
                        for member in [process, *process.children()]:
                            rss += member.memory_info().rss
                            cpus[member.pid] = sum(member.cpu_times()[:2])
                        peak = max(peak, rss)
                    except psutil.Error:
                        pass
                if errors or now-start > 900 or (win.closing and name != "close"):
                    raise RuntimeError()
                if done():
                    log(name, seconds=now-start, gap=gap, first_image=first if name == "open" else None,
                        applied=applied-start if applied is not None else None,
                        confirmed_hits=win._repeat_count, analysis_active=bool(win.analysis.active),
                        selected=canvas.selected is not None, rss_peak=peak or None,
                        process_cpu_total=sum(cpus.values()) if cpus else None,
                        submitted=win.analysis.started, dropped=win.analysis.skipped)
                    return
                time.sleep(.005)

        def click(name, position):
            hits = win._repeat_count
            step(name, lambda: win._pick_plan_element(0, position, .6),
                 lambda: (win._repeat_count > hits or not win.analysis.active) and canvas.is_sharp())

        try:
            step("open", lambda: win.set_file(0, path),
                 lambda: win.plans[0] and canvas.sizes and canvas.is_sharp())
            canvas.hand = False
            click("cold", (.5, .5))
            win._prepare_plan_selection(0)
            click("during_groups", (.5, .5))
            click("new_position", (.55, .55))
            win._prepare_plan_selection(0)
            step("finish_groups", lambda: None,
                 lambda: not win.selection_preparing)
            click("repeat", (.5, .5))
            for y in range(4):
                for x in range(5):
                    click("grid", ((x+.5)/5, (y+.5)/4))
            layer = next((v for v in win.plans[0].layers if v.visible), None)
            if layer:
                revision = canvas.document_revision
                step("switch", lambda: win._set_layer_previews([(0, layer)], False),
                     lambda: canvas.document_revision > revision and canvas.is_sharp())
                click("after_switch", (.5, .5))
        finally:
            errors.clear()
            step("close", win.close, lambda: not win.isVisible() and not win.jobs.busy)
            with guard:
                for operation, samples in sorted(durations.items()):
                    samples.sort()
                    log("worker_" + operation, count=len(samples), total=sum(samples),
                        maximum=max(samples), p95=samples[(95*len(samples)-1)//100],
                        above_50ms=sum(t > .05 for t in samples))


def main():
    app = QApplication([])
    paths = sys.argv[1:] or QFileDialog.getOpenFileNames(None, "Pläne auswählen", "", "PDF (*.pdf)")[0]
    if not paths:
        return
    report = Path.home() / f"PlanCheck-CAD-{time.time_ns()}.jsonl"
    print(report, flush=True)
    with report.open("x", encoding="utf-8") as stream:
        print(json.dumps(dict(system=platform.system(), python=platform.python_version())), file=stream)
        for index, path in enumerate(paths, 1):
            def log(operation, **data):
                print(json.dumps(dict(document=index, operation=operation, **data)), file=stream, flush=True)

            try:
                measure(app, Path(path).resolve(), log)
            except Exception as error:
                log(type(error).__name__)


if __name__ == "__main__":
    main()
