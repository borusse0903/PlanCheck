import sys, time, json, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))


def peak():
    if sys.platform != "linux":
        return None
    import resource

    return resource.getrusage(0).ru_maxrss // 1024


from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QSettings
from plancheck.gui import app as a, preview as v

i = 1
f = Path(sys.argv[1]).resolve(strict=True)
app = QApplication([])
tmp = tempfile.TemporaryDirectory()
w = a.Window(QSettings(tmp.name + "/settings.ini", QSettings.IniFormat))
w.show()
c = w.previews[0].canvas
clock = time.perf_counter
t0 = clock()


def log(*x):
    print(json.dumps([i, round(clock() - t0, 3), *x]), flush=True)


def hook(m, k):
    old = getattr(m, k)

    def wrap(*args, **kw):
        t = clock()
        try:
            return old(*args, **kw)
        finally:
            log(k, round(clock() - t, 3))

    setattr(m, k, wrap)


import plancheck.plan_frame as pf, plancheck.pdf_layers as pl, plancheck.extract as ex

hook(pl, "detach_frames")
hook(pf, "source_frames")
hook(ex, "analyze_pdf")
for k in [
    "inspect_plan",
    "write_layer_preview",
    "render_overview",
    "prepare_selection",
    "pick_element",
]:
    hook(a, k)
for k in ["render_tiles", "render_overview"]:
    hook(v, k)


def test(name, action, done):
    t = last = clock()
    gap = 0
    action()
    while True:
        app.processEvents()
        now = clock()
        gap = max(gap, now - last)
        last = now
        if done():
            break
        if now - t > 300:
            raise TimeoutError(name)
        time.sleep(0.005)
    log(name, round(now - t, 3), round(gap, 3), peak())


test("open", lambda: w.set_file(0, f), lambda: c.sizes and c.is_sharp())
ls = w.plans[0].layers
log("layers", len(ls))
if ls:
    l = next((x for x in ls if x.visible), ls[0])
    for name, show in [
        ("switch", not l.visible),
        ("back", l.visible),
        ("repeat", not l.visible),
    ]:
        rev = c.document_revision
        test(
            name,
            lambda: w._set_layer_previews([(0, l)], show),
            lambda: c.document_revision > rev and c.is_sharp(),
        )
test("idle", lambda: None, lambda: not w.jobs.busy)
log("end")
w.close()
