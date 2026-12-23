"""Private raw JSON lines to measured distributions, preserving run boundaries."""

import csv, json, statistics, math
from pathlib import Path

out = Path("tables")
out.mkdir(exist_ok=True)


def read(p):
    return [json.loads(x) for x in open(p)]


def save(name, rows):
    if rows:
        with (out / (name + ".csv")).open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0], delimiter=";")
            writer.writeheader()
            writer.writerows(rows)


def pct(v, q=0.95):
    return sorted(v)[math.ceil(len(v) * q) - 1] if v else None


def summarize(rows, metrics):
    results = []
    for state in sorted({r["state"] for r in rows}):
        for sheet in [0, *sorted({r["sheet"] for r in rows})]:
            for v in ["v17", "p46", "new"]:
                samples = [
                    r
                    for r in rows
                    if r["state"] == state
                    and (sheet == 0 or r["sheet"] == sheet)
                    and r["variant"] == v
                ]
                for k in metrics:
                    vals = [r[k] for r in samples if r[k] != None]
                    if not vals:
                        continue
                    results.append(
                        dict(
                            state=state,
                            sheet=sheet,
                            variant=v,
                            metric=k,
                            n=len(vals),
                            median=statistics.median(vals),
                            mean=statistics.mean(vals),
                            sd=statistics.pstdev(vals),
                            minimum=min(vals),
                            maximum=max(vals),
                            p95=pct(vals) if len(vals) >= 20 else None,
                        )
                    )
    return results


for folder in ["gui", "crosscheck", "final", "nav", "combined"]:
    rows = []
    memory = []
    paths = sorted(Path(folder).glob("*.mem"))
    if folder == "final":
        paths.extend(
            sorted(
                p for p in Path("gui").glob("*.mem") if not p.name.startswith("new-")
            )
        )
    if folder == "combined":
        paths = sorted(Path("nav").glob("*.mem")) + sorted(Path("final").glob("*.mem"))
        paths.extend(
            sorted(
                p for p in Path("gui").glob("*.mem") if not p.name.startswith("new-")
            )
        )
    for p in paths:
        v, j, i = p.stem.split("-")
        info = dict(variant=v, rep=int(j), sheet=int(i))
        records = read(p)
        if not records:
            continue
        mem = [
            [sum(x[k] for x in entries) / 2**20 for _, entries in records]
            for k in (1, 2, 3)
        ]
        memory.append(
            dict(
                **info, state="peak", rss=max(mem[0]), pss=max(mem[1]), uss=max(mem[2])
            )
        )
        last_hits = 0
        for r in read(p.with_suffix("")):
            start = r["ts"]
            end = start + r["total"]
            ts = [(t, entries) for t, entries in records if start <= t <= end]
            cpus = {}
            for t, entries in ts:
                for row in entries:
                    cpus.setdefault(row[0], []).append(row[-1])
            cpu = sum(max(a) - min(a) for a in cpus.values()) if len(ts) >= 2 else None
            load = 100 * cpu / (ts[-1][0] - ts[0][0]) if cpu is not None else None
            delays = [max(0, tick - 16) for tick in r["ticks"][1:]]
            rows.append(
                dict(
                    **info,
                    state=r["state"],
                    total=r["total"],
                    first=r["first"],
                    updated=r["updated"],
                    eye=r["eye"],
                    returned=r["returned"],
                    gap=r["gap"],
                    worker=sum(a[2] for a in r["calls"]),
                    queue=sum(r["queue"]),
                    cpu=cpu,
                    load=load,
                    hit=r["hits"] - last_hits,
                    entries=r["cache"],
                    fallback=r["fallback"],
                    tickmax=max(delays, default=None),
                    tick95=pct(delays) if len(delays) >= 20 else None,
                )
            )
            last_hits = r["hits"]
    save(folder, rows)
    save(folder + "_memory", memory)
    stats = summarize(rows, list(rows[0])[4:]) if rows else []
    stats += summarize(memory, ["rss", "pss", "uss"])
    save(folder + "_stats", stats)
    for s in stats:
        if s["sheet"] == 0 and (s["metric"] == "total" or s["metric"] == "pss"):
            print(folder, s["state"], s["variant"], s["n"], round(s["median"], 5))

stages = []
for v in ["v17", "p46", "new"]:
    path = Path("stages-" + v)
    if path.exists():
        for r in read(path):
            for name, (n, d) in r["stats"].items():
                stages.append(
                    dict(
                        variant=v,
                        sheet=r["sheet"],
                        state=r["state"],
                        part=name,
                        count=n,
                        seconds=d,
                    )
                )
save("stages", stages)
for file in ("normal", "stress", "memory"):
    if Path(file).exists():
        save(
            file,
            [
                dict(
                    cycle=r[0],
                    action=r[1],
                    t=r[2],
                    returned=r[3],
                    total=r[4],
                    gap=r[5],
                    rss=r[7],
                    hits=r[8],
                    fallback=r[9],
                    entries=r[10],
                )
                for r in read(file)
            ],
        )
    if Path(file + ".memory").exists():
        save(file + "_resources", read(file + ".memory"))
