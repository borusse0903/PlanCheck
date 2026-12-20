import sys, time, json, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))


def peak():
    if sys.platform != "linux":
        return None
    import resource

    return resource.getrusage(0).ru_maxrss // 1024


from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QSettings, QCoreApplication, QEvent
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


def monitor(lane):
    call = lane.worker.call

    def timed(operation, *args, **kwargs):
        start = clock()
        try:
            return call(operation, *args, **kwargs)
        finally:
            log(operation, round(clock() - start, 3))

    lane.worker.call = timed


monitor(w.documents)
monitor(w.analysis)
if "--no-preload" in sys.argv:
    w.plan_preload_timer.timeout.disconnect()
hook(a, "render_overview")
for k in ["render_tiles", "render_overview"]:
    hook(v, k)


def test(name, action, done):
    t = last = clock()
    gap = 0
    observed = set()
    action()
    while True:
        app.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        now = clock()
        if name == "open":
            for event, ready in (("visible", c.image is not None), ("layer_list", w.plans[0]),
                                 ("sharp", c.sizes and c.is_sharp())):
                if ready and event not in observed:
                    log(event, round(now - t, 3))
                    observed.add(event)
        gap = max(gap, now - last)
        last = now
        if done():
            break
        if now - t > 300:
            raise TimeoutError(name)
        time.sleep(0.005)
    log(name, round(now - t, 3), round(gap, 3), peak())


test("open", lambda: w.set_file(0, f), lambda: w.plans[0] and c.sizes and c.is_sharp())
if "--await-preload" in sys.argv and "--no-preload" not in sys.argv:
    test("prepared", lambda: None, lambda: w.analysis.started > 0 and not w.jobs.busy)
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
for name, lane in (("documents", w.documents), ("analysis", w.analysis)):
    log(name, lane.started, lane.skipped, lane.worker.starts)
log("layer_cache", w.layer_hits, w.layer_fallbacks)
log("end")
w.close()
