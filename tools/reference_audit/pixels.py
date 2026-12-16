"""Conservative pixel-difference containment test, full-page in display coordinates."""

from catalog import *
from PIL import Image, ImageDraw
from scipy.ndimage import maximum_filter


def audit(root, i):
    f, r, o = config(root, i)
    doc = fitz.open(f)
    ref = fitz.open(o)
    a = doc[0]
    b = ref[0]
    if not r["groups"]:
        assert sha(f) == sha(o)
        return [i, 0, 0]
    scale = 1.5
    page = a.get_pixmap(matrix=fitz.Matrix(scale, scale))
    other = b.get_pixmap(matrix=fitz.Matrix(scale, scale))
    orig = np.frombuffer(page.samples_mv, np.uint8).reshape(page.height, page.width, 3)
    changed = np.any(
        orig != np.frombuffer(other.samples_mv, np.uint8).reshape(orig.shape), axis=2
    )
    allowed = Image.new("L", (page.width, page.height))
    draw = ImageDraw.Draw(allowed)
    data = json.loads(
        next((root / "03-Sollgruppen").glob(f"Soll-{i:02}-*")).read_text()
    )
    for g in data["groups"]:
        for x in g["parts"]:
            if "characters" in x:
                rect = fitz.Rect(x["box"]) * a.rotation_matrix * scale
                draw.rectangle(tuple(rect + (-2, -2, 2, 2)), fill=1)
            elif x["role"] == "ends":
                draw.rectangle(
                    tuple(
                        fitz.Rect(x["box"]) * a.rotation_matrix * scale + (-1, -1, 1, 1)
                    ),
                    fill=1,
                )
            else:
                for s in x["segments"]:
                    p = (
                        s["p"]
                        if s["op"] == "l"
                        else [
                            point([s["op"], *s["p"]], t) for t in np.linspace(0, 1, 40)
                        ]
                    )
                    coords = [
                        tuple((fitz.Point(*v) * a.rotation_matrix) * scale) for v in p
                    ]
                    draw.line(
                        coords, fill=1, width=max(1, math.ceil(x["width"] * scale))
                    )
    outside = changed & (maximum_filter(np.asarray(allowed), size=7) == 0)
    return [i, int(changed.sum()), int(outside.sum())]


if __name__ == "__main__":
    root = Path(sys.argv[1])
    for i in map(int, sys.argv[2:]):
        row = audit(root, i)
        print(row, flush=True)
        (root / f"07-Berichte/Pixel-{i:02}.json").write_text(json.dumps(row))
