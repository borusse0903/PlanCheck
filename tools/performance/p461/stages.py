"""Private per-operation latency, call count and RGB pixel fingerprints."""

import hashlib, json, time, sys, tempfile
from pathlib import Path
import pikepdf
import pypdfium2 as pdfium
from plancheck import pdf_layers as layers, plan_frame, preview_strokes
from plancheck.gui import frame_base, backend

clock = time.perf_counter


def watch(obj, name):
    if not hasattr(obj, name):
        return
    original = getattr(obj, name)

    def measured(*a, **kw):
        t = clock()
        try:
            return original(*a, **kw)
        finally:
            d = totals.setdefault(name, [0, 0.0])
            d[0] += 1
            d[1] += clock() - t

    setattr(obj, name, measured)


for obj, names in [
    (layers._LayerPruner, ["run", "form_variant", "rewrite"]),
    (frame_base, ["_build", "detach_frames", "write_layer_preview"]),
    (frame_base.FrameBases, ["_without_unassigned"]),
    (plan_frame, ["preview_frames", "probe_frame"]),
    (
        preview_strokes,
        ["detach_tagged", "_simple_offsets", "_tagged", "rewrite_preview"],
    ),
    (pdfium.PdfDocument, ["get_page"]),
    (pdfium.PdfPage, ["render"]),
    (pikepdf.Pdf, ["save", "remove_unreferenced_resources"]),
    (pikepdf, ["parse_content_stream", "unparse_content_stream"]),
]:
    for k in names:
        watch(obj, k)
if hasattr(preview_strokes, "detach_tagged"):
    watch(preview_strokes, "probe_frame")
try:
    from plancheck import preview_filter

    watch(preview_filter, "sparse_preview")
    watch(preview_filter, "_spans")
except ImportError:
    pass

for i in map(int, sys.argv[1:]):
    src = sorted(Path("pdf").glob("*.pdf"))[i - 1]
    totals = {}
    with pikepdf.open(src) as doc:
        keys = [
            l.key for l in layers.read_layers(doc, include_unassigned=True) if l.visible
        ]
    cache = frame_base.FrameBases()
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "out.pdf"
        for state, vis in [
            ("cold", {keys[0]: False}),
            ("global", dict.fromkeys(keys, False)),
            ("other", {keys[-1]: False}),
            ("back", dict.fromkeys(keys, True)),
        ]:
            totals = {}
            t = clock()
            cache.write(src, dest, vis, frozenset(), "original", True)
            done = clock()
            size = backend.page_sizes(dest)[0]
            img = backend.render_overview(dest, 0, size)
            over = clock()
            rgb = img.convertToFormat(img.Format.Format_RGBA8888)
            print(
                json.dumps(
                    dict(
                        sheet=i,
                        state=state,
                        write=done - t,
                        overview=over - done,
                        stats=totals,
                        digest=hashlib.sha256(rgb.constBits()).hexdigest(),
                        fallback=cache.fallbacks,
                    )
                ),
                flush=True,
            )
