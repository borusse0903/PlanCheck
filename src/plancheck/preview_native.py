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
