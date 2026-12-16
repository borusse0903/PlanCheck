from replay import *
import numpy as np
from PIL import Image


def render(a, zoom):
    p = a[0]
    b = p.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
    return np.frombuffer(b.samples_mv, np.uint8).reshape(b.height, b.width, 3).copy()


if __name__ == "__main__":
    root = Path(sys.argv[1])
    for i in map(int, sys.argv[2:]):
        f, r, o = config(root, i)
        a, b = fitz.open(f), fitz.open(o)
        zoom = 3 if b[0].rect.width < 5500 else 2
        x = render(a, zoom)
        y = render(b, zoom)
        dark = x.min(axis=2) < 200
        diff = np.any(x != y, axis=2)
        mask = (y[:, :, 0].astype("i2") - y[:, :, 2] > 32) & diff
        print(i, diff.sum(), mask.sum(), flush=True)
        np.save(f"{i}.mask", mask)
        np.save(f"{i}.dark", dark)
        img = Image.fromarray(y)
        img.thumbnail((1700, 1400))
        img.save(root / f"07-Berichte/Orange{i:02}.png")
        del x, y, diff, mask, dark, img
