"""Reproduce the picking pilot's baseline, holdout and large-sheet timings."""

import argparse
from math import cos, radians, sin
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter

import pikepdf

from plancheck.gui.picking import LineSelection, _group_selections, pick_element


def write_case(path, motif, angle, *, cycles=4, compound=True, irregular=False, parallel=False,
               crop=False, native=False, crossing=False):
    axis = cos(radians(angle)), sin(radians(angle))

    def point(t, offset=0):
        return 95 + t * axis[0] - offset * axis[1], 95 + t * axis[1] + offset * axis[0]

    def segment(a, b):
        return f"{a[0]:.6f} {a[1]:.6f} m {b[0]:.6f} {b[1]:.6f} l"

    cursor = 0
    intervals = []
    for i, (ink, gap) in enumerate(motif * cycles):
        intervals.append((cursor, cursor + ink))
        cursor += ink + gap + (i * i % 7 * .43 if irregular else 0)
    if crop:
        a, b = intervals[0]
        intervals[0] = ((a + b) / 2, b)
        a, b = intervals[-1]
        intervals[-1] = (a, (a + b) / 2)
    expected = [(point(a), point(b)) for a, b in intervals]
    pick = point(sum(intervals[len(motif)]) / 2)
    drawing = ""
    if parallel:
        drawing += " ".join(segment(point(a, .8), point(b, .8)) + " S" for a, b in intervals) + " "
    if crossing:
        t = sum(intervals[len(motif) + 1]) / 2
        drawing += segment(point(t, -6), point(t, 6)) + " S "
    if native:
        dash = " ".join(str(length) for pair in motif for length in pair)
        drawing += f" [{dash}] 0 d " + segment(point(0), point(intervals[-1][1])) + " S"
    else:
        ink = [segment(a, b) for a, b in expected]
        drawing += (" ".join(ink) + " S") if compound else " ".join(mark + " S" for mark in ink)
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(250, 250))
        page.Contents = pdf.make_stream(("0.24 w 1 J " + drawing).encode())
        pdf.save(path)
    return (pick[0] / 250, 1 - pick[1] / 250), expected


def score(hit, expected, *, native=False, negative=False):
    selection = hit[0] if hit else None
    if negative:
        return "correct rejection" if (
            isinstance(selection, tuple) or isinstance(selection, LineSelection) and len(selection.segments) == 1
        ) else "false grouping"
    if native:
        return "complete" if isinstance(selection, tuple) else "missed"
    if not isinstance(selection, LineSelection) or len(selection.segments) <= 1:
        return "missed"

    def key(segment):
        return tuple(sorted(tuple(round(v, 2) for v in endpoint) for endpoint in segment))

    actual = set(map(key, selection.segments))
    target = set(map(key, expected))
    if actual - target:
        return f"foreign strokes ({len(actual - target)})"
    return "complete" if actual == target else f"partial ({len(actual)}/{len(target)})"


# Fixed before implementing the recognizer. The holdout has different periods and angles.
DEVELOPMENT = [
    ("development rotated three-step", [(4, 2), (.15, 2.4), (1.7, 1.5)], 31, dict(compound=False)),
    ("development regular axial", [(4, 2)], 0, dict(compound=False)),
]
HOLDOUT = [
    ("holdout five-step compound", [(5, 1.2), (.12, 1.5), (1.1, 2.1), (2.4, 1.3), (.25, 2.3)], 64,
     dict(crop=True, crossing=True)),
    ("holdout four-step independent", [(3, 2.2), (.11, 1.1), (1.3, 1.9), (4.1, 1.2)], -38,
     dict(compound=False, parallel=True)),
    ("holdout six-step native", [(3.2, 1.7), (.2, 1.3), (2.1, 1.1), (4, 2), (.1, 2), (1.9, 1)], 19,
     dict(native=True)),
    ("holdout irregular spacing", [(2.8, 2)], 43, dict(compound=False, cycles=10, irregular=True)),
    ("holdout three isolated equal strokes", [(2.8, 2)], -54, dict(compound=False, cycles=3)),
]


def raster_probe(path):
    """Count separated paint bands over two carriers spaced 0.8 pt apart."""
    import pypdfium2

    write_case(path, [(4, 2)], 0, parallel=True)
    with pypdfium2.PdfDocument(path) as document:
        page = document[0]
        for scale in (1, 4, 8):
            bitmap = page.render(scale=scale)
            image = bitmap.to_pil().convert("L")
            column = int(97 * scale)
            center = 155 * scale
            dark = [image.getpixel((column, row)) < 240
                    for row in range(center - 2 * scale, center + 2 * scale)]
            bands = sum(mark and (index == 0 or not dark[index - 1]) for index, mark in enumerate(dark))
            print(f"Raster {72 * scale} dpi: {bands} ink bands for 2 vector carriers", flush=True)
            bitmap.close()
        page.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", choices=("development", "holdout", "all"), default="all")
    parser.add_argument("--plan", type=Path)
    parser.add_argument("--terminal-timing", action="store_true", help="Time the unmatched section terminal instead")
    parser.add_argument("--raster-probe", action="store_true")
    parser.add_argument("--baseline", action="store_true", help="Disable the picking pilot for comparison")
    args = parser.parse_args()
    if args.baseline:
        from plancheck.gui.pattern_picking import PatternIndex

        PatternIndex.pick = lambda *args: ()
    cases = {"development": DEVELOPMENT, "holdout": HOLDOUT, "all": DEVELOPMENT + HOLDOUT}[args.cases]
    with TemporaryDirectory() as directory:
        for index, (name, motif, angle, options) in enumerate(cases):
            path = Path(directory) / f"{index}.pdf"
            point, expected = write_case(path, motif, angle, **options)
            hit = pick_element(path, 0, point, .19)
            negative = options.get("irregular") or options.get("cycles") == 3
            print(name, score(hit, expected, native=options.get("native"), negative=negative), flush=True)
        if args.raster_probe:
            raster_probe(Path(directory) / "raster.pdf")
    if args.plan:
        times = []
        x, y = (2243.05, 566) if args.terminal_timing else (768, 437.46)
        for _ in range(3):
            _group_selections.cache_clear()
            start = perf_counter()
            pick_element(args.plan, 0, (x / 4500, y / 3183), .55)
            times.append(perf_counter() - start)
        print(f"Haus A cold first click median {median(times):.3f}s, samples {times}")
        for x, y, label in [(768, 437.46, "ten dashes"), (2243.05, 685, "section repeat"),
                            (2243.05, 566, "section terminal"), (1217.1, 386.8, "hatch control")]:
            hit = pick_element(args.plan, 0, (x / 4500, y / 3183), .55)
            print(label, len(hit[0].segments) if hit and isinstance(hit[0], LineSelection) else hit)


if __name__ == "__main__":
    main()
