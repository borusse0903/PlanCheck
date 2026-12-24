"""Verify plain stroke offsets with PDFium, using qpdf for complex syntax."""
from io import BytesIO
import re
import zlib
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
    original = page.Contents
    buf = BytesIO()
    try:
        page.Contents = pdf.make_stream(_tagged(data, positions, prefix))
        # Only the in-memory address probe is discarded immediately.
        pdf.save(buf, compress_streams=False)
    finally:
        page.Contents = original
    with _pdfium_lock, pdfium.PdfDocument(buf.getvalue()) as doc:
        probe = doc[index]
        try:
            return _offsets(probe, doc, frame, prefix, positions)
        finally:
            probe.close()


def _tagged(data, positions, prefix):
    marker = b"/" + prefix.encode()
    tagged = BytesIO()
    last = 0
    for pos in positions:
        tagged.write(data[last:pos])
        tagged.write(marker + str(pos).encode() + b" BMC " + data[pos:pos+1] + b" EMC ")
        last = pos + 1
    tagged.write(data[last:])
    return tagged.getvalue()


def _offsets(probe, doc, frame, prefix, positions):
    offsets = set()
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


# Restrict the single-pass probe to unambiguous command pairs. The
# preceding path operator consumes its operands. Names cannot match
# because the left boundary must be whitespace. Ignore literal strings
# and comments, reject nested strings and binary/compound constructs.
_SPECIAL = re.compile(rb"[()%<>\[\]{}]|BI")
_STRING = re.compile(rb"\((?:[^()\\]++|\\[\s\S])*+\)")
_COMMENT = re.compile(rb"%[^\r\n]*")
_SPACE = rb"[\x00\t\n\f\r ]"
_PAIR = re.compile(_SPACE + rb"(?:[mlchvy]|re)" + _SPACE + rb"++([Ss])(?=" + _SPACE + rb"|$)")


def _simple_offsets(data):
    from .preview_native import offsets
    native = offsets(data)
    if native is not None:
        return native
    start = 0
    positions = []
    while True:
        special = _SPECIAL.search(data, start)
        stop = special.start() if special else len(data)
        # Match against the entire buffer, so a slice boundary cannot
        # masquerade as an end-of-file delimiter.
        for match in _PAIR.finditer(data, start, stop):
            if match.end() < stop or not special:
                positions.append(match.start(1))
        if not special:
            return positions
        skip = {b"(": _STRING, b"%": _COMMENT}.get(special.group())
        literal = skip and skip.match(data, stop)
        if not literal:
            return None
        start = literal.end()


def detach_tagged(pdf):
    """Resolve borders and source offsets in one PDFium traversal.

    Coalesce split page streams with qpdf. Never install probe content in
    the output. Unsupported syntax or missing marks use the original path.
    """
    if len(pdf.pages) != 1:
        return False
    page = pdf.pages[0]
    original = page.obj.get("/Contents")
    if isinstance(original, pikepdf.Array):
        try:
            page.contents_coalesce()
            if isinstance(page.Contents, pikepdf.Stream):
                if _detach_stream(pdf, page, page.Contents):
                    return True
        except pikepdf.PdfError:
            pass
        page.Contents = original
        return False
    return isinstance(original, pikepdf.Stream) and _detach_stream(pdf, page, original)


def _detach_stream(pdf, page, original):
    from math import isfinite
    from .extract import _layout_layers
    from .plan_frame import probe_frame

    try:
        unit = float(page.obj.get("/UserUnit", 1))
        if not isfinite(unit) or unit <= 0:
            return False
        data = bytearray(original.read_bytes())
        positions = _simple_offsets(data)
        if positions is None:
            positions = _positions(page, data)
        if not positions:
            return False
        prefix = "PC" + uuid4().hex
        buf = BytesIO()
        try:
            page.Contents = pdf.make_stream(_tagged(data, positions, prefix))
            pdf.save(buf, compress_streams=False)
        finally:
            page.Contents = original
        layers, _ = _layout_layers(pdf)
        if layers is not None:
            layers = dict.fromkeys(layers, True)
        with _pdfium_lock, pdfium.PdfDocument(buf.getvalue()) as doc:
            probe = doc[0]
            try:
                frame = probe_frame(probe, unit, layers)
                if not frame:
                    return True
                offsets = _offsets(probe, doc, frame, prefix, positions)
            finally:
                probe.close()
        for pos in offsets:
            data[pos] = ord("n")
        commands = pikepdf.unparse_content_stream(frame_stream(frame, "original"))
        page.Contents = preview_stream(pdf, b"q\n" + data + b"\nQ\n" + commands)
        return True
    except (ValueError, pikepdf.PdfError, pdfium.PdfiumError):
        return False


def preview_stream(pdf, data):
    """Compress large private streams once, before qpdf serializes the base."""
    if len(data) < 256 * 1024:
        return pdf.make_stream(data)
    return pdf.make_stream(zlib.compress(data, level=1), Filter=pikepdf.Name.FlateDecode)
