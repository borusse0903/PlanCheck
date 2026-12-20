"""Linux only. Alternate documents, settle each zoom step and sample process RSS."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
files = [Path(arg).resolve() for arg in sys.argv[1:]]
if not files:
    raise SystemExit("Pass at least one PDF")
import time, os, json, gc
from PySide6.QtWidgets import QApplication
from plancheck.gui.jobs import Jobs
from plancheck.gui.preview import Canvas
from plancheck.gui.backend import page_sizes

app = QApplication([])
c = Canvas(Jobs())
c.resize(1024, 768)
c.show()


def rss():
    return (
        int(Path("/proc/self/statm").read_text().split()[1])
        * os.sysconf("SC_PAGE_SIZE")
        // 1024
    )


def wait():
    t = time.monotonic()
    while not (c.is_sharp() and not c.jobs.busy):
        app.processEvents()
        time.sleep(0.005)
        if time.monotonic() - t > 90:
            raise TimeoutError()
    return round(time.monotonic() - t, 3)


for i in range(24):
    f = files[i % len(files)]
    c.set_document(f, page_sizes(f))
    a = wait()
    t = time.monotonic()
    for d in [1, 1, -1, 1, -1, -1]:
        c.step_zoom(d)
        wait()
    b = time.monotonic() - t
    m = rss()
    cache = c.tile_cache.bytes_used
    c.set_document(None)
    app.processEvents()
    gc.collect()
    print(json.dumps([i, a, b, cache, m, rss()]), flush=True)
