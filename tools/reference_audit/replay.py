"""Replay a reviewed private paint-operation manifest, never infer groups."""

from inventory import *
import shutil

ops = re.compile(rb"(?<!\S)(BT|ET|S|s|f\*?|B\*?|b\*?|F)(?=\s|$)")
move = re.compile(rb"(?<!\S)[-+.\d]+\s+[-+.\d]+\s+m(?=\s)")


def index(j, recipe):
    start, target = max(p for p in recipe["offsets"] if p[0] <= j)
    return j - start + target


def locate(b, recipe):
    ids = {
        index(j, recipe): (j, k)
        for g in recipe["groups"]
        for k in ("rims", "body", "ends", "labels")
        for j in g[k]
    }
    edits = {}
    n = -1
    prev = 0
    text = False
    extra = 0
    for m in ops.finditer(b):
        if m[0] == b"ET":
            if text:
                edits[m.end()] = b" 0 g\n" if recipe.get("restoreBlack") else b" Q\n"
                text = False
            prev = m.end()
            continue
        n += 1
        if n in ids:
            j, k = ids[n]
            assert (
                m[0]
                in {
                    "labels": [b"BT"],
                    "ends": [b"f", b"f*"],
                    "body": [b"S"],
                    "rims": [b"S", b"s"],
                }[k]
            ), (j, n, k, m[0], b[m.start() - 40 : m.end() + 30])
            if k == "labels":
                pos = m.start()
                inner = re.match(rb"BT\s+[-.0-9 ]+ rg", b[pos : pos + 50])
                if inner:
                    assert not recipe.get("restoreBlack")
                    edits[pos] = b"q "
                    edits[pos + inner.end()] = b" 1 .43137255 0 rg "
                    extra += 1
                else:
                    edits[pos] = (
                        b" " if recipe.get("restoreBlack") else b" q "
                    ) + b"1 .43137255 0 rg "
                text = True
            else:
                # Begin graphics save before first move after final clip, state or matrix.
                part = b[prev : m.start()]
                starts = list(move.finditer(part))
                assert starts, (j, part[-140:])
                boundary = max(
                    (
                        z.end()
                        for z in re.finditer(
                            rb"(?<!\S)(?:n|cm|q|Q|w|RG|rg|G|g|BDC|EMC)(?=\s)", part
                        )
                    ),
                    default=0,
                )
                pos = next(z.start() for z in starts if z.start() >= boundary)
                edits[prev + pos] = b"q 1 .43137255 0 " + (
                    b"rg " if k == "ends" else b"RG "
                )
                edits[m.end()] = b" Q\n"
        prev = m.end()
    assert len(edits) == 2 * len(ids) + extra, (len(edits), len(ids))
    return edits


def apply(f, recipe, out):
    assert sha(f) == recipe["sha256"]
    if not recipe["groups"]:
        shutil.copyfile(f, out)
        return
    doc = fitz.open(f)
    p = doc[0]
    b = p.read_contents()
    edits = locate(b, recipe)
    parts = []
    prev = 0
    for pos, v in sorted(edits.items()):
        parts.extend([b[prev:pos], v])
        prev = pos
    parts.append(b[prev:])
    refs = p.get_contents()
    doc.update_stream(refs[0], b"".join(parts))
    for x in refs[1:]:
        doc.update_stream(x, b" ")
    doc.save(out, deflate=True, no_new_id=True)


def config(root, i):
    r = json.loads((root / f"03-Sollgruppen/P{i:02}.recipe").read_text())
    return (
        sources(root)[i - 1],
        r,
        root / ("02-Referenz-PDFs/%02d – %s – Achsen orange.pdf" % (i, r["plan"])),
    )


if __name__ == "__main__":
    for i in map(int, sys.argv[2:]):
        apply(*config(Path(sys.argv[1]), i))
        print(i, flush=True)
