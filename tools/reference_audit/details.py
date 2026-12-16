from catalog import *


def detail(page, dl, xy, path, width=65, height=32, scale=12):
    x, y = fitz.Point(*xy) * page.rotation_matrix
    clip = fitz.Rect(x - width / 2, y - height / 2, x + width / 2, y + height / 2)
    pix = dl.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=clip)
    pix.save(path)
    return dict(file=path.name, pixelOrigin=[pix.x, pix.y], scale=scale)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    dest = root / "05-Konfliktfaelle/Details"
    for i in map(int, sys.argv[2:]):
        f, r, o = config(root, i)
        d = fitz.open(o)
        a = d[0]
        dl = a.get_displaylist()
        points = json.loads((root / "05-Konfliktfaelle/Quellpunkte.json").read_text())
        for c in points:
            if c["plan"] == i:
                detail(a, dl, c["xy"], dest / (c["id"] + ".png"))
        if (root / "05-Konfliktfaelle/Ausschnitte.json").exists():
            for c in json.loads(
                (root / "05-Konfliktfaelle/Ausschnitte.json").read_text()
            ):
                if c["plan"] == i:
                    detail(a, dl, c["xy"], dest / (c["id"] + ".png"), *c["size"])
