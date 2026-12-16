"""Cross-check private review tables. Run with the directory containing the tables."""
import json
import sys
from pathlib import Path


def validate(folder):
    def read(name):
        return json.loads((folder / (name + ".json")).read_text(encoding="utf-8"))

    def require(condition, message):
        if not condition:
            raise ValueError(message)

    groups = read("Gruppen")
    status = {g["id"]: g["class"] for g in groups}
    require(len(groups) == len(status), "duplicate group")
    for g in groups:
        require(g["class"] in list("ABCDEF") and g["reason"], g["id"])
    clicks = read("Klicks")
    ids = {c["id"]: c for c in clicks}
    require(len(ids) == len(clicks), "duplicate click")
    for c in clicks:
        for key in ("owner", "group"):
            if c.get(key):
                require(c[key] in status, c["id"])
    sets = read("Kataloge")
    for key in ("B", "C", "D", "E"):
        require(set(sets[key]) <= ids.keys(), key)
    require(set(sets["B"]) <= set(sets["C"]), "core outside extended set")
    require(set(sets["C"]).isdisjoint(sets["D"]), "unresolved scored case")
    require(set(sets["C"]) | set(sets["D"]) == ids.keys(), "missing case")
    for key in sets["C"]:
        c = ids[key]
        for field in ("owner", "group"):
            if c.get(field):
                require(status[c[field]] in ("A", "B"), key)
    for s in read("Segmente"):
        require(set(s["groups"]) <= status.keys() and s["groups"], s["seq"])
        require(s["mask"].count("1") == s["orange"], s["seq"])
        require(len(s["mask"]) == s["samples"], s["seq"])
    return len(groups), len(clicks)


if __name__ == "__main__":
    print(validate(Path(sys.argv[1])))
