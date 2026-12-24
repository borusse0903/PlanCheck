"""Private tracing driver for existing Qt probes. No paths or labels recorded."""
import gc
import json
import runpy
import sys
import time
from pathlib import Path
from threading import get_ident, main_thread

from PySide6 import QtWidgets
from plancheck.gui import app, backend, preview, process_lane


def log(name, t, cpu):
    elapsed = time.perf_counter() - t
    if elapsed >= .01:
        print(json.dumps([name, t, elapsed, time.thread_time()-cpu,
                          get_ident() == main_thread().ident]), file=out, flush=True)


def watch(owner, name):
    fn = getattr(owner, name)

    def call(*args, **kwargs):
        t, cpu = time.perf_counter(), time.thread_time()
        try:
            return fn(*args, **kwargs)
        finally:
            log(name, t, cpu)
    setattr(owner, name, call)


class Traced(QtWidgets.QApplication):
    def __init__(self, *args):
        super().__init__(*args)
        if output.startswith("memory"):
            from allocator import observe
            self.observer = observe(self, "allocator.jsonl")

    def notify(self, target, event):
        t, cpu = time.perf_counter(), time.thread_time()
        try:
            return super().notify(target, event)
        finally:
            if time.perf_counter() - t > .02:
                log(type(target).__name__ + "/" + str(event.type().value), t, cpu)


def collection(phase, _):
    global start
    if phase == "start":
        start = time.perf_counter(), time.thread_time()
    else:
        log("gc", *start)


if __name__ == "__main__":
    script, output = sys.argv[1:3]
    sys.argv = [script] + sys.argv[3:]
    out = Path(output).open("w")
    QtWidgets.QApplication = Traced
    for target, names in [
        (app.Window, ["_update_layer_rows", "_new_comparison", "_invalidate_document"]),
        (preview.Canvas, ["paintEvent", "set_document"]),
        (backend.TileSession, ["acquire", "_release"]),
        (backend, ["_render_bitmap", "_render_regions"]),
        (app, ["frame_hint"]),
        (process_lane.Worker, ["call"]),
    ]:
        for name in names:
            watch(target, name)
    gc.callbacks.append(collection)
    try:
        runpy.run_path(script, run_name="__main__")
    finally:
        gc.callbacks.remove(collection)
