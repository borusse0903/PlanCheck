import json
import subprocess
import sys
from pathlib import Path

import pikepdf
import pytest


@pytest.mark.parametrize("analysis", [False, True])
def test_probe(tmp_path, analysis):
    pytest.importorskip("PySide6")
    pdf = tmp_path / "private-name.pdf"
    with pikepdf.new() as doc:
        page = doc.add_blank_page(page_size=(1200, 900))
        page.Contents = doc.make_stream(b"50 50 m 500 500 l S")
        doc.save(pdf)
    script = Path(__file__).with_name("probe.py").resolve()
    cmd = [sys.executable, str(script), "--runs", "1", str(pdf)]
    if analysis:
        cmd.append("--analysis")
    subprocess.run(cmd, cwd=tmp_path, check=True, timeout=60)
    data = next(tmp_path.glob("diagnose-*.jsonl")).read_text(encoding="utf8")
    assert pdf.name not in data
    rows = list(map(json.loads, data.splitlines()))
    assert rows[0]["analysis"] == analysis
    assert [r["task"] for r in rows if "task" in r] == [
        "open",
        "zoom",
        "return",
        "repeat",
        "burst",
        "pan",
        "pan_repeat",
        "drain",
    ]
    assert all(r["ms"] >= 0 and r["pump_ms"]["n"] for r in rows if "task" in r)
    if analysis:
        assert any(r.get("preparation_ok") for r in rows)
