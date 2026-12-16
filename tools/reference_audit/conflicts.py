from catalog import *


def distance(v, p, q):
    w = q - p
    l = np.sum(w * w, axis=1)
    u = np.clip(((v - p) * w).sum(axis=1) / np.maximum(l, 1e-14), 0, 1)
    return np.linalg.norm(v - p - w * u[:, None], axis=1)


def check(root, i, requests):
    f, r, o = config(root, i)
    doc = fitz.open(f)
    a = doc[0]
    dl = a.get_displaylist()
    catalog = json.loads(
        next((root / "03-Sollgruppen").glob(f"Soll-{i:02}-*")).read_text()
    )
    owners = {x["seq"]: g for g in catalog["groups"] for x in g["parts"]}
    text = a.get_texttrace()
    L = np.array(
        [
            [x["seqno"], j, *s[1], *s[2], x["width"]]
            for x in a.get_drawings()
            if x["color"] and min(x["color"]) < 0.92
            for j, s in enumerate(x["items"])
            if s[0] == "l" and math.dist(s[1], s[2]) > 0.01
        ]
    )
    for c in requests:
        if c["plan"] != i:
            continue
        p = np.array(c["xy"])
        ds = distance(p, L[:, 2:4], L[:, 4:6])
        near = ds.argsort()[:100]
        k = next(k for k in near if L[k, 0] in owners)
        g = owners[L[k, 0]]
        v = L[k, 2:4]
        w = L[k, 4:6] - v
        length = np.linalg.norm(w)
        w /= length
        c.update(
            identified=g["id"],
            label=g["axisLabel"],
            distance=float(ds[k]),
            axis=L[k].tolist(),
            competitors=[],
            detail=c["id"] + ".png",
        )
        for j in near:
            if L[j, 0] in owners or ds[j] > 1:
                continue
            u = L[j, 2:6].reshape(2, 2) - v
            t = u @ w
            off = u @ np.array([-w[1], w[0]])
            par = abs(off[1] - off[0]) < 0.1
            c["competitors"].append(
                dict(
                    type="line",
                    source=L[j].tolist(),
                    distance=ds[j],
                    offset=off.tolist(),
                    projectedOverlap=(
                        max(0.0, min(length, max(t)) - max(0.0, min(t))) if par else 0.0
                    ),
                    parallel=bool(par),
                    after=bool(L[j, 0] > L[k, 0]),
                )
            )
        for t in text:
            if t["seqno"] in owners or not fitz.Point(*p) in fitz.Rect(t["bbox"]):
                continue
            if not any(
                fitz.Point(*p) in fitz.Rect(ch[3]) + (-1, -1, 1, 1) for ch in t["chars"]
            ):
                continue
            c["competitors"].append(
                dict(
                    type="text",
                    seq=t["seqno"],
                    text=label(t),
                    box=t["bbox"],
                    chars=[ch[3] for ch in t["chars"]],
                    after=bool(t["seqno"] > L[k, 0]),
                )
            )
        alt = min(
            [
                t
                for t in g["positive"]
                if t["kind"] == "Strich" and math.dist(t["xy"], p) > 12
            ],
            key=lambda t: math.dist(t["xy"], p),
            default=None,
        )
        scale = 18
        box = fitz.Rect(p[0] - 24, p[1] - 16, p[0] + 24, p[1] + 16) * a.rotation_matrix
        pix = dl.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=box)
        arr = np.frombuffer(pix.samples_mv, np.uint8).reshape(pix.height, pix.width, 3)

        def sample(v):
            u = fitz.Point(*v) * a.rotation_matrix
            return arr[int(u.y * scale) - pix.y, int(u.x * scale) - pix.x].tolist()

        c["originalRGB"] = sample(p)
        other = None
        for x in c["competitors"]:
            if x["type"] == "text":
                for rect in sorted(
                    x["chars"], key=lambda t: math.dist(p, center({"bbox": t}))
                ):
                    b = fitz.Rect(rect) * a.rotation_matrix
                    b = b & box
                    if b.is_empty:
                        continue
                    l, t, R, B = [int(v * scale) for v in b]
                    yy, xx = np.where(
                        arr[t - pix.y : B - pix.y, l - pix.x : R - pix.x].max(axis=2)
                        < 145
                    )
                    if len(xx):
                        vv = [
                            fitz.Point(
                                (l + xx[j] + 0.5) / scale, (t + yy[j] + 0.5) / scale
                            )
                            * a.derotation_matrix
                            for j in range(0, len(xx), max(1, len(xx) // 50))
                        ]
                        other = max(
                            vv,
                            key=lambda z: abs(np.dot(np.subtract(z, p), [-w[1], w[0]])),
                        )
                        break
            elif other is None:
                m = np.array(x["source"][2:6]).reshape(2, 2)
                other = m.mean(axis=0)
            if other is not None:
                break
        c["probes"] = dict(
            A=alt,
            B=locatepoint(p, a),
            C=locatepoint(other, a) if other is not None else None,
            D=locatepoint(p + 0.6 * w, a),
            E=locatepoint(p - 0.6 * w, a),
        )
        c["assessment"] = "offen – kein automatischer Vorrang"
        print(
            c["id"],
            c["label"],
            round(ds[k], 3),
            c["originalRGB"],
            [
                (x.get("text", "L")[:12], round(x.get("projectedOverlap", 0), 2))
                for x in c["competitors"][:4]
            ],
            flush=True,
        )


if __name__ == "__main__":
    root = Path(sys.argv[1])
    path = root / "05-Konfliktfaelle"
    requests = json.loads((path / "Quellpunkte.json").read_text())
    for i in sorted(set(x["plan"] for x in requests)):
        check(root, i, requests)
    (path / "Achsen-Konfliktkatalog.json").write_text(
        json.dumps(requests, ensure_ascii=False, indent=1)
    )
