"""Generate controlled revisions in scratch; exercise actual export functions."""

from pathlib import Path
import tempfile, sys, time, json, pikepdf
from plancheck.gui.backend import (
    build_result,
    Preferences,
    render_overview,
    save_result,
)
import plancheck.pdf_export as engine
from PySide6.QtWidgets import QApplication

app = QApplication([])
clock = time.perf_counter


def watch(name):
    original = getattr(engine, name)

    def measured(*a, **kw):
        start = clock()
        try:
            return original(*a, **kw)
        finally:
            parts[name] = clock() - start

    setattr(engine, name, measured)


for name in ["_analyze_pair", "_compare_page", "_append_overlay"]:
    watch(name)
files = sorted(Path(sys.argv[1]).glob("*.pdf"))
with tempfile.TemporaryDirectory() as td:
    dest = Path(td) / "result.pdf"
    save = Path(td) / "export.pdf"
    for i in map(int, sys.argv[3:]):
        if i:
            a = files[i - 1]
            b = Path(td) / "changed.pdf"
            with pikepdf.open(a) as pdf:
                pdf.pages[0].contents_add(b"\nq 1 w 123 241 m 365 318 l S Q\n")
                pdf.save(b)
        else:
            a, b = [
                Path(sys.argv[2]) / ("aenderungen-" + v + ".pdf")
                for v in ["alt", "neu"]
            ]
        for j in range(5):
            for mode in (
                ["original"] if i else ["original", "black", "gray", "grayscale"]
            ):
                parts = {}
                t = clock()
                cpu = time.process_time()
                report, sizes = build_result(a, b, dest, Preferences(plan_mode=mode))
                end = clock()
                used = time.process_time() - cpu
                image = render_overview(dest, 0, sizes[0])
                after = clock()
                save_result(dest, save, [a, b])
                elapsed = clock() - after
                assert save.read_bytes() == dest.read_bytes()
                print(
                    json.dumps(
                        [
                            i,
                            j,
                            mode,
                            end - t,
                            used,
                            after - end,
                            elapsed,
                            report.marked_changes,
                            dest.stat().st_size,
                            parts,
                        ]
                    ),
                    flush=True,
                )
