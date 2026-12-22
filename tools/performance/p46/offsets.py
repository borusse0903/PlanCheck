"""Cross-check every simple probe offset against the qpdf reference."""

from plancheck.preview_strokes import _simple_offsets, _positions
import pikepdf as p, pathlib, time, sys

for i, f in enumerate(sorted(pathlib.Path(sys.argv[1]).glob("*.pdf")), 1):
    with p.open(f) as d:
        page = d.pages[0]
        if not isinstance(page.Contents, p.Stream):
            continue
        s = page.Contents.read_bytes()
        t = time.monotonic()
        vals = _simple_offsets(s)
        taken = time.monotonic() - t
        if vals is None:
            print(i, "complex", taken, flush=True)
            continue
        ref = _positions(page, s)
        assert set(vals) <= set(ref)
        print(i, len(vals), len(ref), taken, time.monotonic() - t - taken, flush=True)
