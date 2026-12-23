"""Isolated optional MuPDF lab. No project imports, persistent output or edits."""
import hashlib
import json
from pathlib import Path
from time import process_time

import fitz


def paint(obj, matrix):
    start = process_time()
    pix = obj.get_pixmap(matrix=matrix, alpha=False)
    return process_time() - start, hashlib.sha256(pix.samples).hexdigest()


for n, path in enumerate(sorted(Path("pdf").glob("*.pdf")), 1):
    for j in range(5):
        with fitz.open(path) as doc:
            enabled = [x for x in doc.layer_ui_configs() if x["on"] and not x["locked"]]
            if not enabled:
                break
            index = enabled[0]["number"]
            page = doc[0]
            scale = 960 / max(page.rect.width, page.rect.height)
            matrix = fitz.Matrix(scale, scale)
            before = paint(page, matrix)
            display = page.get_displaylist()
            start = process_time()
            doc.set_layer_ui_config(index, action=1)
            off = paint(page, matrix)
            cpu = process_time() - start
            cached = paint(display, matrix)
            doc.set_layer_ui_config(index, action=0)
            back = paint(page, matrix)
            print(json.dumps([n, j, cpu, before, off, cached, back]), flush=True)
