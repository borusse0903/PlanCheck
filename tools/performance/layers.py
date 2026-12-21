"""Private offline timing of frame protection and a synthetic layer switch."""
from functools import wraps
import json
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from PySide6.QtWidgets import QApplication, QFileDialog
from plancheck import plan_frame, preview_strokes
from plancheck.gui import frame_base
from plancheck.gui.backend import inspect_plan, page_sizes, render_overview
from navigation import metadata


def timed(obj, name, log):
    original = getattr(obj, name)

    @wraps(original)
    def measured(*args, **kwargs):
        start = time.perf_counter()
        cpu = time.process_time()
        try:
            return original(*args, **kwargs)
        finally:
            log(name, elapsed=time.perf_counter()-start, cpu=time.process_time()-cpu)

    setattr(obj, name, measured)


def main():
    app = QApplication([])
    paths = sys.argv[1:] or QFileDialog.getOpenFileNames(None, "Pläne auswählen", "", "PDF (*.pdf)")[0]
    if not paths:
        return
    report = Path.home() / f"PlanCheck-Ebenen-{time.time_ns()}.jsonl"
    print(report, flush=True)
    with report.open("x", encoding="utf-8") as stream:
        index, stage = 0, "system"

        def log(event, **data):
            print(json.dumps(dict(plan=index, stage=stage, event=event, **data)), file=stream, flush=True)

        log("system", **metadata(app))
        for obj, name in [(frame_base, "_build"), (frame_base, "detach_frames"),
                          (plan_frame, "preview_frames"), (preview_strokes, "rewrite_preview"),
                          (frame_base, "write_layer_preview"), (frame_base.FrameBases, "write")]:
            timed(obj, name, log)
        for index, name in enumerate(paths, 1):
            stage = "open"
            try:
                source = Path(name).resolve(strict=True)
                start = time.perf_counter()
                plan = inspect_plan(source)
                log("inspect", elapsed=time.perf_counter()-start, size=source.stat().st_size,
                    layers=len(plan.layers))
                if not plan.layers:
                    continue
                layer = next((v for v in plan.layers if v.visible), plan.layers[0])
                cache = frame_base.FrameBases()
                with tempfile.TemporaryDirectory() as folder:
                    for stage in ("cold", "warm"):
                        target = Path(folder) / (stage + ".pdf")
                        start = time.perf_counter()
                        cache.write(source, target, {layer.key: not layer.visible},
                                    frozenset(), "original", True)
                        before = time.perf_counter()
                        size = page_sizes(target)[0]
                        opened = time.perf_counter()
                        render_overview(target, 0, size)
                        end = time.perf_counter()
                        log("overview", total=end-start, reopen=opened-before,
                            render=end-opened, fallbacks=cache.fallbacks)
            except Exception as exc:
                log("error", category=type(exc).__name__)


if __name__ == "__main__":
    main()
