"""Fixed synthetic holdout for click-independent pattern boundaries."""

import argparse
from math import cos, radians, sin
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import pikepdf

from plancheck.extract import analyze_pdf
from plancheck.gui.pattern_picking import _straight_ink
from plancheck.model import Affine
from plancheck.gui.picking import LineSelection, _group_selections, pick_element


def write_case(path, label):
    angle = radians(27 if label == "shared path" else -53)
    ux, uy = cos(angle), sin(angle)

    def xy(t, side=0):
        return 95 + t * ux - side * uy, 118 + t * uy + side * ux

    def stroke(a, b):
        return f"{a[0]:.6f} {a[1]:.6f} m {b[0]:.6f} {b[1]:.6f} l"

    groups = []
    operators = [".38 w 1 J"]
    if label == "dimension ticks":
        # Alternating perpendicular tick lengths form a dimension chain,
        # but their centres do not turn the ticks into one longitudinal line.
        operators.append(stroke(xy(0), xy(70)) + " S")
        for i in range(10):
            t = 5 + i * 6
            a, b = xy(t, -3 if i % 2 else -1), xy(t, 3)
            operators.append(stroke(a, b) + " S")
            groups.append(((a, b),))
    else:
        cursor = 0
        motif = ((3.8, 2.4), (0, 1.8), (1.25, 2.1), (2.1, 1.5))
        for group_no in range(2 if label == "same axis, separate runs" else 1):
            marks = []
            for i, (length, gap) in enumerate(motif * 5):
                a, b = cursor, cursor + length
                if i == 0:
                    a += .9
                if i == len(motif) * 5 - 1:
                    b -= .65
                marks.append((xy(a), xy(b)))
                cursor += length + gap
            groups.append(tuple(marks))
            cursor += 11.7
        terminal = (xy(cursor + 1), xy(cursor + 14))
        crossing = (xy(4.4, -5), xy(4.4, 5))
        if label == "shared path":
            operators.append(" ".join(stroke(a, b) for a, b in (*groups[0], terminal, crossing)) + " S")
        else:
            operators.extend(stroke(a, b) + " S" for group in groups for a, b in group)
            operators.append(stroke(*terminal) + " S")
            operators.append(stroke(*crossing) + " S")
        groups.extend([(terminal,), (crossing,)])

    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(250, 250))
        page.Contents = pdf.make_stream(" ".join(operators).encode())
        pdf.save(path)
    return groups


def selection_ink(selection, paths):
    if isinstance(selection, tuple):
        return paths.get(selection, ())
    if isinstance(selection, LineSelection):
        return selection.segments
    return ()


def key(segment):
    return tuple(sorted(tuple(round(v, 2) for v in endpoint) for endpoint in segment))


def score(selection, expected, paths):
    ink = set(map(key, selection_ink(selection, paths)))
    target = set(map(key, expected))
    return len(ink & target), len(ink - target)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--large", type=Path)
    parser.add_argument("--reverse", action="store_true")
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        for index, name in enumerate(("shared path", "same axis, separate runs", "dimension ticks")):
            path = Path(directory) / f"{index}.pdf"
            groups = write_case(path, name)
            model, = analyze_pdf(path).pages
            paths = {element.object_path: tuple((mark.start, mark.end) for mark in _straight_ink(element, Affine()))
                     for element in model.elements if element.kind == "path"}
            numbers = range(len(groups))
            for number in reversed(numbers) if args.reverse else numbers:
                group = groups[number]
                indices = (0, 1, 2, 8, len(group)-1) if len(group) > 8 else (0,)
                outcomes = []
                for i in reversed(indices) if args.reverse else indices:
                    a, b = group[i]
                    x, y = ((a[j]+b[j])/2 for j in range(2))
                    if name == "dimension ticks":
                        x, y = ((2*a[j]+b[j])/3 for j in range(2))
                    hit = pick_element(path, 0, (x/250, 1-y/250), .12)
                    selection = hit[0] if hit else None
                    outcomes.append(score(selection, group, paths))
                print(name, number + 1, len(group), outcomes, flush=True)
    if args.large:
        _group_selections.cache_clear()
        times = []
        for x,y in [(768,437.46),(857,437.46),(2243.05,685),(2243.05,734),(2243.05,566)]:
            start = perf_counter()
            hit = pick_element(args.large, 0, (x/4500,y/3183), .55)
            times.append((round(perf_counter()-start,3), len(hit[0].segments) if hit and isinstance(hit[0],LineSelection) else 0))
        print("Haus A: cold, warm in seconds and selected segment counts", times, flush=True)


if __name__ == "__main__":
    main()
