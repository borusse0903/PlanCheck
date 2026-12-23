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
            for v in ["v17", "p46", "base", "new"]:
                samples = [
                    r
                    for r in rows
                    if r["state"] == state
                    and (sheet == 0 or r["sheet"] == sheet)
                    and r["variant"] == v
                ]
                for k in metrics:
                    vals = [r[k] for r in samples if r[k] is not None]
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


for folder in ["runs", "serial"]:
    rows = []
    memory = []
    paths = sorted(Path(folder).glob("*.mem"))
    for p in paths:
        if not p.with_suffix(".ok").exists():
            continue
        v, j, i, mode = p.stem.split("-")
        info = dict(variant=v, rep=int(j), sheet=int(i), mode=mode)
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
                    state="open_all" if mode == "all" and r["state"] == "open" else r["state"],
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
    stats = summarize(rows, list(rows[0])[5:]) if rows else []
    stats += summarize(memory, ["rss", "pss", "uss"])
    save(folder + "_stats", stats)
    for s in stats:
        if s["sheet"] == 0 and (s["metric"] == "total" or s["metric"] == "pss"):
            print(folder, s["state"], s["variant"], s["n"], round(s["median"], 5))
