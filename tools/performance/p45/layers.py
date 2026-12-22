"""Instrument existing layer processing; no preview output retained."""

import sys, time, tempfile, json, os
from pathlib import Path
import pikepdf
from plancheck.gui import frame_base as fb
from plancheck import plan_frame as pf, pdf_layers as pl, preview_strokes as strokes
from plancheck.gui.backend import render_overview, page_sizes

clock = time.perf_counter


def watch(mod, key):
    orig = getattr(mod, key)

    def measured(*a, **kw):
        start = clock()
        try:
            return orig(*a, **kw)
        finally:
            trace.append([key, start, clock() - start])

    setattr(mod, key, measured)


for mod, key in [
    (pf, "preview_frames"),
    (fb, "_build"),
    (fb, "detach_frames"),
    (fb, "write_layer_preview"),
    (pl._LayerPruner, "run"),
    (strokes, "rewrite_preview"),
]:
    watch(mod, key)
for i, f in enumerate(sorted(Path(sys.argv[1]).glob("*.pdf")), 1):
    with pikepdf.open(f) as pdf:
        keys = [
            x.key for x in pl.read_layers(pdf, include_unassigned=True) if x.visible
        ]
    with tempfile.TemporaryDirectory() as tmp:
        g = Path(tmp) / "out.pdf"
        for j in range(5):
            bases = fb.FrameBases()
            for label, vis, marks in [
                ("off", {keys[0]: False}, ()),
                ("other", {keys[-1]: False}, ()),
                ("all", dict.fromkeys(keys, False), ()),
                ("show", dict.fromkeys(keys, True), ()),
                ("mark", {}, (keys[0],)),
            ]:
                if label == "other" and len(keys) < 2:
                    continue
                if label == "mark" and j > 0:
                    continue
                trace = []
                t = clock()
                cpu = time.process_time()
                bases.write(f, g, vis, frozenset(marks), "original", True)
                done = clock()
                dims = page_sizes(g)
                t2 = clock()
                image = render_overview(g, 0, dims[0])
                print(
                    json.dumps(
                        [
                            i,
                            j,
                            label,
                            len(keys),
                            t,
                            done - t,
                            t2 - done,
                            clock() - t2,
                            time.process_time() - cpu,
                            g.stat().st_size,
                            bases.fallbacks,
                            trace,
                        ]
                    ),
                    flush=True,
                )
