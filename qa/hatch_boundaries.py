"""Prospective hatch boundary cases for the preview."""

from pathlib import Path
from tempfile import TemporaryDirectory

import pikepdf
from shapely.geometry import LineString, box

from plancheck.gui.picking import LineSelection, pick_element


def fixture(path, case):
    left = box(20, 20, 35, 75)
    right = box(35, 6, 76, 20) if case == "point contact" else box(38 if case == "opening" else 35, 20, 76, 35)
    commands = []
    expected = []
    faces = (box(20, 35, 35, 75), box(20, 20, 35, 35), right) if case == "three-part bend" else (left, right)
    for side, face in enumerate(faces):
        x0, y0, x1, y1 = face.bounds
        commands.append(f"q {x0} {y0} {x1-x0} {y1-y0} re W n")
        commands.append("0.3 w")
        commands.append("0.55 G" if side and case == "material" else "0 G")
        marks = []
        for row in range(-18, 75, 4):
            y = row + (1.6 if side and case == "phase change" else 0)
            line = LineString(((0, y), (100, y + 26)))
            ink = face.intersection(line)
            if ink.is_empty or ink.geom_type != "LineString" or ink.length < .12:
                continue
            marks.append(tuple(ink.coords))
            commands.append(f"0 {y} m 100 {y+26} l S")
        expected.append(marks)
        commands.append("Q")
    if case == "physical joint":
        commands.append("1.2 w 35 20 m 35 35 l S")
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(120, 110))
        page.Contents = pdf.make_stream(" ".join(commands).encode())
        pdf.save(path)
    return expected


def main():
    from hatch_pilot import score

    with TemporaryDirectory() as root:
        for i, case in enumerate(("continuous bend", "physical joint", "opening", "material", "point contact", "phase change", "three-part bend")):
            path = Path(root) / f"hatch-boundary-{i}.pdf"
            marks = fixture(path, case)
            for side, ink in enumerate(marks):
                expected = [part for face in marks for part in face] if case.endswith("bend") else ink
                samples = [ink[0], ink[len(ink)//2], ink[-1]]
                results = []
                for a, b in samples:
                    x, y = ((u+v)/2 for u, v in zip(a, b))
                    hit = pick_element(path, 0, (x/120, 1-y/110), .1)
                    result = hit[0] if hit else None
                    selected = result.segments if isinstance(result, LineSelection) else ()
                    results.append(score(expected, selected))
                print(case, side, len(expected), results, flush=True)


if __name__ == "__main__":
    main()
