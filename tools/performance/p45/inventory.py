from pathlib import Path
from collections import Counter
import pikepdf, sys, json

for i, f in enumerate(sorted(Path(sys.argv[1]).glob("*.pdf")), 1):
    with pikepdf.open(f) as pdf:
        page = pdf.pages[0]
        counts = Counter()
        refs = set()

        def visit(owner, resources, stack):
            counts["depth"] = max(counts["depth"], len(stack))
            for operands, operator in pikepdf.parse_content_stream(owner):
                op = str(operator)
                counts[op] += 1
                if op == "Do":
                    item = resources.get("/XObject", {}).get(str(operands[0]))
                    if item is None:
                        continue
                    refs.add(item.objgen)
                    if item.get("/Subtype") == "/Form" and item.objgen not in stack:
                        counts["forms"] += 1
                        visit(
                            item,
                            item.get("/Resources", resources),
                            stack + [item.objgen],
                        )
                    if item.get("/Subtype") == "/Image":
                        counts["images"] += 1
                        counts["pixels"] += int(item.Width) * int(item.Height)
                if op in ["Tj", "TJ", "'", '"']:
                    counts["text bytes"] += sum(
                        len(bytes(x))
                        for x in (operands[0] if op == "TJ" else operands)
                        if isinstance(x, pikepdf.String)
                    )

        visit(page, page.Resources, [])
        print(
            json.dumps(
                [
                    i,
                    f.stat().st_size,
                    list(map(float, page.MediaBox)),
                    len(pdf.objects),
                    len(pdf.Root.get("/OCProperties", {}).get("/OCGs", [])),
                    len(refs),
                    counts,
                ]
            ),
            flush=True,
        )
