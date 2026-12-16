from catalog import *
import jsonschema


def validate(root):
    schema = json.loads(Path(__file__).with_name("schema.json").read_text())
    result = []
    pos = []
    neg = []
    ids = set()
    for path in sorted((root / "03-Sollgruppen").glob("Soll-*.json")):
        data = json.loads(path.read_text())
        jsonschema.validate(data, schema)
        i = data["index"]
        f, r, o = config(root, i)
        doc = fitz.open(f)
        a = doc[0]
        assert sha(f) == data["sha256"] == r["sha256"] and len(doc) == 1
        assert [g["id"] for g in r["groups"]] == [g["id"] for g in data["groups"]]
        M = np.load(f"{i}.mask.npy", "r")
        B = np.load(f"{i}.dark.npy", "r")
        z = data["renderScale"]

        def check(c, mask):
            x = locatepoint(c["xy"], a)
            for field in ("pdf", "view", "normal", "mm"):
                assert math.dist(x[field], c[field]) < 0.002
            assert has(mask, x["view"], z, 0), (i, c)

        for g, recipe in zip(data["groups"], r["groups"]):
            assert g["id"] not in ids and g["headCount"] == len(g["heads"])
            ids.add(g["id"])
            parts = {x["seq"]: x for x in g["parts"]}
            for k in ("rims", "labels", "body", "ends"):
                assert set(recipe[k]) == {j for j, x in parts.items() if x["role"] == k}
            for c in g["positive"]:
                check(c, M)
                x = parts[c["seq"]]
                if c["segment"] is not None:
                    s = x["segments"][c["segment"]]
                    assert (
                        min(
                            math.dist(c["xy"], point([s["op"], *s["p"]], t))
                            for t in [0.1, 0.25, 0.5, 0.75, 0.9]
                        )
                        < 0.002
                    )
                pos.append(c)
            for c in g["negative"]:
                assert c["seq"] not in parts
                check(c, M if c.get("group") else B)
                neg.append(c)
        for c in data["negative"]:
            check(c, B)
            neg.append(dict(c, plan=i))
        result.append(data)
    for n, v in [
        ("03-Sollgruppen/Achsen-Sollgruppen-Gesamt", result),
        ("04-Klickpunkte/Positive-Klickpunkte", pos),
        ("04-Klickpunkte/Gegenklicks", neg),
    ]:
        (root / (n + ".json")).write_text(json.dumps(v, ensure_ascii=False))
    print(len(result), len(ids), len(pos), len(neg))


if __name__ == "__main__":
    validate(Path(sys.argv[1]))
