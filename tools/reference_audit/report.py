"""Aggregate by unique paint operation so shared members count once."""

from pathlib import Path
import csv, json, sys, hashlib


def rows(data):
    for d in data:
        gs = d["groups"]
        part = {x["seq"]: x for g in gs for x in g["parts"]}
        seg = [s for x in part.values() if x["role"] == "body" for s in x["segments"]]
        yield [
            d["plan"],
            len(gs),
            sum(g["headCount"] == 1 for g in gs),
            sum(g["headCount"] == 2 for g in gs),
            sum(g["headCount"] for g in gs),
            *[sum(x["role"] == k for x in part.values()) for k in ("rims", "labels")],
            len(seg),
            sum(s["p"][0] == s["p"][-1] for s in seg),
            sum(x["role"] == "ends" for x in part.values()),
            sum(len(g["positive"]) for g in gs),
            sum(len(g["negative"]) for g in gs) + len(d["negative"]),
            sum(g["state"] == "review" for g in gs),
            sum(s.get("visibility") == "unconfirmed" for s in seg),
        ]


def report(root):
    data = json.loads(
        (root / "03-Sollgruppen/Achsen-Sollgruppen-Gesamt.json").read_text()
    )
    with (root / "07-Berichte/Ergebnistabelle.csv").open(
        "w", newline="", encoding="utf-8-sig"
    ) as file:
        w = csv.writer(file, delimiter=";")
        w.writerow(
            "Plan Gruppen Einseitig Beidseitig Köpfe Randpfade Textspannen Muster_mit_Punkten Nullstrecken Marken Positiv Gegen Review Sichtbarkeit_offen".split()
        )
        for row in rows(data):
            w.writerow(row)


def manifest(root):
    files = [
        f
        for f in sorted(root.rglob("*"))
        if f.is_file() and f.name not in ("Manifest.json", "SHA256SUMS.txt")
    ]

    def record(f):
        return dict(
            path=f.relative_to(root).as_posix(),
            size=f.stat().st_size,
            sha256=hashlib.sha256(f.read_bytes()).hexdigest(),
        )

    items = list(map(record, files))
    path = root / "Manifest.json"
    path.write_text(json.dumps(items, ensure_ascii=False, indent=2))
    (root / "SHA256SUMS.txt").write_text(
        "".join(i["sha256"] + "  " + i["path"] + "\n" for i in items + [record(path)])
    )


if __name__ == "__main__":
    root = Path(sys.argv[1])
    report(root)
    if "--manifest" in sys.argv:
        manifest(root)
