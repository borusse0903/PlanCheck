"""Offline diagnostic for the production selection worker, no document data in output."""
import json
from pathlib import Path
import platform
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from PySide6.QtWidgets import QApplication, QFileDialog
from plancheck.gui.process_lane import Worker


def measure(path, log):
    worker = Worker()
    try:
        for operation, args in [('prepare', (0,)), *[('pick', (0, (.5, .5), .6))] * 21]:
            start = time.perf_counter()
            result = worker.call(operation, path, *args)
            log(operation, time.perf_counter() - start, result is not None)
    finally:
        worker.stop(close=True)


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
            def log(operation, seconds, hit):
                print(json.dumps(dict(document=index, operation=operation, seconds=seconds, hit=hit)),
                      file=stream, flush=True)

            try:
                measure(Path(path), log)
            except Exception as error:
                log(type(error).__name__, None, None)


if __name__ == "__main__":
    main()
