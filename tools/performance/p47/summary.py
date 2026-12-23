"""Aggregate completed GUI and renderer runs outside version control."""
import csv
import json
from pathlib import Path
from statistics import median, mean, pstdev
from collections import defaultdict


def data(path):
    with open(path, encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def summarize():
    values = defaultdict(list)

    def add(group, version, sheet, action, metric, value):
        if value is not None:
            for key in (0, sheet):
                values[group, version, key, action, metric].append(float(value))

    for root in ("gui", "runs"):
        for done in sorted(Path(root).glob("*.ok")):
            version = done.name.split("-")[0]
            for row in data(done.with_suffix("")):
                if root == "gui":
                    for metric in ("total", "gap", "first", "eye", "returned", "rss"):
                        add(root, version, row["sheet"], row["state"], metric, row[metric])
                else:
                    row["cpu_total"] = row["cpu"] + row.get("childcpu", 0)
                    for metric in ("cpu_total", "wall", "cpu", "feedback", "gap", "load", "switch",
                                   "render", "rss", "hits", "loads", "renders"):
                        add(root, version, row["i"], row["action"], metric, row[metric])
    for done in sorted(Path("cold").glob("*.ok")):
        row = data(done.with_suffix(""))[-1]
        for metric in ("opened", "wall", "protect", "prune", "cpu", "gap", "display"):
            add("cold", "ipc", row["sheet"], row["mode"], metric, row[metric])
    for n, rep, times, cpu, groups, full, restricted in data("prep"):
        for name, value in zip(("protect", "prune", "both", "cpu", "bytes_all",
                                "bytes_restricted"), [*times, sum(times), cpu, full, restricted]):
            add("preparation", "shared", n, "build", name, value)
    with open("distributions.csv", "w", encoding="utf-8-sig", newline="") as out:
        writer = csv.writer(out, delimiter=";")
        writer.writerow("series version sheet action metric count min median mean max sd".split())
        for key, x in sorted(values.items()):
            writer.writerow([*key, len(x), min(x), median(x), mean(x), max(x), pstdev(x)])


if __name__ == "__main__":
    summarize()
