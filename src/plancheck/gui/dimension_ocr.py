"""Optional local OCR of the vector labels attached to one selected chain."""

from functools import lru_cache
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw

from .dimension_values import LabelEvidence, check_measurements


def _glyph_image(coordinates):
    points = [p for pair in coordinates for p in pair]
    left = min(x for x, _ in points)
    top = max(y for _, y in points)
    scale = 92 / (top - min(y for _, y in points))
    mapped = [tuple((round(20 + (x-left)*scale), round(20 + (top-y)*scale)) for x, y in pair)
              for pair in coordinates]
    image = Image.new("L", (max(x for pair in mapped for x, _ in pair) + 21, 133), 255)
    draw = ImageDraw.Draw(image)
    for a, b in mapped:
        draw.line((a, b), fill=0, width=8)
        for x, y in (a, b):
            draw.ellipse((x-3, y-3, x+3, y+3), fill=0)
    return image


def _read_pages(executable, filelist, mode, count):
    try:
        result = subprocess.run(
            [executable, str(filelist), "stdout", "--psm", str(mode),
             "-c", "tessedit_char_whitelist=0123456789.,"],
            capture_output=True, encoding="utf-8", timeout=12, check=True,
            env=os.environ | {"OMP_THREAD_LIMIT": "1"},
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, UnicodeError, subprocess.SubprocessError):
        return ("",) * count
    pages = result.stdout.split("\f")
    if len(pages) != count:
        return ("",) * count
    return tuple(page.strip() for page in pages)


@lru_cache(maxsize=24)
def _check_drawn(stations, axis, labels, leaders, executable):
    if not executable:
        return ()
    ux, uy = axis
    pending = []
    with TemporaryDirectory(prefix="plancheck-measure-") as directory:
        folder = Path(directory)
        for index, marks in enumerate(labels):
            if not marks:
                continue
            coordinates = [tuple((x * ux + y * uy, y * ux - x * uy) for x, y in (mark.start, mark.end))
                           for mark in marks]
            along = [x for points in coordinates for x, _ in points]
            destination = folder / f"{index}.png"
            _glyph_image(coordinates).save(destination)
            pending.append((index, (min(along)+max(along))/2, destination))
        if not pending:
            return ()
        filelist = folder / "pages.txt"
        filelist.write_text("".join(f"{path}\n" for _, _, path in pending), encoding="utf-8")
        original = _read_pages(executable, filelist, 7, len(pending))
        alternative = _read_pages(executable, filelist, 13, len(pending))
    labels = [LabelEvidence(text, (other,), center, index, leaders[index])
              for (index, center, _), text, other in zip(pending, original, alternative)]
    return check_measurements(stations, labels)


def check_drawn_dimension(group):
    return _check_drawn(group.stations, group.axis, group.labels, group.leaders, shutil.which("tesseract"))
