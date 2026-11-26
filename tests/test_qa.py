"""Regressionen für CAD-nahe Zeichnungen und lokal ergänzte CAD-Paare."""

import json
from pathlib import Path

import pytest

from qa.run import evaluate, manifests

ROOT = Path(__file__).resolve().parents[1]
SYNTHETIC = ROOT / "examples" / "qa"
CAD = ROOT / "qa" / "cad"


@pytest.mark.parametrize("manifest", [*manifests(SYNTHETIC), *manifests(CAD)],
                         ids=lambda path: path.parent.name)
def test_annotated_pair(manifest, tmp_path):
    spec = json.loads(manifest.read_text(encoding="utf-8"))
    left, right = (manifest.parent / spec[key] for key in ("before", "after"))
    source_contents = left.read_bytes(), right.read_bytes()
    outcome = evaluate(manifest, tmp_path)
    assert (left.read_bytes(), right.read_bytes()) == source_contents
    assert outcome["export"]["marked"] == outcome["correct"] + outcome["false_positive"]
    baseline = spec.get("baseline_gap", {})
    for key in ("false_positive", "missed"):
        assert outcome[key] <= baseline.get(key, 0), outcome
    assert outcome["ambiguous"] == outcome["expected_ambiguous_matched"], outcome


def test_dense_duplicates_share_candidate_search(monkeypatch, tmp_path):
    from plancheck import compare_pdfs
    from plancheck.compare import _Matcher
    from qa.synthetic import line, make

    calls = []
    original = _Matcher._find_candidates

    def counted(self, index, stage):
        calls.append(stage)
        return original(self, index, stage)

    monkeypatch.setattr(_Matcher, "_find_candidates", counted)
    path = tmp_path / "duplicates.pdf"
    target = tmp_path / "duplicates-after.pdf"
    content = line(50, 250, 500, 250) * 512
    make(path, content)
    make(target, content + "% anderer Export\n")
    page, = compare_pdfs(path, target).pages
    assert calls == ["unchanged"]
    assert len(page.changes) == 512
    assert all(change.category == "uncertain" for change in page.changes)
    assert all(change.candidate_after_ids is page.changes[0].candidate_after_ids for change in page.changes)
    assert len(page.changes[0].candidate_after_ids) == 512


def test_clipping_gap_is_detected_even_with_identical_endpoints(tmp_path):
    from plancheck import compare_pdfs
    from qa.synthetic import make

    before = tmp_path / "before.pdf"
    after = tmp_path / "after.pdf"
    stroke = "0 50 m 100 50 l S Q"
    make(before, "q 10 10 80 50 re W n " + stroke)
    make(after, "q 10 10 m 90 10 l 90 60 l 70 60 l 70 35 l 30 35 l 30 60 l 10 60 l h W n " + stroke)
    change, = compare_pdfs(before, after).pages[0].changes
    assert change.category == "geometry_changed"
