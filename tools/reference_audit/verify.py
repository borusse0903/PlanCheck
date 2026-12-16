from replay import *
import numpy as np


def orange(c):
    return (
        c is not None
        and len(c) == 3
        and max(abs(x - y) for x, y in zip(c, [1, 110 / 255, 0])) < 0.001
    )


def verify(root, i):
    f, r, o = config(root, i)
    assert sha(f) == r["sha256"]
    a, b = fitz.open(f), fitz.open(o)
    p, q = a[0], b[0]
    assert (
        p.rotation == q.rotation
        and p.rect == q.rect
        and p.cropbox == q.cropbox
        and p.mediabox == q.mediabox
    )
    ids = {
        j for g in r["groups"] for k in ("rims", "body", "labels", "ends") for j in g[k]
    }

    def data(page):
        items = {}
        for x in page.get_drawings():
            items[x["seqno"]] = (
                hash((str(x["items"]), x["width"], x["dashes"], x["type"])),
                x["color"] or x["fill"],
            )
        for x in page.get_texttrace():
            items[x["seqno"]] = (
                hash((str(x["chars"]), x["font"], x["size"])),
                x["color"],
            )
        return items

    A = data(p)
    B = data(q)
    changed = {j for j in A if A[j] != B.get(j)}
    report = dict(
        plan=i,
        expected=len(ids),
        originalOrange=sum(orange(c) for _, c in A.values()),
        geometricDifferences=sum(
            A.get(j, (None,))[0] != B.get(j, (None,))[0] for j in A.keys() | B.keys()
        ),
        outside=sorted(changed - ids),
        missing=sorted(j for j in ids if j not in B or not orange(B[j][1])),
    )
    print(
        i,
        [(k, len(v) if type(v) == list else v) for k, v in report.items()],
        report["missing"][:4],
        report["outside"][:4],
        flush=True,
    )
    (root / f"07-Berichte/check{i:02}.json").write_text(json.dumps(report))


if __name__ == "__main__":
    for i in map(int, sys.argv[2:]):
        verify(Path(sys.argv[1]), i)
