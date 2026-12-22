"""Run only on a dedicated, disposable Xvfb display."""

import sys

if "--isolated-xvfb" not in sys.argv:
    raise SystemExit(
        "Use xvfb-run -a dbus-run-session -- python viewers.py --isolated-xvfb PDF ..."
    )
sys.argv.remove("--isolated-xvfb")
from PIL import ImageGrab
import subprocess as sp, time, os, pathlib, tempfile, json


def xd(*args):
    return sp.check_output(["xdotool", *args]).decode().strip()


def frame():
    return hash(ImageGrab.grab((350, 260, 750, 540)).tobytes())


for i, f in enumerate([pathlib.Path(arg).resolve() for arg in sys.argv[1:]], 1):
    for name, key in [("okular", "ctrl+plus"), ("mupdf", "plus")]:
        with tempfile.TemporaryDirectory() as h:
            env = dict(os.environ, HOME=h, XDG_CONFIG_HOME=h, XDG_DATA_HOME=h)
            cmd = [name] if name == "okular" else [name, "-r", "36"]
            p = sp.Popen(cmd + [f], env=env)
            try:
                time.sleep(4)
                for _ in range(90):
                    if p.poll() is not None:
                        raise RuntimeError("Viewer exited")
                    if (
                        sp.run(
                            ["xdotool", "search", "--onlyvisible", "--name", "."],
                            stdout=sp.DEVNULL,
                        ).returncode
                        == 0
                    ):
                        break
                    time.sleep(1)
                win = xd("search", "--onlyvisible", "--name", ".").splitlines()[-1]
                xd(
                    "windowsize",
                    win,
                    "1024",
                    "768",
                    "windowfocus",
                    win,
                    "mousemove",
                    "540",
                    "400",
                )
                time.sleep(1.5)
                for sign in [1, -1] * 5:
                    prev = frame()
                    t = time.monotonic()
                    first = last = None
                    changes = 0
                    xd("key", key if sign == 1 else key.replace("plus", "minus"))
                    while time.monotonic() - t < 6:
                        cur = frame()
                        dt = time.monotonic() - t
                        if cur != prev:
                            first = first or dt
                            last = dt
                            prev = cur
                            changes += 1
                        if last and dt - last > 1.1:
                            break
                        time.sleep(0.025)
                    print(json.dumps([i, name, sign, first, last, changes]), flush=True)
            except Exception as e:
                print(i, name, type(e).__name__, flush=True)
            finally:
                p.terminate()
                p.wait()
