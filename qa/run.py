"""Bewertet definierte Änderungen und prüft gespeicherte Vektor-PDFs erneut."""

import argparse
from collections import Counter
import json
from math import dist
from pathlib import Path
import re

import pypdfium2 as pdfium

from plancheck import ComparisonOptions, compare_pdfs, export_pdf_result

COUNTS = ("correct", "false_positive", "missed", "ambiguous")


def _center(ref):
    x0, y0, x1, y1 = ref.bounds_mm
    return (x0 + x1) / 2, (y0 + y1) / 2


def _matches(expected, actual):
    number, change, left, right = actual
    if (number, change.category) != (expected["page"], expected["category"]):
        return False
    if (left or right).kind != expected["kind"]:
        return False
    if expected.get("property") and expected["property"] not in change.changed_properties:
        return False
    return all(
        key not in expected or ref is not None
        and dist(expected[key], _center(ref)) <= expected.get("radius_mm", 0.5)
        for key, ref in (("before_mm", left), ("after_mm", right))
    )


def _description(actual):
    page, change, left, right = actual
    return {
        "page": page, "category": change.category, "kind": (left or right).kind,
        "before_mm": _center(left) if left else None,
        "after_mm": _center(right) if right else None,
        "reason": change.reason, "properties": change.changed_properties,
    }


def score(result, expected):
    actual = []
    for position, page in enumerate(result.pages, start=1):
        for change in page.changes:
            if change.category == "unchanged":
                continue
            left = page.before_elements[change.before_id] if change.before_id is not None else None
            right = page.after_elements[change.after_id] if change.after_id is not None else None
            actual.append((page.before_page or page.after_page or position, change, left, right))

    candidates = [
        [index for index, item in enumerate(actual) if _matches(oracle, item)]
        for oracle in expected
    ]
    assignments = {}

    def assign(target, visited):
        for current in candidates[target]:
            if current in visited:
                continue
            visited.add(current)
            if current not in assignments or assign(assignments[current], visited):
                assignments[current] = target
                return True
        return False

    for target in sorted(range(len(expected)), key=lambda index: len(candidates[index])):
        assign(target, set())
    accounted = set(assignments.values())
    missed = [item for index, item in enumerate(expected) if index not in accounted]
    false = [
        _description(item) for index, item in enumerate(actual)
        if index not in assignments and item[1].category != "uncertain"
    ]
    ambiguous = [_description(item) for item in actual if item[1].category == "uncertain"]
    confirmed = sum(actual[index][1].category != "uncertain" for index in assignments)
    return {
        "correct": confirmed,
        "false_positive": len(false),
        "missed": len(missed),
        "ambiguous": len(ambiguous),
        "expected_ambiguous_matched": len(assignments) - confirmed,
        "false_details": false,
        "missed_details": missed,
        "ambiguous_details": ambiguous,
    }


def evaluate(manifest, rendered_output=None):
    spec = json.loads(manifest.read_text(encoding="utf-8"))
    if not re.fullmatch(r"[\w.-]+", spec["id"]) or spec["id"] in {".", ".."}:
        raise ValueError(f"Ungültige Fall-ID in {manifest}")
    before, after = (manifest.parent / spec[key] for key in ("before", "after"))
    options = ComparisonOptions(**spec.get("comparison", {}))
    result = compare_pdfs(before, after, options)
    outcome = score(result, spec["expected"])
    outcome["id"] = spec["id"]
    if rendered_output is not None:
        rendered_output.mkdir(parents=True, exist_ok=True)
        destination = rendered_output / f"{spec['id']}.pdf"
        export = export_pdf_result(before, after, destination, options)
        with pdfium.PdfDocument(destination) as pdf:
            assert len(pdf) == export.pages > 0
            pages_with_ink = 0
            for page in pdf:
                try:
                    bitmap = page.render(scale=0.65)
                    try:
                        assert bitmap.width > 0 and bitmap.height > 0
                        if bitmap.to_pil().convert("L").getextrema()[0] < 255:
                            pages_with_ink += 1
                    finally:
                        bitmap.close()
                finally:
                    page.close()
        if spec.get("expect_ink") and not pages_with_ink:
            raise AssertionError(f"Ergebnis zu {spec['id']} enthält keine sichtbaren Pixel")
        outcome["export"] = {
            "pages": export.pages, "marked": export.marked_changes, "warnings": export.warnings,
            "pages_with_ink": pages_with_ink,
        }
    return outcome


def manifests(root):
    return sorted(root.glob("*/case.json"))


def run(root, rendered_output=None):
    cases = [evaluate(path, rendered_output) for path in manifests(root)]
    totals = Counter()
    for case in cases:
        for key in COUNTS:
            totals[key] += case[key]
    return {"cases": cases, "totals": dict(totals)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", nargs="?", type=Path, default=Path("examples/qa"))
    parser.add_argument("--exports", type=Path)
    parser.add_argument("--json", type=Path)
    args = parser.parse_args()
    result = run(args.cases, args.exports)
    if not result["cases"]:
        parser.exit(2, f"Keine Fallmanifeste in {args.cases}\n")
    for case in result["cases"]:
        print(case["id"], " ".join(f"{key}={case[key]}" for key in COUNTS))
    print("Gesamt", result["totals"])
    if args.json:
        args.json.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
