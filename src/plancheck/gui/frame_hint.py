"""Find sheet strokes on the already rendered, immutable source page.

Only plain, ordered root strokes qualify. A failure is an ordinary cache miss.
The document process receives bytes and addresses, never PDFium handles.
"""
import ctypes as c
from hashlib import sha256
from math import isclose, isfinite
import logging
import zlib

import pikepdf
from pypdfium2 import raw

from ..extract import _layout_layers, _pdfium_lock
from ..plan_frame import frame_stream, probe_frame
from ..preview_native import library, mask
from ..preview_strokes import preview_stream
from .frame_base import generation


def _pair(page, data):
    lib = library()
    if not lib or not hasattr(lib, "pc_revision") or lib.pc_revision() != 49:
        return None
    masked = mask(data)
    if masked is None:
        return None
    count = raw.FPDFPage_CountObjects(page)
    if not 0 < count <= 2_000_000:
        return None
    offsets, starts = (c.c_int * count)(), (c.c_int * count)()
    lib.pc_pair.argtypes = [c.c_void_p, c.c_int, c.c_void_p, c.c_int, c.c_int,
                            *([c.c_void_p] * 8)]
    n = lib.pc_pair((c.c_ubyte * len(masked)).from_buffer(masked), len(masked),
                    page, count, raw.FPDF_PAGEOBJ_PATH, raw.FPDFPage_GetObject,
                    raw.FPDFPageObj_GetType, raw.FPDFPath_GetDrawMode,
                    raw.FPDFPath_CountSegments, raw.FPDFPath_GetPathSegment,
                    raw.FPDFPathSegment_GetPoint, offsets, starts)
    return (starts, offsets) if n > 0 else None


def _matches(item, path):
    # Every vertex, in drawing order, must also agree in page coordinates.
    words = path.split()
    if len(words) != 3 * len(item.segments):
        return False
    m = item.transform
    for i, segment in enumerate(item.segments):
        x, y, kind = words[3*i:3*i+3]
        if segment.closes_subpath or (kind, segment.kind) not in ((b'm', 'move'), (b'l', 'line')):
            return False
        pt = m.apply((float(x), float(y)))
        if not all(isclose(a, b, rel_tol=1e-6, abs_tol=.002)
                   for a, b in zip(pt, segment.points[0])):
            return False
    return True


def resolve(pdf, page, data):
    props = pdf.Root.get("/OCProperties")
    if props is not None:
        defaults = props.get("/D", {})
        if defaults.get("/AS") or defaults.get("/RBGroups") or defaults.get("/OFF"):
            return None
        if str(defaults.get("/BaseState", "/ON")) != "/ON":
            return None
        objects = pdf.pages[0].resources.get("/Properties", {})
        if any(node.get("/Type") != pikepdf.Name.OCG for node in objects.values()):
            return None
    pairs = _pair(page, data)
    if pairs is None:
        return None
    starts, offsets = pairs
    unit = float(pdf.pages[0].obj.get("/UserUnit", 1))
    if not isfinite(unit) or unit <= 0:
        return None
    layers, _ = _layout_layers(pdf)
    frame = probe_frame(page, unit, None if layers is None else dict.fromkeys(layers, True))
    if not frame or len(frame) > 1024:
        return None
    hits = []
    for item in frame:
        index, = item.object_path
        end = offsets[index]
        if not end or not _matches(item, data[starts[index]:end]):
            return None
        hits.append(end)
    commands = pikepdf.unparse_content_stream(frame_stream(frame, "original"))
    if len(commands) > 512 * 1024:
        return None
    return sha256(data).hexdigest(), hits, commands.decode('ascii')


def _hint_bytes(stream, limit=64 * 1024**2):
    """Only accelerate plain Flate. The worker independently decodes via qpdf."""
    if (stream.get("/Filter") != pikepdf.Name.FlateDecode
            or "/DecodeParms" in stream or "/F" in stream
            or not 0 < int(stream.get("/Length", 0)) <= limit):
        data = stream.read_bytes()
        return data if len(data) <= limit else None
    decoder = zlib.decompressobj()
    try:
        data = decoder.decompress(stream.read_raw_bytes(), limit + 1)
    except zlib.error:
        return None
    if len(data) > limit or not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
        return None
    return data


def hint(session, stamp):
    """Called only by a background job. Never reopen a discarded page."""
    if not library() or session.retired or session.key != (stamp, 0):
        return None
    if hasattr(session, 'frame_result') and session.frame_result[0] == stamp:
        return session.frame_result[1]
    result = None
    try:
        if generation(stamp[0]) != stamp:
            return None
        with pikepdf.open(stamp[0]) as pdf:
            if len(pdf.pages) != 1 or not isinstance(pdf.pages[0].obj.get('/Contents'), pikepdf.Stream):
                return None
            data = _hint_bytes(pdf.pages[0].Contents)
            if data is None:
                return None
            with _pdfium_lock:
                if session.retired or session.key != (stamp, 0):
                    return None
                result = resolve(pdf, session.page, data)
        if generation(stamp[0]) != stamp:
            return None
        session.frame_result = stamp, result
    except Exception as exc:
        logging.debug("Rahmenprobe verworfen: %s", type(exc).__name__)
    return result


def apply_hint(pdf, result):
    if not result or len(pdf.pages) != 1:
        return False
    digest, hits, commands = result
    page = pdf.pages[0]
    if not isinstance(page.obj.get('/Contents'), pikepdf.Stream):
        return False
    data = bytearray(page.Contents.read_bytes())
    if (sha256(data).hexdigest() != digest or not hits or len(hits) != len(set(hits))
            or any(not 0 < pos < len(data) or data[pos] != ord("S") for pos in hits)):
        return False
    for pos in hits:
        data[pos] = ord("n")
    page.Contents = preview_stream(pdf, b"q\n" + data + b"\nQ\n" + commands.encode('ascii'))
    return True
