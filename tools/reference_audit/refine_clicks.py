"""Restrict a candidate to a directly observed pixel on the analytic segment."""

from catalog import *


def refine(root):
    reserve = []
    for path in sorted((root / "03-Sollgruppen").glob("Soll-*.json")):
        data = json.loads(path.read_text())
        i = data["index"]
        f, r, o = config(root, i)
        doc = fitz.open(f)
        a = doc[0]
        z = data["renderScale"]
        mask = np.load(f"{i}.mask.npy", "r")
        for g in data["groups"]:
            parts = {x["seq"]: x for x in g["parts"]}
            positive = []
            for c in g["positive"]:
                if not has(mask, c["view"], z, 0):
                    if c["segment"] is None:
                        raise ValueError(c)
                    s = parts[c["seq"]]["segments"][c["segment"]]
                    for t in [0.5, 0.25, 0.75, 0.1, 0.9]:
                        new = locatepoint(point([s["op"], *s["p"]], t), a)
                        if has(mask, new["view"], z, 0):
                            c.update(new)
                            break
                    else:
                        reserve.append(c)
                        continue
                positive.append(c)
            g["positive"] = positive
            g["detail"] = "07-Berichte/Orange%02d.png" % i
            detail = "05-Konfliktfaelle/Details/" + g["id"] + ".png"
            if (root / detail).exists():
                g["detail"] = detail
            if g["unconfirmed"] or g["ambiguity"] or g["unresolvedObjects"]:
                g["state"] = "review"
            for x in g["parts"]:
                for s in x.get("segments", []):
                    if s.get("visibility") == "unconfirmed":
                        s["status"] = "ambiguous"
            for c in g["negative"]:
                if not c.get("group") or has(mask, c["view"], z, 0):
                    continue
                other = next(h for h in data["groups"] if h["id"] == c["group"])
                c.update(
                    next(
                        v
                        for v in other["positive"]
                        if v["kind"] == "Strich"
                        and has(mask, v["view"], z, 0)
                        and v["seq"] not in parts
                    )
                )
        path.write_text(json.dumps(data, ensure_ascii=False))
    print("Reserve", len(reserve))
    if reserve:
        (root / "04-Klickpunkte/Reserve.json").write_text(json.dumps(reserve))


if __name__ == "__main__":
    refine(Path(sys.argv[1]))
