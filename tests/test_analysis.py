import json
import subprocess
import sys

from plancheck import analyze_pdf
from plancheck.model import ImageElement, PathElement, TextElement


def test_drawing_extracts_nested_geometry(drawing):
    page, blank = analyze_pdf(drawing).pages
    assert (page.number, page.rotation, page.user_unit) == (1, 90, 2)
    assert page.bounds == (5, 10, 380, 480)
    assert page.warnings == ()
    assert blank.elements == ()
    direct, path, text, image, repeated_path, repeated_text, repeated_image = page.elements
    assert direct.segments[1].points == ((20, 10),)
    assert direct.style.dash_array == ()
    assert isinstance(path, PathElement)
    assert path.object_path == (1, 0, 0)
    assert path.stroked
    assert path.style.fill_rule == "evenodd"
    assert path.style.stroke_rgba == (255, 0, 0, 255)
    assert path.style.fill_rgba == (0, 255, 0, 255)
    assert path.style.stroke_width == 2
    assert path.style.dash_array == (3, 4)
    assert path.style.dash_phase == 1
    assert path.style.line_cap == 1
    assert path.style.line_join == 2
    move, line, cubic, closing_line = path.segments
    assert move.points == ((127, 47),)
    assert line.points == ((121, 51),)
    assert cubic.kind == "cubic"
    assert cubic.points == ((115, 55), (109, 59), (103, 63))
    assert closing_line.points == move.points
    assert closing_line.closes_subpath
    assert repeated_path.object_path == (2, 0, 0)
    assert repeated_path.segments[0].points == ((127, 173),)
    assert isinstance(text, TextElement)
    assert text.text == repeated_text.text == "Plan"
    assert 90 < text.bounds[0] < 125
    assert 45 < text.bounds[1] < 60
    assert isinstance(image, ImageElement)
    assert image.pixel_size == (1, 1)
    assert image.quad == ((112, 57), (112, 65), (97, 65), (97, 57))
    assert repeated_image.bounds == (137, 188, 145, 203)


def test_depth_limit_is_visible(drawing):
    page = analyze_pdf(drawing, max_form_depth=1).pages[0]
    assert len(page.elements) == 1
    assert len(page.warnings) == 2
    assert all("Maximale Form-Tiefe" in warning for warning in page.warnings)


def test_cli_json_and_input_protection(drawing, tmp_path):
    output = tmp_path / "result.json"
    command = [sys.executable, "-m", "plancheck", str(drawing)]
    subprocess.run([*command, str(output)], check=True)
    data = json.loads(output.read_text(encoding="utf-8"))
    assert data["schema_version"] == 1
    assert data["pages"][0]["elements"][2]["text"] == "Plan"
    original = drawing.read_bytes()
    result = subprocess.run([*command, str(drawing)], capture_output=True)
    assert result.returncode == 1
    assert drawing.read_bytes() == original


def test_cli_rejects_invalid_pdf(tmp_path):
    source = tmp_path / "invalid.pdf"
    source.write_text("invalid")
    output = tmp_path / "result.json"
    result = subprocess.run(
        [sys.executable, "-m", "plancheck", str(source), str(output)], capture_output=True,
    )
    assert result.returncode == 1
    assert b"plancheck:" in result.stderr
    assert not output.exists()


def test_local_path_matrix_and_fill_only(tmp_path):
    import pikepdf

    source = tmp_path / "local.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page()
        page.Contents = pdf.make_stream(
            b"q 2 1 0 3 16 27 cm 0 0 1 rg "
            b"0 0 m 1 0 2 1 3 2 c 4 3 5 4 6 5 c f Q"
        )
        pdf.save(source)

    page = analyze_pdf(source).pages[0]
    assert page.warnings == ()
    path, = page.elements
    assert not path.stroked
    assert path.style.stroke_width is None
    assert path.style.fill_rule == "nonzero"
    assert path.style.fill_rgba == (0, 0, 255, 255)
    assert [segment.kind for segment in path.segments] == ["move", "cubic", "cubic"]
    assert path.segments[0].points == ((16, 27),)
    assert path.segments[1].points == ((18, 28), (20, 32), (22, 36))
    assert path.segments[2].points == ((24, 40), (26, 44), (28, 48))
