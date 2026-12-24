"""Run from a private test root with p2/01-Originale. Requires psutil."""
import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

import psutil


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--rounds", default=5, type=int)
    args = parser.parse_args()
    if sys.platform != "win32" or sys.maxsize <= 2**32:
        parser.error("Use native 64-bit Windows")
    if len(list(Path("p2/01-Originale").glob("*.pdf"))) != 10:
        parser.error("Expected ten local plans")
    root = args.out
    root.mkdir(parents=True, exist_ok=False)
    (root / "platform.txt").write_text(platform.platform() + "\n" + sys.version)
    script = Path(__file__).resolve().parents[1] / "p462/gui.py"
    for r in range(max(10, args.rounds)):
        for i in range(1, 11):
            if r >= max(5, args.rounds) and i not in (5, 9):
                continue
            for mode in ("single", "all"):
                dest = root / f"win-{r+1}-{i}-{mode}"
                env = dict(os.environ, MODE=mode, QT_QPA_PLATFORM="windows")
                started = time.monotonic()
                with dest.open("wb") as out, dest.with_suffix(".err").open("wb") as err, \
                        dest.with_suffix(".mem").open("w") as memory:
                    with subprocess.Popen([sys.executable, str(script), str(i)],
                                          env=env, stdout=out, stderr=err) as child:
                        parent = psutil.Process(child.pid)
                        while child.poll() is None:
                            rows = []
                            try:
                                for proc in [parent, *parent.children(recursive=True)]:
                                    m = proc.memory_info()
                                    cpu = proc.cpu_times()
                                    # No Linux PSS/USS. Store private bytes separately.
                                    rows.append([proc.pid, m.rss, 0, 0, cpu.user + cpu.system,
                                                 m.private, proc.num_handles(), proc.num_threads()])
                            except psutil.Error:
                                pass
                            print(json.dumps([time.perf_counter(), rows]), file=memory)
                            if time.monotonic() - started > 600:
                                child.kill()
                                raise TimeoutError(dest.name)
                            time.sleep(.2)
                    if child.returncode:
                        raise RuntimeError(dest.name)
                dest.with_suffix(".ok").touch()


if __name__ == "__main__":
    main()
