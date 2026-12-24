"""Optional Linux/glibc allocator snapshots. No trimming or forced GC."""
import ctypes as c
import gc
import json
import sys
import time
from PySide6.QtCore import QTimer
from PySide6.QtGui import QImage, QPixmap


class Stats(c.Structure):
    _fields_ = [(k, c.c_size_t) for k in (
        "arena", "ordblks", "smblks", "hblks", "hblkhd", "usmblks",
        "fsmblks", "uordblks", "fordblks", "keepcost")]


def observe(app, dest):
    if not sys.platform.startswith("linux"):
        return
    query = getattr(c.CDLL(None), "mallinfo2", None)
    if not query:
        return
    query.restype = Stats
    stream = open(dest, "w")

    def sample():
        info = query()
        # Never retain Python wrappers between samples.
        images = [0, 0]
        for item in gc.get_objects():
            if isinstance(item, QImage):
                images[0] += 1
            if isinstance(item, QPixmap):
                images[1] += 1
        print(json.dumps([time.perf_counter(), info.arena, info.hblkhd,
                          info.uordblks, info.fordblks, *images]), file=stream, flush=True)

    timer = QTimer(app)
    timer.timeout.connect(sample)
    timer.start(5000)
    return timer
