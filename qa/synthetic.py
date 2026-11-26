"""Erzeugt reproduzierbare CAD-nahe PDF-Prüfpaare mit unabhängig definiertem Soll."""

import argparse
import json
from pathlib import Path

import pikepdf

MM = 25.4 / 72
SIZE = (1191, 842)


def line(x0, y0, x1, y1):
    return f"{x0} {y0} m {x1} {y1} l S\n"


def text(x, y, label, font="F1"):
    return f"BT /{font} 10 Tf {x} {y} Td ({label}) Tj ET\n"


def box(x, y, w, h, paint="S"):
    return f"{x} {y} {w} {h} re {paint}\n"


def dimension(x0, x1, y, label):
    return (
        "q .35 w\n" + line(x0, y, x1, y)
        + line(x0, y - 8, x0, y + 9) + line(x1, y - 8, x1, y + 9)
        + line(x0 - 3, y - 3, x0 + 3, y + 3) + line(x1 - 3, y - 3, x1 + 3, y + 3)
        + text((x0 + x1) // 2 - 9, y + 4, label) + "Q\n"
    )


def floor():
    result = "q .45 w\n" + box(65, 62, 1050, 710)
    result += "1.2 w\n" + box(180, 210, 780, 410) + box(194, 224, 752, 382)
    for x in (230, 435, 640, 845):
        result += "q .83 .86 .9 rg\n" + box(x, 365, 24, 24, "B") + "Q\n"
        result += "q .35 w [8 4] 0 d\n" + line(x + 12, 250, x + 12, 575) + "Q\n"
    for x0, x1 in zip((180, 435, 640, 960), (435, 640, 960, 1050)):
        result += dimension(x0, x1, 195, f"{x1 - x0}0")
    result += "q 305 395 105 105 re W n .32 w\n"
    for offset in range(-102, 107, 7):
        result += line(305 + offset, 395, 410 + offset, 500)
    result += "Q\n" + text(290, 512, "Deckenoeffnung") + text(850, 90, "Grundriss | M 1:50")
    return result + "Q\n"


def reinforcement():
    result = "q .8 w\n" + box(175, 330, 760, 220)
    for y in range(350, 531, 18):
        result += line(195, y, 915, y)
    for x in range(205, 916, 26):
        result += "q " + f"1 0 0 1 {x} 345 cm /Bar Do Q\n"
    result += dimension(175, 935, 560, "7600") + text(180, 600, "Bewehrung unten | M 1:25")
    return result + text(730, 90, "Pos. 21  B500B  d12/15") + "Q\n"


def _form(pdf, content, bounds, resources=None):
    obj = pdf.make_stream(content.encode("ascii"))
    obj.Type = pikepdf.Name.XObject
    obj.Subtype = pikepdf.Name.Form
    obj.BBox = pikepdf.Array(bounds)
    obj.Resources = resources if resources is not None else pikepdf.Dictionary()
    return obj


def make(
    path, content, *, use_bars=False, turned=False, wide=False, layer=False,
    changed_layer=False, alpha=False,
):
    with pikepdf.Pdf.new() as pdf:
        size = (421, 595.5) if turned else (1280, 900) if wide else SIZE
        page = pdf.add_blank_page(page_size=size)
        fonts = pikepdf.Dictionary()
        for key, name in (("F1", "/Helvetica"), ("F2", "/Courier")):
            fonts["/" + key] = pikepdf.Dictionary(
                Type=pikepdf.Name.Font, Subtype=pikepdf.Name.Type1, BaseFont=pikepdf.Name(name),
            )
        page.Resources = pikepdf.Dictionary(Font=fonts)
        if use_bars:
            part = _form(pdf, ".42 w 0 0 m 0 175 l 0 182 3 185 10 185 c S", [-3, -3, 14, 188])
            bar = _form(pdf, "/Part Do", [-3, -3, 14, 188],
                        pikepdf.Dictionary(XObject=pikepdf.Dictionary(Part=part)))
            page.Resources.XObject = pikepdf.Dictionary(Bar=bar)
        if alpha:
            page.Resources.ExtGState = pikepdf.Dictionary(
                Fade=pikepdf.Dictionary(ca=0.35), Clear=pikepdf.Dictionary(CA=0, ca=0),
            )
        if layer:
            ocg = pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.OCG, Name=pikepdf.String("Hilfsraster")))
            pdf.Root.OCProperties = pikepdf.Dictionary(
                OCGs=pikepdf.Array([ocg]),
                D=pikepdf.Dictionary(BaseState=pikepdf.Name.ON, OFF=pikepdf.Array([ocg])),
            )
            page.Resources.Properties = pikepdf.Dictionary(Hilfsraster=ocg)
            content += "/OC /Hilfsraster BDC\n" + line(710, 675, 850 if changed_layer else 800, 675) + "EMC\n"
        if turned:
            page.obj.Rotate = 90
            page.obj.UserUnit = 2
            content = "q 0 .5 -.5 0 421 0 cm\n" + content + "\nQ\n"
        if wide:
            page.obj.CropBox = pikepdf.Array([0, 0, 1280, 900])
        page.Contents = pdf.make_stream(content.encode("ascii"))
        pdf.save(path, min_version="1.6")


def expectation(category, kind, before=None, after=None, *, prop=None):
    item = {"page": 1, "category": category, "kind": kind}
    for key, value in (("before_mm", before), ("after_mm", after)):
        if value is not None:
            item[key] = [round(number * MM, 5) for number in value]
    if prop:
        item["property"] = prop
    return item


def build(target):
    target.mkdir(parents=True, exist_ok=True)
    cases = []

    def add(case, before, after, expected, *, left=None, right=None, options=None, known=None):
        directory = target / case
        directory.mkdir(exist_ok=True)
        make(directory / "alt.pdf", before, **(left or {}))
        make(directory / "neu.pdf", after, **(right or {}))
        manifest = {
            "id": case, "before": "alt.pdf", "after": "neu.pdf",
            "expected": expected, "comparison": options or {}, "expect_ink": True,
        }
        if known:
            manifest["known_limit"] = known
            manifest["baseline_gap"] = {"false_positive": 2, "missed": 1}
        (directory / "case.json").write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8",
        )
        cases.append(case)

    base = floor()
    # Adjacent dimension strings paint coincident extension and tick lines.
    dimension_duplicates = [
        expectation("uncertain", "line", (x, y))
        for x in (435, 640, 960) for y in (195, 195.5) for _ in range(2)
    ]
    add("schalung-druck", base + line(210, 674, 345, 674),
        base + line(345, 674, 260, 674) + line(210, 674, 260, 674), dimension_duplicates,
        right={"turned": True})

    add(
        "schalung-revision",
        base + ".85 w\n" + line(210, 660, 325, 660) + line(390, 690, 550, 690)
        + line(600, 690, 720, 690) + line(820, 690, 950, 690),
        base + ".85 w\n" + line(217, 668, 332, 668) + line(390, 690, 573, 690)
        + line(600, 660, 715, 660) + "q 0 .25 .8 RG 1.4 w [7 3] 0 d\n" + line(820, 690, 950, 690) + "Q\n",
        [
            expectation("moved", "line", (267.5, 660), (274.5, 668)),
            expectation("geometry_changed", "line", (470, 690), (481.5, 690)),
            expectation("removed", "line", (660, 690)),
            expectation("added", "line", after=(657.5, 660)),
            expectation("properties_changed", "line", (885, 690), (885, 690), prop="stroke_width_mm"),
        ] + dimension_duplicates,
        right={"wide": True}, options={"max_move_mm": 8},
    )

    steel = reinforcement()
    curve = "q .8 w 190 670 m 230 710 270 710 310 670 c S Q\n"
    split = (
        "q .8 w 250 700 m 230 700 210 690 190 670 c S "
        "250 700 m 270 700 290 690 310 670 c S Q\n"
    )
    add("bewehrung-segmentiert", steel + curve, steel + split, [],
        left={"use_bars": True}, right={"use_bars": True})

    add(
        "bewehrung-sichtbarkeit",
        steel + "q 185 652 130 34 re W n 175 663 m 335 663 l S Q\n"
        + "q BT /F1 10 Tf 500 665 Td 3 Tr (unsichtbar A) Tj ET Q\n"
        + text(780, 665, "Pos. 21"),
        steel + "q 185 652 143 34 re W n 175 663 m 335 663 l S Q\n"
        + "q BT /F1 10 Tf 500 665 Td 3 Tr (unsichtbar B) Tj ET Q\n"
        + text(780, 665, "Pos. 21", "F2"),
        [
            expectation("geometry_changed", "line", (250, 663), (256.5, 663)),
            {"page": 1, "category": "properties_changed", "kind": "text",
             "before_mm": [281, 235.8], "after_mm": [282.5, 235.8],
             "radius_mm": 3, "property": "font_name"},
        ],
        left={"use_bars": True, "layer": True},
        right={"use_bars": True, "layer": True, "changed_layer": True},
    )

    add(
        "bewehrung-transparenz",
        steel + "q .6 .5 .4 rg\n" + box(650, 650, 100, 18, "f") + "Q\n"
        + "q /Clear gs\n" + line(180, 656, 280, 656) + "Q\n",
        steel + "q .6 .5 .4 rg /Fade gs\n" + box(650, 650, 100, 18, "f") + "Q\n"
        + "q /Clear gs\n" + line(180, 656, 310, 656) + "Q\n",
        [expectation("properties_changed", "area", (700, 659), (700, 659), prop="fill_rgba")],
        left={"use_bars": True, "alpha": True}, right={"use_bars": True, "alpha": True},
    )

    double = line(820, 700, 970, 700)
    add("schalung-doppelt", base + double * 2, base + double * 2 + "% anderer Export\n",
        [expectation("uncertain", "line", (895, 700))] * 2 + dimension_duplicates)

    add(
        "bewehrung-verschoben", steel + curve,
        "q 1 0 0 1 0 11 cm\n" + steel + curve + "Q\n",
        [expectation("moved", "curve", (250, 685), (250, 696))]
        + [expectation("moved", "curve", (x + 5, 525), (x + 5, 536))
           for x in range(205, 916, 26)],
        options={"exclude": ["line", "area", "text", "image"], "max_move_mm": 5},
        left={"use_bars": True}, right={"use_bars": True},
    )

    # A deliberate acceptance gap. A global shift cannot currently be registered.
    add(
        "schalung-versatz-grenzfall", base + line(250, 670, 400, 670),
        base + line(320, 670, 470, 670),
        [expectation("moved", "line", (325, 670), (395, 670))] + dimension_duplicates,
        options={"max_move_mm": 10},
        known="Der bekannte Versatz von 24,7 mm liegt ausserhalb des Suchradius von 10 mm.",
    )
    return cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", nargs="?", type=Path, default=Path("examples/qa"))
    print("\n".join(build(parser.parse_args().destination)))
