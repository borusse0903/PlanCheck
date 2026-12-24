"""Summarise complete, private p462/gui.py runs from a separate working tree."""
import csv
from collections import defaultdict
import json
from pathlib import Path
import statistics as st


def rows(folder):
    for marker in sorted(folder.glob("*.ok")):
        name, run, sheet, mode = marker.stem.split("-")
        samples = [json.loads(line)[1] for line in marker.with_suffix(".mem").read_text().splitlines()]
        peak = [max(sum(p[k] for p in sample) for sample in samples) for k in (1, 2, 3)]
        cpu = {}
        for sample in samples:
            for process in sample:
                cpu[process[0]] = max(cpu.get(process[0], 0), process[4])
        states = set()
        for line in marker.with_suffix("").read_text().splitlines():
            item = json.loads(line)
            state = item["state"]
            assert state not in states and int(sheet) == item["sheet"]
            states.add(state)
            yield (name, int(sheet), mode, state, int(run), item["total"],
                   item["gap"], item["returned"], item["eye"], item["updated"],
                   sum(call[2] for call in item["calls"]), *peak, sum(cpu.values()))
        assert {"open", "fresh_global", "fresh_return"} <= states if mode == "all" else (
            {"open", "cold", "repeat", "global", "show"} <= states)


def main():
    grouped = defaultdict(list)
    with open("actions.csv", "w", newline="") as out:
        writer = csv.writer(out)
        writer.writerow("version sheet mode action run sharp_s gap_s returned_s eye_s updated_s "
                        "worker_s run_peak_rss run_peak_pss run_peak_uss run_cpu_s".split())
        for folder in (Path("gui"), Path("history")):
            for row in rows(folder):
                writer.writerow(row)
                grouped[row[:4]].append(row[5])
    with open("summary.csv", "w", newline="") as out:
        writer = csv.writer(out)
        writer.writerow("version sheet mode action n min median max mean stdev".split())
        for key, values in sorted(grouped.items()):
            assert len(values) >= 5, key
            writer.writerow((*key, len(values), min(values), st.median(values), max(values),
                             st.mean(values), st.stdev(values)))


if __name__ == "__main__":
    main()
