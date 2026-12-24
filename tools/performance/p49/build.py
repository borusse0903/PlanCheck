"""Explicit local build. Never compile or download code at application start."""
from pathlib import Path
import os
import subprocess
import sys


def main():
    source = Path(__file__).resolve().parents[1] / "p48/probe.c"
    target = Path(sys.argv[1]).resolve()
    if target.exists() or sys.maxsize <= 2**32:
        raise SystemExit("Require a new destination and 64-bit Python")
    if os.name == "nt":
        command = ["cl", "/LD", "/O2", "/fp:strict", "/W4", str(source),
                   "/link", "/OUT:" + str(target)]
    else:
        command = ["cc", "-std=c11", "-O3", "-ffp-contract=off", "-Wall",
                   "-Werror", "-fPIC", "-shared", str(source), "-o", str(target)]
    subprocess.run(command, cwd=target.parent, check=True)


if __name__ == "__main__":
    main()
