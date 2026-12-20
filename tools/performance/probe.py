"""Offline diagnostic for the PlanCheck canvas. Run in a separate process."""

import argparse
import importlib.metadata
import json
import os
import platform
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
clock = time.perf_counter


def describe():
    data = dict(
        os=platform.platform(),
        cpu=platform.processor(),
        logical=os.cpu_count(),
        python=platform.python_version(),
        versions={
            name: importlib.metadata.version(name)
            for name in ("PySide6-Essentials", "pypdfium2", "pikepdf", "shapely")
        },
    )
    if sys.platform == "win32":
        try:
            cmd = (
                "[pscustomobject]@{ram=(Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory;"
                "gpu=(Get-CimInstance Win32_VideoController).Name;"
                "cpu=(Get-CimInstance Win32_Processor).Name}|ConvertTo-Json -Compress"
            )
            data["hardware"] = json.loads(
                subprocess.check_output(
                    ["powershell.exe", "-NoProfile", "-Command", cmd], timeout=15
                )
            )
        except (OSError, ValueError, subprocess.SubprocessError):
            data["hardware"] = None
    return data


def summary(samples):
    return dict(
        n=len(samples),
        median=statistics.median(samples),
        maximum=max(samples),
        p95=(
            statistics.quantiles(samples, n=100, method="inclusive")[94]
            if len(samples) >= 20
            else None
        ),
    )


def run():
    from PySide6.QtWidgets import QApplication, QFileDialog
    from PySide6.QtCore import QPointF
    from plancheck.gui import preview, backend
    from plancheck.gui.jobs import Jobs

    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="*", type=Path)
    parser.add_argument("--analysis", action="store_true")
    parser.add_argument("--runs", type=int, default=3)
    args = parser.parse_args()
    app = QApplication([])
    files = args.files or list(
        map(
            Path,
            QFileDialog.getOpenFileNames(None, "PDF auswählen", "", "PDF (*.pdf)")[0],
        )
    )
    if not files:
        return
    out = Path.cwd() / f"diagnose-{time.time_ns()}.jsonl"
    print(out, flush=True)
    stream = out.open("x", encoding="utf8")

    def emit(**kw):
        print(json.dumps(kw), file=stream, flush=True)

    emit(**describe(), analysis=args.analysis, platform_plugin=app.platformName())
    jobs = Jobs()
    paints = []

    class Monitor(preview.Canvas):
        def paintEvent(self, event):
            super().paintEvent(event)
            paints.append(clock())

    canvas = Monitor(jobs)
    canvas.resize(1024, 768)
    canvas.show()
    app.processEvents()
    counts = [0, 0]
    for index, key in enumerate(("render_overview", "render_tiles")):
        fn = getattr(preview, key)

        def counted(*a, original=fn, idx=index, **kw):
            counts[idx] += 1
            return original(*a, **kw)

        setattr(preview, key, counted)

    def measure(label, action, ready, sequence=()):
        paints.clear()
        before = counts.copy()
        cpu = time.process_time()
        start = prev = clock()
        gaps = []
        action()
        pending = iter(sequence)
        event = next(pending, None)
        due = start
        while True:
            if event is not None and clock() >= due:
                event()
                event = next(pending, None)
                due += 0.025
            app.processEvents()
            now = clock()
            gaps.append((now - prev) * 1000)
            prev = now
            if event is None and ready():
                break
            if now - start > 240:
                raise TimeoutError(label)
            time.sleep(0.003)
        emit(
            plan=number,
            run=cycle,
            task=label,
            ms=(now - start) * 1000,
            cpu_ms=(time.process_time() - cpu) * 1000,
            pump_ms=summary(gaps),
            paint_ms=[round((p - start) * 1000, 2) for p in paints],
            overview=counts[0] - before[0],
            tiles=counts[1] - before[1],
            cache_bytes=canvas.tile_cache.bytes_used,
        )

    for number, path in enumerate(files, 1):
        for cycle in range(1, args.runs + 1):
            measure(
                "open",
                lambda: canvas.set_document(path, backend.page_sizes(path)),
                canvas.is_sharp,
            )
            if args.analysis:
                from plancheck.gui.picking import prepare_selection

                def complete(value, error):
                    emit(plan=number, run=cycle, preparation_ok=error is None)

                jobs.start(lambda: prepare_selection(path, 0), complete)
            for label, direction in (("zoom", 1), ("return", -1), ("repeat", 1)):
                measure(label, lambda: canvas.step_zoom(direction), canvas.is_sharp)
            measure(
                "burst",
                lambda: None,
                canvas.is_sharp,
                [
                    lambda d=d: canvas.step_zoom(d)
                    for d in [1] * 5 + [-1] * 3 + [1, -1] * 6
                ],
            )

            def move(x):
                canvas.set_view(canvas.zoom, QPointF(x, 0.5))

            for name in ("pan", "pan_repeat"):
                measure(
                    name,
                    lambda: None,
                    canvas.is_sharp,
                    [
                        lambda x=x: move(x)
                        for x in [0.35 + i * 0.015 for i in range(21)]
                    ],
                )
            measure("drain", lambda: None, lambda: not jobs.busy)
    jobs.pool.waitForDone()
    stream.close()


if __name__ == "__main__":
    run()
