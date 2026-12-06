"""Fixed hatch-selection fixtures. All coordinates refer to page 1."""

import argparse
from math import dist, hypot
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import pikepdf
from shapely.affinity import rotate, translate
from shapely.geometry import LineString, Polygon, box

from plancheck.extract import analyze_pdf
from plancheck.gui.picking import LineSelection, ObjectGroupSelection, pick_element
from plancheck.gui.pattern_picking import _straight_ink
from plancheck.model import Affine


def write_case(path, case):
    if case == "wall bend":
        regions = [Polygon([(0, 0), (50, 0), (50, 7), (8, 7), (8, 45), (0, 45)])]
        pitch, angle, mixed = 3.8, 19, False
    elif case == "column":
        regions = [box(0, 0, 10, 10)]
        pitch, angle, mixed = 5, -24, False
    elif case == "adjacent concrete":
        regions = [box(0, 0, 27, 21), box(27, 0, 54, 21)]
        pitch, angle, mixed = 4.1, 34, 2
    elif case == "three-lane motif":
        regions = [box(0, 0, 45, 28)]
        pitch, angle, mixed = 3.1, 23, 3
    elif case == "interior opening":
        regions = [Polygon([(0, 0), (42, 0), (42, 37), (0, 37)],
                           [[(12, 9), (26, 9), (26, 27), (12, 27)]])]
        pitch, angle, mixed = 4.7, 17, False
    else:
        regions = [box(0, 0, 42, 14), box(48, 0, 87, 14)]
        pitch, angle, mixed = 4.4, -31, False
    marks = []
    borders = []
    interrupted = []
    for region in regions:
        angled = rotate(region, angle, origin=(0, 0))
        left, low, right, high = angled.bounds
        y = low + .55 * pitch
        raw = []
        broken = []
        while y < high:
            cross = angled.intersection(LineString([(left - 1, y), (right + 1, y)]))
            pieces = (cross,) if cross.geom_type == "LineString" else cross.geoms
            for line in pieces:
                if line.is_empty or line.length < .15:
                    continue
                a, b = line.coords[0], line.coords[-1]
                if mixed and round((y-low)/pitch-.55) % mixed == mixed-1 and line.length > 4:
                    for lo, hi in ((0, .32), (.49, .72), (.87, 1)):
                        lerp = lambda f: (a[0] + f * (b[0] - a[0]), y)
                        segment = LineString((lerp(lo), lerp(hi)))
                        raw.append(segment)
                        broken.append(tuple(translate(segment, 24, 35).coords))
                else:
                    raw.append(LineString((a, b)))
            y += pitch
        marks.append([tuple(translate(line, 24, 35).coords) for line in raw])
        borders.append(translate(angled, 24, 35))
        interrupted.append(broken)

    def stroke(a, b):
        return f"{a[0]:.6f} {a[1]:.6f} m {b[0]:.6f} {b[1]:.6f} l"

    commands = ["1.1 w"]
    for border in borders:
        a, *vertices = list(border.exterior.coords)[:-1]
        if case == "wall bend":
            commands.extend(stroke(a, b) + " S" for a, b in zip([a, *vertices], [*vertices, a]))
        else:
            commands.append(f"{a[0]:.6f} {a[1]:.6f} m")
            commands.extend(f"{b[0]:.6f} {b[1]:.6f} l" for b in vertices)
            commands.append("h")
            for ring in border.interiors:
                p, *tail = list(ring.coords)[:-1]
                commands.append(f"{p[0]:.6f} {p[1]:.6f} m")
                commands.extend(f"{b[0]:.6f} {b[1]:.6f} l" for b in tail)
                commands.append("h")
            commands.append("S")
    commands.append(".33 w")
    if case == "adjacent concrete":
        commands.append(" ".join(stroke(a, b) for group in marks for a, b in group) + " S")
    else:
        commands.extend(stroke(a, b) + " S" for group in marks for a, b in group)
    dashes = [((18 + 7*i, 17), (21 + 7*i, 17)) for i in range(7)]
    stairs = [((100 + i*2.7, 52), (100 + i*2.7, 64)) for i in range(6)]
    commands.extend(stroke(a, b) + " S" for a, b in dashes + stairs)
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(150, 150))
        page.Contents = pdf.make_stream(" ".join(commands).encode())
        pdf.save(path)
    return marks, [dashes, stairs], interrupted


def score(expected, selected):
    def same(a, b):
        return min(max(dist(x, y) for x, y in zip(a, order)) for order in (b, b[::-1])) <= .015

    pairs = [(i, j) for i, a in enumerate(expected) for j, b in enumerate(selected) if same(a, b)]
    return len({i for i, _ in pairs}), len(selected) - len({j for _, j in pairs})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--development", action="store_true")
    parser.add_argument("--extra", action="store_true")
    parser.add_argument("--house", type=Path)
    args = parser.parse_args()
    cases = ("three-lane motif", "interior opening") if args.extra else (
        ("column",) if args.development else ("wall bend", "adjacent concrete", "openings")
    )
    with TemporaryDirectory() as directory:
        for index, name in enumerate(cases):
            path = Path(directory) / f"hatch-{index}.pdf"
            groups, controls, interrupted = write_case(path, name)
            page, = analyze_pdf(path).pages
            by_ref = {element.object_path: tuple((mark.start, mark.end) for mark in _straight_ink(element, Affine()))
                      for element in page.elements if element.kind == "path"}
            for i, marks in enumerate(groups + controls):
                # The staircase is an individual-line control. The dashed
                # carrier may be selected as one existing pattern line.
                chosen = sorted(marks, key=lambda mark: hypot(*(a - b for a, b in zip(*mark))))
                probes = [chosen[0], chosen[len(chosen)//2], chosen[-1]]
                if i < len(interrupted) and interrupted[i]:
                    probes.append(interrupted[i][len(interrupted[i])//2])
                for mark in dict.fromkeys(probes):
                    expected = [mark] if i == len(groups)+1 else marks
                    (x, y) = tuple((a + b)/2 for a, b in zip(*mark))
                    result = pick_element(path, 0, (x/150, 1-y/150), .08)
                    hit = result[0] if result else None
                    if isinstance(hit, LineSelection):
                        ink = hit.segments
                    elif isinstance(hit, ObjectGroupSelection):
                        ink = [mark for ref in hit.object_paths for mark in by_ref.get(ref, ())]
                    else:
                        ink = by_ref.get(hit, ())
                    print(name, i, len(expected), *score(expected, ink), flush=True)
    if args.house:
        for x, y in ((1217.1, 386.8), (1217.1, 400.42), (768, 437.46)):
            start = perf_counter()
            hit = pick_element(args.house, 0, (x/4500, y/3183), .55)
            selection = hit[0] if hit else None
            value = len(selection.segments) if isinstance(selection, LineSelection) else type(selection).__name__
            print("Haus A", x, y, value, round(perf_counter()-start, 3), flush=True)


if __name__ == "__main__":
    main()
