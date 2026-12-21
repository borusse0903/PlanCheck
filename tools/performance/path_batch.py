"""Private offline timing. Run only with your own trusted build of path_batch.c."""
import ctypes as c
from hashlib import sha256
import sys
import time

import pypdfium2 as pdfium
from pypdfium2 import raw as r


class Point(c.Structure):
    _fields_ = [(name, c.c_int32) for name in ("object", "segment", "kind", "closed")] + [
        ("x", c.c_float), ("y", c.c_float)]


def compare(library, path):
    scan = library.scan_paths
    scan.argtypes = [c.c_void_p, c.c_int, c.c_int, c.POINTER(Point), c.c_int] + [c.c_void_p]*7
    functions = (r.FPDFPage_GetObject, r.FPDFPageObj_GetType, r.FPDFPath_CountSegments,
                 r.FPDFPath_GetPathSegment, r.FPDFPathSegment_GetType,
                 r.FPDFPathSegment_GetClose, r.FPDFPathSegment_GetPoint)
    get, kind, count, segment, opcode, closed, point = functions
    with pdfium.PdfDocument(path) as doc:
        page = doc[0]
        size = r.FPDFPage_CountObjects(page)
        if size < 0:
            raise ValueError("object count")
        buf = (Point * 262144)()
        expected = None
        for native in (False, True, True, False):
            digest = sha256()
            total = 0
            start = time.perf_counter()
            for a in range(0, size, 256):
                b = min(size, a+256)
                if native:
                    n = scan(page, a, b, buf, len(buf), *functions)
                    if n < 0:
                        raise ValueError(n)
                else:
                    n = 0
                    x, y = c.c_float(), c.c_float()
                    for i in range(a, b):
                        obj = get(page, i)
                        if kind(obj) != r.FPDF_PAGEOBJ_PATH:
                            continue
                        for j in range(count(obj)):
                            s = segment(obj, j)
                            if not point(s, x, y):
                                raise ValueError("point")
                            buf[n] = Point(i, j, opcode(s), bool(closed(s)), x.value, y.value)
                            n += 1
                digest.update(c.string_at(buf, n*c.sizeof(Point)))
                total += n
            elapsed = time.perf_counter()-start
            if expected is not None and expected != digest.digest():
                raise ValueError("segment mismatch")
            expected = digest.digest()
            print(size, total, native, elapsed, flush=True)


if __name__ == "__main__":
    lib = c.CDLL(sys.argv[1])
    for filename in sys.argv[2:]:
        compare(lib, filename)
