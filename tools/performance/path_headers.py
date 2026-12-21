"""Offline cross-check of root path metadata using a trusted path_batch build."""
import ctypes as c
from hashlib import sha256
import sys
import time

import pypdfium2 as pdfium
from pypdfium2 import raw as r


class Header(c.Structure):
    _fields_ = [(k, c.c_int32) for k in ("object", "segments", "marks", "fill", "stroke")] + [
        (k, c.c_float) for k in ("left", "bottom", "right", "top", "width")
    ] + [("matrix", r.FS_MATRIX)]


def compare(lib, path):
    scan = lib.scan_headers
    scan.argtypes = [c.c_void_p, c.c_int, c.c_int, c.POINTER(Header), c.c_int] + [c.c_void_p]*8
    functions = (r.FPDFPage_GetObject, r.FPDFPageObj_GetType, r.FPDFPath_CountSegments,
                 r.FPDFPageObj_CountMarks, r.FPDFPath_GetDrawMode, r.FPDFPageObj_GetBounds,
                 r.FPDFPageObj_GetStrokeWidth, r.FPDFPageObj_GetMatrix)
    get, kind, count, marks, mode, bounds, width, matrix = functions
    with pdfium.PdfDocument(path) as doc:
        page = doc[0]
        size = r.FPDFPage_CountObjects(page)
        if size < 0:
            raise ValueError("object count")
        buf = (Header * 256)()
        expected = None
        for native in (False, True, True, False):
            digest = sha256()
            total = 0
            start = time.perf_counter()
            for a in range(0, size, len(buf)):
                b = min(size, a+len(buf))
                if native:
                    n = scan(page, a, b, buf, len(buf), *functions)
                    if n < 0:
                        raise ValueError(n)
                else:
                    n = 0
                    for i in range(a, b):
                        obj = get(page, i)
                        if kind(obj) != r.FPDF_PAGEOBJ_PATH:
                            continue
                        f, s = c.c_int(), c.c_int()
                        box = [c.c_float() for _ in range(4)]
                        w, m = c.c_float(), r.FS_MATRIX()
                        if not (mode(obj, f, s) and bounds(obj, *box)
                                and width(obj, w) and matrix(obj, m)):
                            raise ValueError("header")
                        buf[n] = Header(i, count(obj), marks(obj), f, s, *box, w, m)
                        n += 1
                digest.update(c.string_at(buf, n*c.sizeof(Header)))
                total += n
            elapsed = time.perf_counter()-start
            if expected is not None and expected != digest.digest():
                raise ValueError("metadata mismatch")
            expected = digest.digest()
            print(size, total, native, elapsed, flush=True)


if __name__ == "__main__":
    library = c.CDLL(sys.argv[1])
    for filename in sys.argv[2:]:
        compare(library, filename)
