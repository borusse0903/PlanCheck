"""Misst Analyse, Vergleich, JSON und PDF-Export auf synthetischen A0-Blättern."""

import argparse
from collections import Counter
import json
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

import pikepdf
import pypdfium2
import shapely

from plancheck import analyze_pdf, compare_documents, export_pdf_result, write_json

from .synthetic import _form, box, line, text


def _sheet(path, count, revision, duplicates):
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(3370.4, 2383.9))
        bar = _form(pdf, ".4 w 0 0 m 0 8 l 0 9 1 10 3 10 c S", [-1, -1, 4, 11])
        page.Resources = pikepdf.Dictionary(
            XObject=pikepdf.Dictionary(Bar=bar),
            Font=pikepdf.Dictionary(F1=pikepdf.Dictionary(
                Type=pikepdf.Name.Font, Subtype=pikepdf.Name.Type1, BaseFont=pikepdf.Name.Helvetica,
            )),
        )
        content = [".4 w\n", box(6, 6, 3350, 2360)]
        columns = 256
        for idx in range(count):
            x, y = 18 + idx % columns * 12, 18 + idx // columns * 12
            if revision and idx % 997 == 0:
                y += 2
            if idx % 19 == 0:
                content.append(f"q 1 0 0 1 {x} {y} cm /Bar Do Q\n")
            elif revision:
                content.append(line(x + 8, y, x, y))
            else:
                content.append(line(x, y, x + 8, y))
        for index in range(80):
            content.append(text(3170, 40 + 25 * index, f"Pos. {index + 1} | d12/15"))
        content.extend([line(100, 2320, 130, 2320)] * duplicates)
        page.Contents = pdf.make_stream("".join(content).encode("ascii"))
        pdf.save(path)


def _rss_mib():
    if sys.platform not in {"linux", "darwin"}:
        return None
    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(peak / (1024 if sys.platform == "linux" else 1024 ** 2), 1)


def measure(stage, before, after, target):
    def timed(call, *args):
        start = perf_counter()
        result = call(*args)
        return result, round(perf_counter() - start, 3)

    if stage == "export":
        report, elapsed = timed(export_pdf_result, before, after, target)
        with pypdfium2.PdfDocument(target) as pdf:
            page = pdf[0]
            try:
                bitmap = page.render(scale=0.25)
                try:
                    assert len(pdf) == 1 and bitmap.width > 0
                finally:
                    bitmap.close()
            finally:
                page.close()
        return {
            "pdf_seconds": elapsed, "pdf_bytes": target.stat().st_size,
            "pdf_marked": report.marked_changes, "pdf_peak_rss_mib": _rss_mib(),
        }

    start = perf_counter()
    a, b = analyze_pdf(before), analyze_pdf(after)
    extract_seconds = round(perf_counter() - start, 3)
    report, compare_seconds = timed(compare_documents, a, b)
    _, json_seconds = timed(write_json, report, target)
    return {
        "extract_seconds": extract_seconds, "compare_seconds": compare_seconds,
        "json_seconds": json_seconds, "json_bytes": target.stat().st_size,
        "compare_peak_rss_mib": _rss_mib(),
        "counts": dict(Counter(change.category for change in report.pages[0].changes)),
        "objects_before": len(a.pages[0].elements), "objects_after": len(b.pages[0].elements),
    }


def benchmark(counts, duplicates):
    results = []
    with TemporaryDirectory() as temp:
        directory = Path(temp)
        before, after = directory / "before.pdf", directory / "after.pdf"
        for count in counts:
            _sheet(before, count, 0, duplicates)
            _sheet(after, count, 1, duplicates)
            case = {"grid_entries": count, "exact_duplicates": duplicates}
            for stage, suffix in (("compare", ".json"), ("export", ".pdf")):
                command = [sys.executable, "-m", "qa.benchmark", "--worker", stage,
                           str(before), str(after), str(directory / ("result" + suffix))]
                worker = subprocess.run(command, check=True, capture_output=True, text=True)
                case.update(json.loads(worker.stdout))
            results.append(case)
    return {
        "python": platform.python_version(), "platform": platform.platform(),
        "pdfium": str(pypdfium2.PDFIUM_INFO), "pikepdf": pikepdf.__version__,
        "shapely": shapely.__version__, "results": results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--count", type=int, action="append")
    parser.add_argument("--duplicates", type=int, default=0)
    parser.add_argument("--json", type=Path)
    parser.add_argument("--worker", nargs=4, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        stage, before, after, target = args.worker
        print(json.dumps(measure(stage, Path(before), Path(after), Path(target))))
    else:
        result = json.dumps(benchmark(args.count or [8000, 32000], args.duplicates), indent=2)
        print(result)
        if args.json:
            args.json.write_text(result + "\n", encoding="utf-8")
