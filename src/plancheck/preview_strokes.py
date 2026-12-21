"""Verify direct stroke offsets against both qpdf and PDFium before editing a preview."""
from io import BytesIO
import re
from uuid import uuid4

import pikepdf
import pypdfium2 as pdfium
from pypdfium2 import raw

from .extract import _marked_names, _pdfium_lock
from .plan_frame import frame_stream

# Deliberate superset: every legal standalone S/s, even inside comments,
# names or strings. Any extra match invalidates the operator count.
_OTHER = rb"[^\x00\t\n\f\r ()<>\[\]{}/%]"
_REGULAR = re.compile(_OTHER)
# Scan for the rare operator first, then check its left boundary.
_STROKE = re.compile(rb"[Ss](?!" + _OTHER + rb")")


def _positions(page, data):
    ops = pikepdf.parse_content_stream(page, operators="S s BI ID EI")
    positions = [m.start() for m in _STROKE.finditer(data)
                 if not m.start() or not _REGULAR.match(data, m.start() - 1)]
    if len(positions) != len(ops) or any(
        str(op.operator) != chr(data[pos]) or op.operands for op, pos in zip(ops, positions)
    ):
        raise ValueError("Mehrdeutige Strichoperation")
    return positions


def _verified_offsets(pdf, index, frame, data):
    page = pdf.pages[index]
    positions = _positions(page, data)
    prefix = "PC" + uuid4().hex
    tagged = BytesIO()
    last = 0
    for pos in positions:
        tagged.write(data[last:pos])
        tagged.write(b"/" + prefix.encode() + str(pos).encode() + b" BMC " + data[pos:pos+1] + b" EMC ")
        last = pos + 1
    tagged.write(data[last:])
    original = page.Contents
    buf = BytesIO()
    try:
        page.Contents = pdf.make_stream(tagged.getvalue())
        # Only the in-memory address probe is discarded immediately.
        pdf.save(buf, compress_streams=False)
    finally:
        page.Contents = original
    offsets = set()
    with _pdfium_lock, pdfium.PdfDocument(buf.getvalue()) as doc:
        probe = doc[index]
        try:
            for item in frame:
                handle = raw.FPDFPage_GetObject(probe, item.object_path[0])
                if not handle or raw.FPDFPageObj_GetType(handle) != raw.FPDF_PAGEOBJ_PATH:
                    raise ValueError("Pfadadresse")
                obj = pdfium.PdfObject(handle, page=probe, pdf=doc)
                if any(abs(a-b) > .01 for a, b in zip(obj.get_bounds(), item.bounds)):
                    raise ValueError("Abweichende Pfadgrenzen")
                offset, = [int(name[len(prefix):]) for name in _marked_names(obj)
                           if name and name.startswith(prefix)]
                offsets.add(offset)
        finally:
            probe.close()
    if len(offsets) != len(frame) or not offsets.issubset(positions):
        raise ValueError("Keine eindeutige Strichzuordnung")
    return offsets


def rewrite_preview(pdf, frames):
    # Commit only after every page has passed verification. A plain stroke
    # consumes one path. All other paint types retain the general route.
    streams = {}
    try:
        for index, frame in frames.items():
            page = pdf.pages[index]
            original = page.Contents
            try:
                # qpdf handles token boundaries across component streams.
                if isinstance(original, pikepdf.Array):
                    page.contents_coalesce()
                data = bytearray(page.Contents.read_bytes())
                offsets = _verified_offsets(pdf, index, frame, data)
            finally:
                page.Contents = original
            for offset in offsets:
                data[offset] = ord("n")
            commands = pikepdf.unparse_content_stream(frame_stream(frame, "original"))
            streams[index] = pdf.make_stream(b"q\n" + data + b"\nQ\n" + commands)
    except (ValueError, pikepdf.PdfError, pdfium.PdfiumError):
        return False
    for index, stream in streams.items():
        pdf.pages[index].Contents = stream
    return True
