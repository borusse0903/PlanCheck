"""Independent benchmark. Run with local PDFs in argument order."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
import fitz, time, hashlib, json

clock = time.perf_counter
for i, f in enumerate(map(Path, sys.argv[1:]), 1):
    with fitz.open(f) as d:
        p = d[0]
        t = clock()
        dl = p.get_displaylist()
        build = clock() - t
        r = p.rect
        clip = fitz.Rect(
            r.width * 0.25, r.height * 0.25, r.width * 0.75, r.height * 0.75
        )
        samples = []
        for j in range(3):
            a = []
            for obj in ((dl, p) if j == 1 else (p, dl)):
                t = clock()
                img = obj.get_pixmap(matrix=fitz.Matrix(1.25, 1.25), clip=clip)
                a.append((clock() - t, hashlib.sha256(img.samples).hexdigest()))
            if j == 1:
                a.reverse()
            samples.append([a[0][0], a[1][0], a[0][1] == a[1][1]])
        states = d.layer_ui_configs()
        layer = []
        if states:

            def raster():
                return hashlib.sha256(
                    p.get_pixmap(matrix=fitz.Matrix(0.5, 0.5)).samples
                ).hexdigest()

            initial = raster()
            for x in states[:4]:
                if x["type"] != "checkbox":
                    continue
                t = clock()
                d.set_layer_ui_config(x["number"], 1)
                b = raster()
                dt = clock() - t
                d.set_layer_ui_config(x["number"], 1)
                layer.append([dt, b != initial, raster() == initial])
                if b != initial:
                    break
        print(json.dumps([i, build, samples, layer]), flush=True)
