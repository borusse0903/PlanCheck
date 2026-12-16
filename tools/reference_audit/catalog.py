"""Build per-page catalogs from private reviewed selection manifests."""

from replay import *
import numpy as np, math, collections


def xy(v):
    return [round(float(z), 6) for z in v]


def center(x):
    r = x.get("bbox", x.get("rect"))
    return (np.array(r[:2]) + r[2:]) / 2


def label(x):
    return "".join(chr(c[0]) for c in x["chars"])


def point(s, t=0.5):
    p = np.array(s[1:], float)
    while len(p) > 1:
        p = (1 - t) * p[:-1] + t * p[1:]
    return p[0]


def locatepoint(p, a):
    v = fitz.Point(*p)
    w = v * a.rotation_matrix
    u = v * ~a.transformation_matrix
    n = [w.x / a.rect.width, w.y / a.rect.height]
    assert (
        abs(w * a.derotation_matrix - v) < 0.01
        and abs(u * a.transformation_matrix - v) < 0.01
    )
    return dict(
        xy=xy(v),
        pdf=xy(u),
        view=xy(w),
        normal=[round(z, 10) for z in n],
        mm=xy([w.x * 25.4 / 72, (a.rect.height - w.y) * 25.4 / 72]),
    )


def has(mask, v, z, r=1):
    x, y = [int(k * z) for k in v]
    return bool(mask[max(0, y - r) : y + r + 1, max(0, x - r) : x + r + 1].any())


def ink(mask, rect, z, a):
    box = fitz.Rect(rect) * a.rotation_matrix
    x, y, X, Y = [max(0, int(v * z)) for v in box]
    u, v = np.where(mask[y:Y, x:X])
    if not u.size:
        return None
    j = np.argmin((u - u.mean()) ** 2 + (v - v.mean()) ** 2)
    return fitz.Point((x + v[j] + 0.5) / z, (y + u[j] + 0.5) / z) * a.derotation_matrix


def catalog(root, i):
    f, r, o = config(root, i)
    doc = fitz.open(f)
    a = doc[0]
    z = 2 if a.rect.width >= 5500 else 3
    mask = np.load(f"{i}.mask.npy", "r")
    dark = np.load(f"{i}.dark.npy", "r")
    ds = a.get_drawings()
    ts = a.get_texttrace()
    D = {x["seqno"]: x for x in ds}
    T = {x["seqno"]: x for x in ts}
    info = dict(
        plan=r["plan"],
        index=i,
        page=1,
        file=f.name,
        sha256=sha(f),
        version="2.0-rc1",
        frame="unrotated top-left pt",
        pdfToXY=list(a.transformation_matrix),
        xyToView=list(a.rotation_matrix),
        viewSize=list(a.rect)[2:],
        renderScale=z,
    )
    groups = []
    owners = collections.Counter(j for g in r["groups"] for j in g["body"])
    ids = set(
        j for g in r["groups"] for k in ("rims", "body", "labels", "ends") for j in g[k]
    )
    for g in r["groups"]:
        heads = []
        positive = []
        parts = []
        lines = []
        bounds = fitz.Rect()
        missing = []
        uncertain = []
        for j in g["labels"]:
            t = T[j]
            p = center(t)
            if not heads or math.dist(p, heads[-1]["center"]) > 18:
                heads.append(dict(center=xy(p), text="", seq=[]))
            heads[-1]["text"] += label(t)
            heads[-1]["seq"].append(j)
        for role in ["labels", "rims", "body", "ends"]:
            for j in g[role]:
                x = (T if role == "labels" else D)[j]
                rect = fitz.Rect(x["bbox"] if role == "labels" else x["rect"])
                bounds |= rect + (-0.001, -0.001, 0.001, 0.001)
                status = (
                    "shared"
                    if owners[j] > 1
                    else (
                        "ambiguous"
                        if role == "ends"
                        and g["note"]
                        and any(
                            math.dist(center(x), center(D[k])) < 0.8
                            for h in r["groups"]
                            if h != g
                            for k in h["ends"]
                        )
                        else "required"
                    )
                )
                entry = dict(
                    seq=j,
                    stream=(
                        a.get_contents()[0]
                        if len(a.get_contents()) == 1
                        else a.get_contents()
                    ),
                    paintIndex=index(j, r),
                    role=role,
                    status=status,
                    box=xy(rect),
                    layer=x["layer"],
                    width=x.get("width"),
                    cap=x.get("lineCap"),
                )

                def candidate(v, sub, kind):
                    c = locatepoint(v, a)
                    c.update(group=g["id"], seq=j, segment=sub, kind=kind)
                    if not has(mask, c["view"], z):
                        return None
                    return c

                if role == "labels":
                    entry.update(
                        text=label(x),
                        characters=[
                            dict(code=c[0], glyph=c[1], origin=c[2], box=c[3])
                            for c in x["chars"]
                        ],
                    )
                    v = ink(mask, rect, z, a)
                    if v is not None:
                        positive.append(
                            candidate(v, None, "Schriftfarbe im Textbereich")
                        )
                    else:
                        missing.append(j)
                else:
                    segs = []
                    sub = -1
                    last = None
                    for u, s in enumerate(x["items"]):
                        assert s[0] in ("l", "c")
                        if last != s[1]:
                            sub += 1
                        last = s[-1]
                        dist = math.dist(s[1], s[-1])
                        segs.append(
                            dict(
                                index=u, subpath=sub, op=s[0], p=[xy(v) for v in s[1:]]
                            )
                        )
                        if role == "body":
                            c = next(
                                (
                                    v
                                    for t in [0.5, 0.25, 0.75, 0.1, 0.9]
                                    if (
                                        v := candidate(
                                            point(s, t),
                                            u,
                                            "Punkt" if dist == 0 else "Strich",
                                        )
                                    )
                                ),
                                None,
                            )
                            if c:
                                lines.append((dist, c, s, status))
                            else:
                                segs[-1]["visibility"] = "unconfirmed"
                                uncertain.append([j, u])
                        elif role == "rims" and (s[0] == "c" or u % 4 == 0):
                            c = candidate(
                                point(s), u, "Bézier t=0.5" if s[0] == "c" else "Kontur"
                            )
                            if c:
                                positive.append(c)
                    entry["segments"] = segs
                    if role == "ends":
                        c = candidate(center(x), None, "Endmarke")
                        if c and status != "ambiguous":
                            positive.append(c)
                        else:
                            missing.append(j)
                entry["signature"] = hashlib.sha256(
                    json.dumps(
                        entry.get("segments", entry.get("characters")), sort_keys=True
                    ).encode()
                ).hexdigest()
                parts.append(entry)
        valid = [l for l in lines if l[0] > 0.001 and l[-1] != "shared"]
        if not valid:
            valid = [l for l in lines if l[0] > 0.001]
        if valid:
            v = max(valid, key=lambda l: l[0])[2]
            u = np.subtract(v[-1], v[1])
            u = u / np.linalg.norm(u)
            angle = math.degrees(math.atan2(u[1], u[0])) % 180
            valid.sort(key=lambda l: np.dot(l[1]["xy"], u))
            chosen = [
                valid[j]
                for j in np.linspace(
                    0,
                    len(valid) - 1,
                    min(len(valid), 11 if len(valid) > 90 else 7),
                    dtype=int,
                )
            ] + [min(valid, key=lambda l: l[0]), max(valid, key=lambda l: l[0])]
            dots = [l for l in lines if l[0] == 0 and l[-1] != "shared"]
            if dots:
                chosen.extend([dots[0], dots[len(dots) // 2], dots[-1]])
            positive.extend(
                {(c["seq"], c["segment"]): c for _, c, _, _ in chosen}.values()
            )
        else:
            angle = None
        groups.append(
            dict(
                **info,
                id=g["id"],
                heads=heads,
                headCount=len(heads),
                axisLabel=heads[0]["text"],
                angleXY=angle,
                bbox=xy(bounds),
                parts=parts,
                positive=positive,
                negative=[],
                unconfirmed=uncertain,
                unresolvedObjects=missing,
                ambiguity=g["note"] or None,
                detail=None,
                excluded="Fremde Konturen, Maße, weiße Hintergründe und nicht zugeordnete Objekte",
                evidence="Vektorfolge mit beschrifteter Umrandung, Farbprobe im Rendering",
                state="review" if g["note"] or missing or not valid else "candidate",
            )
        )
    # Neighbour probes use actual other reference strokes, plus non-axis vector evidence.
    allclicks = [c for g in groups for c in g["positive"] if c["kind"] == "Strich"]
    pool = []
    for x in ds:
        if x["seqno"] in ids or not x["color"] or min(x["color"]) > 0.75:
            continue
        for u, s in enumerate(x["items"]):
            if s[0] != "l" or math.dist(*s[1:]) < 12:
                continue
            p = point(s)
            w = fitz.Point(*p) * a.rotation_matrix
            if w in a.rect and has(dark, w, z, 0) and not has(mask, w, z, 4):
                pool.append((p, x["seqno"], u))
            break
    centers = np.array([p for p, _, _ in pool])
    extra = []
    for g in groups:
        v = g["heads"][0]["center"]
        others = [
            c for c in allclicks if c["group"] != g["id"] and owners[c["seq"]] == 1
        ]
        if others:
            c = min(others, key=lambda x: math.dist(v, x["xy"]))
            g["negative"].append(
                dict(c, exclude=g["id"], reason="separate Nachbarachse")
            )
        if pool:
            p, j, u = pool[np.argmin(np.sum((centers - v) ** 2, axis=1))]
            g["negative"].append(
                dict(
                    **locatepoint(p, a),
                    exclude=g["id"],
                    kind="Fremdstrich",
                    seq=j,
                    segment=u,
                    reason="sichtbare Linie außerhalb der Achsenfarbe",
                )
            )
    if not groups and pool:
        for x in [0.12, 0.38, 0.62, 0.88]:
            for y in [0.2, 0.5, 0.8]:
                p, j, u = pool[
                    np.argmin(
                        np.sum(
                            (centers - [x * a.cropbox.width, y * a.cropbox.height])
                            ** 2,
                            axis=1,
                        )
                    )
                ]
                extra.append(
                    dict(
                        **locatepoint(p, a),
                        exclude="axis",
                        kind="Fremdstrich",
                        seq=j,
                        segment=u,
                        reason="Linie ohne belegten Rasterkopf",
                    )
                )
    path = root / (
        "03-Sollgruppen/Soll-%02d-%s.json" % (i, r["plan"].replace(" ", "-"))
    )
    path.write_text(
        json.dumps(dict(**info, groups=groups, negative=extra), ensure_ascii=False)
    )
    print(
        i,
        len(groups),
        sum(len(g["positive"]) for g in groups),
        sum(len(g["unconfirmed"]) for g in groups),
        [
            (g["id"], len(g["positive"]))
            for g in groups
            if not g["angleXY"] and g["angleXY"] is None or g["unresolvedObjects"]
        ][:15],
        flush=True,
    )


if __name__ == "__main__":
    for i in map(int, sys.argv[2:]):
        catalog(Path(sys.argv[1]), i)
