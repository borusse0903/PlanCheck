"""Opt-in preview probe for the research branch. No native handles retained."""
import ctypes as c
from functools import lru_cache
import os
from pathlib import Path


@lru_cache(maxsize=1)
def library():
    path = os.environ.get("PLANCHECK_P48_PROBE")
    if not path or not Path(path).is_absolute() or c.sizeof(c.c_void_p) != 8:
        return None
    try:
        lib = c.CDLL(path)
        ints = c.POINTER(c.c_int)
        lib.pc_mask.argtypes = [c.c_void_p, c.c_int]
        lib.pc_offsets.argtypes = [c.c_void_p, c.c_int, ints, c.c_int]
        lib.pc_candidates.argtypes = [c.c_void_p, c.c_int, c.c_int,
                                     *([c.c_double] * 4), *([c.c_void_p] * 4), ints]
        return lib
    except (OSError, AttributeError):
        return None


def offsets(data):
    lib = library()
    if not lib or not isinstance(data, bytearray) or not 0 < len(data) < 2**30:
        return None
    size = min(len(data) // 4 + 1, 2000000)
    out = (c.c_int * size)()
    n = lib.pc_offsets((c.c_ubyte * len(data)).from_buffer(data), len(data), out, size)
    return out[:n] if 0 <= n <= size else None


def candidates(page, raw, count, limits):
    lib = library()
    if not lib or not 0 < count <= 2000000:
        return None
    out = (c.c_int * count)()
    n = lib.pc_candidates(page, count, raw.FPDF_PAGEOBJ_PATH, *limits,
                          raw.FPDFPage_GetObject, raw.FPDFPageObj_GetType,
                          raw.FPDFPageObj_GetBounds, raw.FPDFPath_GetDrawMode, out)
    return out[:n] if 0 <= n <= count else None


def mask(data):
    lib = library()
    if not lib or not 0 < len(data) < 2**30:
        return None
    masked = bytearray(data)
    if lib.pc_mask((c.c_ubyte * len(data)).from_buffer(masked), len(data)):
        return masked
    return None


def line_reader(raw):
    lib = library()
    if not lib or not hasattr(lib, "pc_lines"):
        return None
    lib.pc_lines.argtypes = [*([c.c_void_p] * 7), *([c.c_int] * 3),
                             c.POINTER(c.c_double), c.c_int]
    buf = (c.c_double * 4096)()
    args = (raw.FPDFPath_CountSegments, raw.FPDFPath_GetPathSegment,
            raw.FPDFPathSegment_GetType, raw.FPDFPathSegment_GetPoint,
            raw.FPDFPathSegment_GetClose, raw.FPDFPageObj_GetMatrix,
            raw.FPDF_SEGMENT_MOVETO, raw.FPDF_SEGMENT_LINETO, raw.FPDF_SEGMENT_BEZIERTO,
            buf, len(buf) // 4)

    def read(handle):
        n = lib.pc_lines(handle, *args)
        if not 0 <= n <= len(buf) // 4:
            return None
        return [((buf[i], buf[i+1]), (buf[i+2], buf[i+3])) for i in range(0, 4*n, 4)]

    return read


def fills(data):
    lib = library()
    if not hasattr(lib, "pc_fills") or not 0 < len(data) <= 64 * 1024**2:
        return None
    masked = mask(data)
    if masked is None:
        return None
    limit = 16384
    records = (c.c_int * (5 * limit))()
    lib.pc_fills.argtypes = [c.c_void_p, c.c_int, c.c_void_p, c.c_int]
    n = lib.pc_fills((c.c_ubyte * len(masked)).from_buffer(masked), len(data), records, limit)
    if 0 < n <= limit:
        return [records[i:i+5] for i in range(0, 5*n, 5)]
    return None
