"""Summarise the private JSONL series without storing plan names."""

import csv, json, statistics as st, math
from pathlib import Path
from collections import defaultdict, Counter

root = Path("raw")
out = Path("tables")
out.mkdir(exist_ok=True)


def read(f):
    return (
        [json.loads(x) for x in f.read_text().splitlines() if x.startswith("[")]
        if f.exists()
        else []
    )


def save(name, rows):
    if not rows:
        return
    with open(out / (name + ".csv"), "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=list(dict.fromkeys(k for row in rows for k in row)),
            delimiter=";",
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(rows)


def pct(data, p):
    return sorted(data)[math.ceil(len(data) * p / 100) - 1]


def stats(label, rows):
    data = defaultdict(list)
    for r in rows:
        for key, num in r.items():
            if key not in ("sheet", "run", "name") and isinstance(num, (int, float)):
                data[r["sheet"], r.get("name", ""), key].append(num)
    summary = []
    for (sheet, name, key), v in sorted(data.items()):
        row = dict(
            sheet=sheet,
            name=name,
            metric=key,
            n=len(v),
            minimum=min(v),
            maximum=max(v),
            mean=st.mean(v),
            median=st.median(v),
            sd=st.stdev(v) if len(v) > 1 else None,
        )
        for q in (90, 95, 99):
            if len(v) >= 100:
                row["P" + str(q)] = pct(v, q)
        summary.append(row)
    save(label, rows)
    save(label + "_stats", summary)


def summarize():
    rows = []
    gaps = []
    jobs = []
    hits = []
    cpu = []
    for done in sorted(root.glob("*-*/ok")):
        d = done.parent
        i, j = map(int, d.name.split("-"))
        head = dict(sheet=i, run=j)
        a = read(d / "log")
        b = read(d / "details")
        u = read(d / "usage")
        assert len(a) == 25
        row = dict(
            **head,
            start=b[0][2],
            first_image=a[0][4],
            inspect=a[0][5],
            open=a[0][2],
            prepare=a[1][2],
            first_pick=a[2][2],
            same_pick=st.median(x[2] for x in a[3:22]),
            switch=a[22][2],
            back=a[23][2],
            repeat=a[24][2],
        )
        for op in ("slice", "normalize", "prepare", "pick"):
            spans = [x[3] for x in b if x[1:3] == ["work", op]]
            if spans:
                row[op + "_sum"] = sum(spans)
                row[op + "_max"] = max(spans)
                row[op + "_count"] = len(spans)
        for k, pos in [("RSS", 1), ("PSS", 2), ("USS", 3)]:
            row[k] = max(sum(x[pos] for x in group) for _, group in u) / 1048576
        peaks = {}
        for t, group in u:
            for x in group:
                peaks[x[0]] = x[4]
            cpu.append(
                dict(
                    **head,
                    t=t - u[0][0],
                    PSS=sum(x[2] for x in group) / 1048576,
                    cpu=sum(peaks.values()),
                )
            )
        row["cpu"] = sum(peaks.values())
        for x in b:
            if x[1] == "begin":
                phase = x[2]
            if x[1] == "job":
                _, _, task, priority, submit, start, finish, used, received = x
                jobs.append(
                    dict(
                        **head,
                        phase=phase,
                        task=task,
                        priority=priority,
                        submitted=submit - u[0][0],
                        queue=start - submit,
                        wall=finish - start,
                        threadCPU=used,
                        delivery=received - finish,
                    )
                )
            if x[1] in ("open", "prepare", "click", "switch", "repeat", "back"):
                gaps.extend(dict(**head, name=x[1], ms=v * 1000) for v in x[3])
        for f in d.glob("profile*"):
            lines = f.read_text().splitlines()
            counts = Counter(
                x.split()[0].split(":")[0]
                for x in lines
                if x and not x.startswith("GC ")
            )
            hits.extend(
                dict(**head, process=f.name, leaf=k, n=n)
                for k, n in counts.most_common()
            )
        rows.append(row)
    stats("core", rows)
    save("resources", cpu)
    save("jobs", jobs)
    save("samples", hits)
    buckets = Counter(
        (
            x["name"],
            next(
                (n for n in (16.7, 33, 50, 100, 250, 500, 1000) if x["ms"] < n),
                ">=1000",
            ),
        )
        for x in gaps
    )
    save("buckets", [dict(name=k[0], upper_ms=k[1], n=v) for k, v in buckets.items()])
    stats(
        "gaps",
        [
            dict(sheet=i, name=label, ms=x["ms"])
            for i in [0]
            for label in ("open", "prepare", "click", "switch", "repeat", "back")
            for x in gaps
            if x["name"] == label
        ],
    )
    nav = []
    for i, j, label, start, action, end, gap, frames, events, cache, rss in read(
        root / "nav"
    ):
        intervals = [b[0] - a[0] for a, b in zip(frames, frames[1:])]
        nav.append(
            dict(
                sheet=i,
                run=j,
                name=label,
                total=end,
                after_last=end - action,
                first_paint=frames[0][0] - start if frames else None,
                paint_count=len(frames),
                sharp_paints=sum(x[1] for x in frames),
                longest_paint_gap=max(intervals, default=None),
                gap=gap,
                requests=len(events),
                requested_px=sum(e[3] for e in events),
                bounding_px=sum(e[4] for e in events),
                empty=sum(e[-1] == 0 for e in events),
                cache=cache,
            )
        )
    stats("navigation", nav)
    layers = []
    for i, j, label, n, t, write, dims, image, used, size, fail, trace in read(
        root / "layers"
    ):
        layers.append(
            dict(
                sheet=i,
                run=j,
                name=label,
                visible=n,
                write=write,
                dimensions=dims,
                overview=image,
                total=write + dims + image,
                cpu=used,
                bytes=size,
                fallbacks=fail,
                **{"stage_" + x[0]: x[2] for x in trace},
            )
        )
    stats("layers", layers)
    stats(
        "viewer",
        [
            dict(sheet=i, name=name + str(sign), first=first, last=last, changes=n)
            for i, name, sign, first, last, n in read(root / "viewers")
        ],
    )
    stats(
        "export",
        [
            dict(
                sheet=i,
                name=v + "-" + mode,
                run=j,
                total=t,
                cpu=cpu,
                preview=preview,
                save=save_time,
                marks=count,
                size=size,
                **parts,
            )
            for v in ["now", "old"]
            for i, j, mode, t, cpu, preview, save_time, count, size, parts in read(
                root / ("compare-" + v)
            )
        ],
    )
    save(
        "soak",
        [
            dict(
                cycle=i,
                sheet=i % 10 + 1,
                time=t,
                rss=m / 1024,
                cleared=a / 1024,
                cache=c,
                cpu=cpu,
                open=steps[0][0],
                maxgap=max(s[1] for s in steps),
            )
            for i, t, m, a, c, cpu, steps in read(root / "soak")
        ],
    )
    stats(
        "dual",
        [
            dict(
                sheet=0,
                name=label,
                run=j,
                returned=returned,
                settled=stable,
                gap=gap,
                paints=len(frames),
            )
            for j, label, t, returned, stable, gap, frames in read(root / "dual")
        ],
    )
    inventory = []
    for i, size, box, objs, ocg, refs, c in read(root / "inventory"):

        def count(keys):
            return sum(c.get(k, 0) for k in keys.split())

        inventory.append(
            dict(
                sheet=i,
                bytes=size,
                width=box[2] - box[0],
                height=box[3] - box[1],
                objects=objs,
                OCG=ocg,
                unique_X=refs,
                Do=count("Do"),
                forms=count("forms"),
                depth=count("depth"),
                segments=count("l c y v re"),
                texts=count("Tj TJ") + c.get("'", 0) + c.get('"', 0),
                text_bytes=c.get("text bytes", 0),
                clips=count("W W*"),
                matrices=count("cm"),
                images=count("images"),
                image_pixels=count("pixels"),
            )
        )
    save("inventory", inventory)
    if len(inventory) == 10 and len(set(x["sheet"] for x in rows)) == 10:
        corr = []
        for metric in ["open", "prepare", "switch", "first_pick", "PSS"]:
            target = [
                st.median(r[metric] for r in rows if r["sheet"] == i)
                for i in range(1, 11)
            ]
            for k in list(inventory[0])[1:]:
                v = [r[k] for r in inventory]
                if len(set(v)) > 1:
                    corr.append(
                        dict(
                            metric=metric,
                            feature=k,
                            rho=st.correlation(v, target, method="ranked"),
                        )
                    )
        save("correlations", corr)
    interrupts = []
    for i, op, active, t, end, gap, frames, worker in read(root / "interrupt"):
        pick = next((x for x in worker if x[0] == "pick"), None)
        interrupts.append(
            dict(
                sheet=i,
                name=op,
                active=active,
                total=end,
                gap=gap,
                firstpaint=frames[0][0] - t if frames else None,
                wait_pick=pick[1] - t if pick else None,
                pick=pick[2] - pick[1] if pick else None,
                after_pick=t + end - pick[2] if pick else None,
            )
        )
    save("interrupt", interrupts)
    for name in ["ink", "ink-solo"]:
        stats(
            name,
            [
                dict(
                    sheet=count,
                    name=f"{shape}-{width}-{flag}",
                    run=j,
                    wall=wall,
                    cpu=used,
                )
                for shape, count, width, j, flag, wall, used in read(root / name)
            ],
        )
    stats(
        "cache",
        [
            dict(
                sheet=a[1],
                run=a[2],
                name=a[3],
                open=a[4],
                first=a[5][0],
                last=a[5][-1],
                sum=sum(a[5]),
                bytes=a[6],
            )
            for a in read(root / "cache")
            if a[0] == "cache"
        ],
    )
    save(
        "idle",
        [
            dict(
                sheet=d.parent.name,
                open=a[0][2],
                prepare=a[1][2],
                first=a[2][2],
                switch=a[22][2],
                back=a[23][2],
                repeat=a[24][2],
            )
            for d in Path("quiet").glob("*/log")
            if len(a := read(d)) == 25
        ],
    )
    save(
        "frame_gaps",
        [
            dict(sheet=i, run=j, name=label, ms=1000 * (b[0] - a[0]))
            for i, j, label, start, action, end, gap, frames, events, cache, rss in read(
                root / "nav"
            )
            for a, b in zip(frames, frames[1:])
        ],
    )


if __name__ == "__main__":
    summarize()
