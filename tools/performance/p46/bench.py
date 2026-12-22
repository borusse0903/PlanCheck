"""One private benchmark process per revision, sheet and repetition."""

import sys, time, tempfile, hashlib, json
from pathlib import Path
import pikepdf
from plancheck.gui.frame_base import FrameBases
from plancheck.gui.backend import render_overview, page_sizes
from plancheck.pdf_layers import read_layers

root, variant, sheet, rep = sys.argv[1:]
source = sorted(Path(root).glob("*.pdf"))[int(sheet) - 1]
clock = time.perf_counter
with pikepdf.open(source) as pdf:
    keys = [x.key for x in read_layers(pdf, include_unassigned=True) if x.visible]
cache = FrameBases()
with tempfile.TemporaryDirectory() as tmp:
    out = Path(tmp) / "out.pdf"
    for label, flags in [
        ("open", None),
        ("cold", {keys[0]: False}),
        ("other", {keys[-1]: False}),
        ("global", dict.fromkeys(keys, False)),
        ("show", dict.fromkeys(keys, True)),
        ("repeat", {keys[0]: False}),
    ]:
        cpu = time.process_time()
        t = clock()
        if flags is not None:
            cache.write(source, out, flags, frozenset(), "original", True)
        path = source if flags is None else out
        write = clock() - t
        size = page_sizes(path)[0]
        ready = clock() - t
        image = render_overview(path, 0, size)
        elapsed = clock() - t
        memory = {
            k: int(v.split()[0])
            for k, v in (
                line.split(":", 1)
                for line in Path("/proc/self/smaps_rollup").read_text().splitlines()[1:]
            )
        }
        print(
            json.dumps(
                dict(
                    variant=variant,
                    sheet=int(sheet),
                    rep=int(rep),
                    state=label,
                    write=write,
                    ready=ready,
                    total=elapsed,
                    cpu=time.process_time() - cpu,
                    rss=memory["Rss"],
                    pss=memory["Pss"],
                    uss=memory["Private_Clean"] + memory["Private_Dirty"],
                    digest=hashlib.sha256(image.constBits()).hexdigest(),
                    fallback=cache.fallbacks,
                )
            ),
            flush=True,
        )
