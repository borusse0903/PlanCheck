from catalog import *


def refine(root, i):
    f, r, o = config(root, i)
    doc = fitz.open(o)
    a = doc[0]
    dl = a.get_displaylist()
    path = next((root / "03-Sollgruppen").glob(f"Soll-{i:02}-*"))
    data = json.loads(path.read_text())
    tiles = collections.defaultdict(list)
    for g in data["groups"]:
        for x in g["parts"]:
            for s in x.get("segments", []):
                if s.get("visibility"):
                    p = np.mean(s["p"], axis=0)
                    v = fitz.Point(*p) * a.rotation_matrix
                    tiles[int(v.x // 800), int(v.y // 700)].append((g, x, s))
    for (u, v), checks in tiles.items():
        rect = fitz.Rect(u * 800 - 10, v * 700 - 10, u * 800 + 810, v * 700 + 710)
        z = 6
        pix = dl.get_pixmap(matrix=fitz.Matrix(z, z), clip=rect)
        buf = np.frombuffer(pix.samples_mv, np.uint8).reshape(pix.height, pix.width, 3)
        for g, x, s in checks:
            for t in np.linspace(0.05, 0.95, 19):
                p = point([s["op"], *s["p"]], t)
                w = fitz.Point(*p) * a.rotation_matrix
                X, Y = int(w.x * z) - pix.x, int(w.y * z) - pix.y
                patch = buf[max(0, Y - 1) : Y + 2, max(0, X - 1) : X + 2].astype(float)
                if np.any(
                    (patch[:, :, 0] - patch[:, :, 2] > 45)
                    & (patch[:, :, 0] > patch[:, :, 1])
                    & (patch[:, :, 1] > patch[:, :, 2])
                ):
                    s["visibility"] = "orange@6x"
                    g["unconfirmed"].remove([x["seq"], s["index"]])
                    break
    for g in data["groups"]:
        if g["unconfirmed"]:
            g["state"] = "review"
    print(i, sum(len(g["unconfirmed"]) for g in data["groups"]), flush=True)
    path.write_text(json.dumps(data, ensure_ascii=False))


if __name__ == "__main__":
    for i in map(int, sys.argv[2:]):
        refine(Path(sys.argv[1]), i)
