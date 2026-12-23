"""Start the Qt probe under its interpreter. Sample process tree from outside."""

import sys, subprocess, time, json
from pathlib import Path
import psutil

with subprocess.Popen(
    [sys.argv[1], str(Path(__file__).with_name("gui.py")), sys.argv[2]]
) as child:
    parent = psutil.Process(child.pid)
    with open(sys.argv[3], "w") as out:
        while child.poll() is None:
            rows = []
            try:
                for p in [parent, *parent.children(recursive=True)]:
                    mem = p.memory_full_info()
                    t = p.cpu_times()
                    rows.append((p.pid, mem.rss, mem.pss, mem.uss, t.user + t.system))
            except psutil.Error:
                pass
            print(json.dumps([time.perf_counter(), rows]), file=out)
            time.sleep(0.2)
sys.exit(child.returncode)
