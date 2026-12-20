"""Measure the whole application process tree, including interpreter startup."""
import json
from pathlib import Path
import subprocess
import sys
import time

import psutil


def main():
    if len(sys.argv) < 2:
        raise SystemExit("tree.py PDF [--no-preload]")
    script = Path(__file__).with_name("window.py")
    t = time.perf_counter()
    peak = children = 0
    cpu = {}
    child = psutil.Popen([sys.executable, str(script), *sys.argv[1:]], stdin=subprocess.DEVNULL)
    try:
        while child.poll() is None:
            rss = 0
            try:
                group = [child] + child.children(recursive=True)
                children = max(children, len(group)-1)
                for proc in group:
                    rss += proc.memory_info().rss
                    times = proc.cpu_times()
                    cpu[proc.pid, proc.create_time()] = times.user + times.system
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
            peak = max(peak, rss)
            time.sleep(.05)
    finally:
        if child.poll() is None:
            child.terminate()
            child.wait()
    print(json.dumps(dict(seconds=time.perf_counter()-t, rss_sum_peak=peak,
                          cpu_seconds=sum(cpu.values()), children=children,
                          exit_code=child.returncode)))
    return child.returncode


if __name__ == "__main__":
    sys.exit(main())
