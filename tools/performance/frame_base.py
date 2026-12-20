"""Independent benchmark. Run with local PDFs in argument order."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
import pikepdf, tempfile, hashlib, time, json, sys
from plancheck.pdf_layers import read_layers, write_layer_preview
from plancheck.gui.backend import render_overview, page_sizes, render_region
from plancheck.plan_frame import detach_frames

clock = time.perf_counter


def digest(f):
    s = page_sizes(f)[0]

    def sha(im):
        return hashlib.sha256(im.constBits()).hexdigest()

    return [
        sha(render_overview(f, 0, s)),
        sha(render_region(f, 0, s, (0, 0, min(400, s.width), min(400, s.height)), 2)),
    ]


for n in range(1, len(sys.argv)):
    f = Path(sys.argv[n]).resolve()
    with tempfile.TemporaryDirectory() as h:
        b = Path(h) / "base.pdf"
        o = Path(h) / "out.pdf"
        t = clock()
        with pikepdf.open(f) as d:
            detach_frames(d, f)
            d.save(b)
        print(json.dumps([n, "base", clock() - t, b.stat().st_size]), flush=True)
        with pikepdf.open(f) as d:
            if not any(l.visible for l in read_layers(d)):
                continue

        def write(path, count, protection):
            with pikepdf.open(path) as d:
                ls = [l for l in read_layers(d) if l.visible][:count]
            assert ls
            t = clock()
            write_layer_preview(
                path, o, {l.key: False for l in ls}, protect_frame=protection
            )
            m = clock()
            r = digest(o)
            return [m - t, clock() - m, r, [l.name for l in ls]]

        for count in (1, 4):
            ref = write(f, count, True)
            for label, path in [("plain", f), ("reuse", b)]:
                v = write(path, count, False)
                print(
                    json.dumps(
                        [
                            n,
                            label,
                            count,
                            ref[:2],
                            v[:2],
                            ref[3] == v[3],
                            [a == b for a, b in zip(ref[2], v[2])],
                        ]
                    ),
                    flush=True,
                )
