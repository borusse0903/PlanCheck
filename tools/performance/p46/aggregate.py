import csv, json, math, statistics as st
from pathlib import Path

out = Path("tables")
out.mkdir(exist_ok=True)


def save(name, rows):
    if rows:
        with open(out / (name + ".csv"), "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=rows[0], delimiter=";")
            w.writeheader()
            w.writerows(rows)


def read(p):
    return list(map(json.loads, open(p)))


def pct(values, q=0.95):
    return sorted(values)[math.ceil(len(values) * q) - 1]


data = read("runs") + read("paired")
save("backend", data)
diff = {}
for r in data:
    diff.setdefault((r["sheet"], r["state"]), set()).add(r["digest"])
print(
    "raster",
    len(data),
    [k for k, v in diff.items() if len(v) > 1],
    sum(x["fallback"] for x in data),
)
gui = []
peaks = []
for p in sorted(Path("gui").glob("*.mem")):
    v, j, i = p.stem.split("-")
    info = dict(variant=v, rep=int(j), sheet=int(i))
    records = read(p)
    if not records:
        continue
    mem = [
        [sum(x[k] for x in entries) / 2**20 for _, entries in records]
        for k in (1, 2, 3)
    ]
    peaks.append(dict(**info, rss=max(mem[0]), pss=max(mem[1]), uss=max(mem[2])))
    for r in read(p.with_suffix("")):
        first = r["ts"]
        end = first + r["total"]
        ts = [(t, entries) for t, entries in records if first <= t <= end]
        cpus = {}
        for t, entries in ts:
            for row in entries:
                cpus.setdefault(row[0], []).append(row[-1])
        cpu = sum(max(a) - min(a) for a in cpus.values()) if len(ts) >= 2 else None
        gui.append(dict(**r, variant=v, rep=int(j), cpu=cpu))
save("gui", gui)
save("memory", peaks)


def summary(rows, metrics, name):
    results = []
    for state in sorted(set(r.get("state", "peak") for r in rows)):
        for i in [*range(1, 11), 0]:
            for k in metrics:
                a = dict(state=state, sheet=i, metric=k)
                for v in ["base", "new"]:
                    vals = [
                        r[k]
                        for r in rows
                        if r.get("state", "peak") == state
                        and (i == 0 or r["sheet"] == i)
                        and r["variant"] == v
                        and r[k] != None
                    ]
                    for f, fn in [
                        ("n", len),
                        ("min", min),
                        ("median", st.median),
                        ("max", max),
                        ("std", st.pstdev),
                        ("p95", pct),
                    ]:
                        a[v + "_" + f] = (
                            fn(vals)
                            if vals and (f != "p95" or len(vals) >= 20)
                            else None
                        )
                a["gain"] = (
                    100 * (1 - a["new_median"] / a["base_median"])
                    if a["base_median"] and a["new_median"] != None
                    else None
                )
                results.append(a)
                if (
                    (i == 0 or (i in (5, 9) and state == "cold"))
                    and k in ("total", "pss", "returned")
                    and a["gain"] != None
                ):
                    print(
                        name,
                        state,
                        i,
                        k,
                        *[
                            round(a[x], 4)
                            for x in ["base_median", "new_median", "gain"]
                        ],
                    )
    save(name, results)


summary(data, ["total", "write", "ready", "cpu", "rss", "pss", "uss"], "b_stats")
summary(gui, ["total", "first", "gap", "returned", "cpu", "hits"], "g_stats")
summary(peaks, ["rss", "pss", "uss"], "m_stats")
for file in ("stress", "stress2"):
    if not Path(file).exists():
        continue
    s = read(file)
    if s:
        print(
            "stress",
            len(s),
            s[-1][2] - s[0][2] + s[-1][4],
            max(r[5] for r in s),
            s[-1][9:],
        )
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
                for r in s
            ],
        )
