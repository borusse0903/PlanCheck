import fitz, sys, hashlib, json, re
from pathlib import Path


def sources(root):
    return sorted((Path(root) / "01-Originale").glob("*.pdf"))


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def scan(f):
    d = fitz.open(f)
    a = d[0]
    b = a.get_bboxlog()
    return dict(
        file=f.name,
        bytes=f.stat().st_size,
        sha256=sha(f),
        pages=len(d),
        rect=list(a.rect),
        rotation=a.rotation,
        media=list(a.mediabox),
        crop=list(a.cropbox),
        unit=d.xref_get_key(a.xref, "UserUnit"),
        orientation=(
            "landscape"
            if a.rect.width > a.rect.height
            else "portrait" if a.rect.width < a.rect.height else "square"
        ),
        layers=d.get_ocgs(),
        forms=a.get_xobjects(),
        patterns=[
            i
            for i in range(1, d.xref_length())
            if d.xref_get_key(i, "PatternType")[0] != "null"
        ],
        paint={k: sum(v[0] == k for v in b) for k in set(v[0] for v in b)},
        producer=d.metadata["producer"],
        matrix=list(a.transformation_matrix),
        rotate=list(a.rotation_matrix),
    )


if __name__ == "__main__":
    root = Path(sys.argv[1])
    out = []
    for i, f in enumerate(sources(root), 1):
        x = scan(f)
        out.append(x)
        print(
            i,
            x["paint"],
            [
                v["name"]
                for v in x["layers"].values()
                if re.search("ach|ax|ras", v["name"], re.I)
            ],
            flush=True,
        )
        d = fitz.open(f)
        a = d[0]
        a.get_pixmap(matrix=fitz.Matrix(900 / a.rect.width, 900 / a.rect.width)).save(
            root / "07-Berichte" / f"{i:02}.png"
        )
    (root / "07-Berichte/Inventar.json").write_text(json.dumps(out, indent=1))
