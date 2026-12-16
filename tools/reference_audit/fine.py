from catalog import *


def fine(root, i):
    f, r, o = config(root, i)
    doc = fitz.open(o)
    a = doc[0]
    dl = a.get_displaylist()
    path = next((root / "03-Sollgruppen").glob(f"Soll-{i:02}-*"))
    data = json.loads(path.read_text())
    n = 0
    for g in data["groups"]:
        for x in g["parts"]:
            for s in x.get("segments", []):
                if s.get("visibility") != "unconfirmed":
                    continue
                for t in ([0.5] if s["p"][0] == s["p"][1] else [0.5, 0.15, 0.85]):
                    v = fitz.Point(*point([s["op"], *s["p"]], t)) * a.rotation_matrix
                    pix = dl.get_pixmap(
                        matrix=fitz.Matrix(22, 22),
                        clip=fitz.Rect(v.x - 0.12, v.y - 0.12, v.x + 0.12, v.y + 0.12),
                    )
                    if not pix.width or not pix.height:
                        continue
                    colors = (
                        np.frombuffer(pix.samples_mv, np.uint8)
                        .reshape(-1, 3)
                        .astype(float)
                    )
                    if np.any(
                        (colors[:, 0] - colors[:, 2] > 45)
                        & (colors[:, 0] > colors[:, 1])
                        & (colors[:, 1] > colors[:, 2])
                    ):
                        s["visibility"] = "orange@22x"
                        g["unconfirmed"].remove([x["seq"], s["index"]])
                        n += 1
                        break
    print(i, n, sum(len(g["unconfirmed"]) for g in data["groups"]), flush=True)
    path.write_text(json.dumps(data, ensure_ascii=False))


if __name__ == "__main__":
    for i in map(int, sys.argv[2:]):
        fine(Path(sys.argv[1]), i)
