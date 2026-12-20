"""Measure pump gaps for the same preview file preparation in a thread or spawned process."""

import concurrent.futures as cf
import hashlib
import json
import multiprocessing as mp
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))


def build(path, target):
    import pikepdf
    from plancheck.pdf_layers import read_layers, write_layer_preview
    from plancheck.gui.backend import render_overview, page_sizes

    with pikepdf.open(path) as doc:
        layers = read_layers(doc)
        if not layers:
            raise ValueError("Requires a PDF with OCGs")
        item = next((x for x in layers if x.visible), layers[0])
    write_layer_preview(path, target, {item.key: not item.visible}, protect_frame=True)
    im = render_overview(target, 0, page_sizes(target)[0])
    return hashlib.sha256(im.constBits()).hexdigest()


def main(path, mode):
    from PySide6.QtWidgets import QApplication

    app = QApplication([])
    if mode == "process":
        pool = cf.ProcessPoolExecutor(1, mp_context=mp.get_context("spawn"))
    elif mode == "thread":
        pool = cf.ThreadPoolExecutor(1)
    else:
        raise ValueError("Choose process or thread")
    with tempfile.TemporaryDirectory() as h, pool:
        for index in range(2):
            start = last = time.perf_counter()
            task = pool.submit(build, path, Path(h) / f"{index}.pdf")
            samples = []
            while not task.done():
                app.processEvents()
                time.sleep(0.005)
                now = time.perf_counter()
                samples.append(now - last)
                last = now
            print(
                json.dumps(
                    [
                        mode,
                        index,
                        time.perf_counter() - start,
                        max(samples, default=0),
                        sum(g > 0.05 for g in samples),
                        task.result(),
                    ]
                ),
                flush=True,
            )


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), sys.argv[2])
