import os, time, sys, json, resource, gc
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QPointF
from plancheck.gui.preview import Canvas
from plancheck.gui.backend import page_sizes
from plancheck.gui.jobs import Jobs

app = QApplication([])
c = Canvas(Jobs())
c.resize(1024, 768)
c.show()
clock = time.monotonic
start = clock()


def rss():
    return int(Path("/proc/self/statm").read_text().split()[1]) * 4


def wait():
    begin = last = clock()
    worst = 0
    while not (c.is_sharp() and not c.jobs.busy):
        app.processEvents()
        worst = max(worst, clock() - last)
        last = clock()
        if last - begin > 120:
            raise TimeoutError()
        time.sleep(0.005)
    return [last - begin, worst]


files = sorted(Path(sys.argv[1]).glob("*.pdf"))
i = 0
while clock() - start < 1800:
    f = files[i % len(files)]
    c.set_document(f, page_sizes(f))
    steps = [wait()]
    for z in [2, 5, 10, 25, 5, 1]:
        c.set_view(z, QPointF(0.45, 0.5))
        steps.append(wait())
        for j in range(10):
            c.set_view(z, QPointF(0.45 + 0.01 * j, 0.5))
            app.processEvents()
            time.sleep(0.04)
        steps.append(wait())
    mem = rss()
    cache = c.tile_cache.bytes_used
    c.set_document(None)
    app.processEvents()
    gc.collect()
    print(
        json.dumps([i, clock() - start, mem, rss(), cache, time.process_time(), steps]),
        flush=True,
    )
    i += 1
