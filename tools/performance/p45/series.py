"""Private root contains p2/01-Originale, v23/Blaetter.json and p512/probeN.json."""

import os, sys, subprocess, time, json, psutil, concurrent.futures, hashlib
from pathlib import Path

w = Path.cwd()
plans = sorted((w / "p2/01-Originale").glob("*.pdf"))
assert len(plans) == 10
for f, b in zip(plans, json.load(open("v23/Blaetter.json")), strict=True):
    assert (
        f.name == b["file"]
        and hashlib.sha256(f.read_bytes()).hexdigest() == b["sha256"]
    )


def run(pair):
    i, j = pair
    d = w / "raw" / f"{i}-{j}"
    d.mkdir(exist_ok=True)
    if (d / "ok").exists():
        return
    env = dict(os.environ, OPENBLAS_NUM_THREADS="1")
    if j in (1, 3):
        env["PYTHONPATH"] += os.pathsep + str(
            Path(__file__).resolve().parent / "sampler"
        )
    with (
        open(d / "log", "w") as log,
        open(d / "err", "w") as err,
        open(d / "usage", "w") as usage,
    ):
        p = subprocess.Popen(
            [
                os.environ["P"],
                str(Path(__file__).with_name("case.py").resolve()),
                str(i),
                str(d),
                "normal",
            ],
            cwd=w / "perf44",
            stdout=log,
            stderr=err,
            env=env,
        )
        proc = psutil.Process(p.pid)
        while p.poll() is None:
            try:
                vals = []
                for q in [proc, *proc.children(recursive=True)]:
                    with q.oneshot():
                        mem = q.memory_full_info()
                        vals.append(
                            [
                                q.pid,
                                mem.rss,
                                mem.pss,
                                mem.uss,
                                sum(q.cpu_times()[:2]),
                                q.io_counters().write_bytes,
                            ]
                        )
                print(json.dumps([time.perf_counter(), vals]), file=usage, flush=True)
            except psutil.Error:
                pass
            time.sleep(0.5)
        print(i, j, p.returncode, flush=True)
        if p.returncode == 0:
            (d / "ok").touch()


with concurrent.futures.ThreadPoolExecutor(int(sys.argv[1])) as pool:
    list(
        pool.map(
            run, [(i, j) for j in range(1, 6) for i in [10, 5, 9, 2, 7, 6, 3, 8, 1, 4]]
        )
    )
