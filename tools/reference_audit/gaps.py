from catalog import *


def gaps(root, i, requested):
    f, r, o = config(root, i)
    d = fitz.open(o)
    a = d[0]
    dl = a.get_displaylist()
    t = {x["seqno"]: x for x in a.get_texttrace()}
    data = json.loads(
        next((root / "03-Sollgruppen").glob(f"Soll-{i:02}-*")).read_text()
    )
    result = []
    for item in requested:
        g = next(g for g in data["groups"] if g["axisLabel"] == item["axis"])
        x = next(x for x in g["parts"] if x["seq"] == item["seq"])
        p, q = np.array(x["segments"][0]["p"])
        txt = t[item["text"]]
        x0, y0, x1, y1 = txt["bbox"]
        v = (p + q) / 2
        z = 40
        pix = dl.get_pixmap(
            matrix=fitz.Matrix(z, z), clip=fitz.Rect(txt["bbox"]) + (-3, -3, 3, 3)
        )
        arr = np.frombuffer(pix.samples_mv, np.uint8).reshape(pix.height, pix.width, 3)
        u = np.array([pix.x, pix.y])
        line = []
        for frac in np.linspace(0.02, 0.98, 201):
            w = p * (1 - frac) + q * frac
            if x0 < w[0] < x1 and y0 < w[1] < y1:
                X, Y = (w * z - u).astype(int)
                R, G, B = map(int, arr[Y, X])
                if R - B > 120 and G > B:
                    line.append(w)
        if not line:
            continue
        w = min(line, key=lambda w: math.dist(w, center(txt)))
        neg = []
        for c in txt["chars"]:
            l, b, R, H = c[3]
            L, Bb = (np.array([l, b]) * z - u).astype(int)
            X, Y = (np.array([R, H]) * z - u).astype(int)
            yy, xx = np.where(arr[Bb:Y, L:X].max(axis=2) < 130)
            if not len(xx):
                continue
            j = np.argmin((xx - xx.mean()) ** 2 + (yy - yy.mean()) ** 2)
            neg.append(
                dict(
                    **locatepoint((u + [L + xx[j] + 0.5, Bb + yy[j] + 0.5]) / z, a),
                    digit=chr(c[0]),
                    seq=txt["seqno"],
                    exclude=g["id"],
                )
            )
        if len(neg) != 2:
            continue
        normal = np.array(txt["dir"])
        sides = [np.dot(np.array(c["xy"]) - w, normal) for c in neg]
        if sides[0] * sides[1] >= 0:
            continue
        file = "Luecke-" + str(txt["seqno"]) + ".png"
        pix.save(root / "05-Konfliktfaelle/Details" / file)
        result.append(
            dict(
                group=g["id"],
                label=g["axisLabel"],
                value=label(txt),
                positive=dict(**locatepoint(w, a), seq=x["seq"], segment=0),
                negative=neg,
                detail=file,
            )
        )
    print(len(result), collections.Counter(x["label"] for x in result))
    (root / "04-Klickpunkte/Zusatzpruefungen.json").write_text(
        json.dumps(result, indent=1)
    )


if __name__ == "__main__":
    root = Path(sys.argv[1])
    gaps(
        root,
        int(sys.argv[2]),
        json.loads((root / "04-Klickpunkte/Luecken.recipe").read_text()),
    )
