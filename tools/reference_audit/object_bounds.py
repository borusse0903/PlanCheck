"""Cross-check supplied historical top-level object indices, without guessing offsets."""

from inventory import *
import pypdfium2 as pdfium
from pypdfium2 import raw


def check(root):
    folder = root / "05-Konfliktfaelle"
    rows = json.loads((folder / "Quellpunkte.json").read_text())
    for i in sorted({c["plan"] for c in rows}):
        f = sources(root)[i - 1]
        d = fitz.open(f)
        page = d[0]
        pdf = pdfium.PdfDocument(f)
        p = pdf[0]
        for c in rows:
            if i != c["plan"]:
                continue
            checks = []
            for j in [c["historicalAxis"], int(c["historicalCompetitor"])]:
                assert 0 <= j < raw.FPDFPage_CountObjects(p)
                obj = raw.FPDFPage_GetObject(p, j)
                box = [raw.c_float() for _ in range(4)]
                assert raw.FPDFPageObj_GetBounds(obj, *box)
                rect = fitz.Rect(*[u.value for u in box]) * page.transformation_matrix
                checks.append(
                    dict(
                        index=j,
                        type=raw.FPDFPageObj_GetType(obj),
                        xyBox=list(rect),
                        inside=fitz.Point(*c["xy"]) in rect,
                    )
                )
            c["pdfium"] = checks
        p.close()
        pdf.close()
    (folder / "Objektabgleich.json").write_text(json.dumps(rows, indent=2))


if __name__ == "__main__":
    check(Path(sys.argv[1]))
