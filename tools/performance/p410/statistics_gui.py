"""Summarize private single-action timings. P95/P99 use nearest rank."""
import csv
from collections import defaultdict
from math import ceil
from statistics import median, mean, stdev


def main():
    grouped = defaultdict(list)
    with open("actions.csv", newline="") as source:
        for row in csv.DictReader(source):
            for field in ("sharp_s", "returned_s", "gap_s", "eye_s", "updated_s",
                          "worker_s", "run_peak_rss", "run_peak_pss", "run_peak_uss", "run_cpu_s"):
                if row[field]:
                    grouped[row["version"], row["sheet"], row["mode"], row["action"], field].append(float(row[field]))
    with open("percentiles.csv", "w", newline="") as dest:
        out = csv.writer(dest)
        out.writerow("version sheet mode action metric n min median mean max sd p95 p99".split())
        for key, values in sorted(grouped.items()):
            values.sort()
            n = len(values)
            out.writerow((*key, n, values[0], median(values), mean(values), values[-1],
                          stdev(values) if n > 1 else "", *(values[ceil(n*p)-1] for p in (.95, .99))))


if __name__ == "__main__":
    main()
