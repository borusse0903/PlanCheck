import statistics as s, json, csv, math
from pathlib import Path

w = csv.writer(open("first.csv", "w"))
w.writerow("version plan run first_sharp end gap".split())
z = csv.writer(open("stats.csv", "w"))
z.writerow("version sheet n min median mean max sd p95 p99".split())
for v in ["old", "new"]:
    a = []
    for p in Path("cadlog").glob(v + "-*"):
        if p.suffix:
            continue
        for i, _, active, start, t, gap, frames, workers in map(json.loads, open(p)):
            assert active
            x = next(f[0] - start for f in frames if f[2] and f[3])
            w.writerow([v, i, p.stem.split("-")[1], x, t, gap])
            if t - x > 0.1:
                print(v, i, x, t)
            a.append((i, x))
    assert len(a) == 75
    for i in range(11):
        y = sorted(x for j, x in a if not i or j == i)
        z.writerow(
            [
                v,
                i,
                len(y),
                min(y),
                s.median(y),
                s.mean(y),
                max(y),
                s.stdev(y),
                *[y[math.ceil(q * len(y)) - 1] for q in [0.95, 0.99]],
            ]
        )
    print(v, s.mean(x for _, x in a))
