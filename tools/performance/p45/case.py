import time

startup = time.perf_counter()
import sys, time, json, hashlib, tempfile, os
from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QSettings, QCoreApplication, QEvent
from plancheck.gui.app import Window

i = int(sys.argv[1])
f = sorted(Path("../p2/01-Originale").resolve().glob("*"))[i - 1]
os.environ["TRACE"] = sys.argv[2] + "/profile" + str(i)
app = QApplication([])
tmp = tempfile.TemporaryDirectory()
w = Window(QSettings(tmp.name + "/settings.ini", QSettings.IniFormat))
w.show()
c = w.previews[0].canvas
errors = []
w._error = lambda *args: errors.append(str(args))

clock = time.perf_counter


def log(*data):
    with open(Path(sys.argv[2]) / "details", "a") as out:
        print(json.dumps([i, *data]), file=out)


log("startup", clock() - startup)
base = w.jobs.start


def observe(fn, cb, priority=0):
    submitted = clock()
    task = getattr(getattr(fn, "func", fn), "__name__", "?")
    times = []

    def work():
        times.append(clock())
        cpu = time.thread_time()
        try:
            return fn()
        finally:
            times.extend([clock(), time.thread_time() - cpu])

    def ready(*a):
        log("job", task, priority, submitted, *times, clock())
        return cb(*a)

    return base(work, ready, priority)


w.jobs.start = observe


def timed(obj, name):
    func = getattr(obj, name)

    def call(*args, **kw):
        t = clock()
        try:
            return func(*args, **kw)
        finally:
            log(name, clock() - t)

    setattr(obj, name, call)


timed(w, "_update_layer_rows")
if hasattr(w, "_refresh_eyes"):
    timed(w, "_refresh_eyes")
timed(w.documents.worker, "call")
old = w.analysis.worker.call


def observed(op, *a, **kw):
    start = clock()
    try:
        return old(op, *a, **kw)
    finally:
        log("work", op, clock() - start)


w.analysis.worker.call = observed


def test(name, action, done):
    log("begin", name, clock())
    t = last = clock()
    gap = 0
    action()
    first = layers = sharp = None
    gaps = []
    while True:
        app.processEvents()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        now = clock()
        gap = max(gap, now - last)
        last = now
        gaps.append(gap if not gaps else now - prev)
        prev = now
        if c.sizes and c.is_sharp() and sharp is None:
            sharp = now - t
        if c.image is not None and first is None:
            first = now - t
        if w.plans[0] and layers is None:
            layers = now - t
        if errors:
            raise RuntimeError(errors)
        if done():
            break
        if now - t > (600 if name in ("early", "post", "prepare", "click") else 100):
            raise TimeoutError(name)
        time.sleep(0.005)
    log(
        name,
        sharp,
        gaps,
        w.layer_hits,
        w.layer_fallbacks,
        len(w.layer_cache),
        w.documents.started,
    )
    print(json.dumps([i, name, now - t, gap, first, layers]), flush=True)


test("open", lambda: w.set_file(0, f), lambda: w.plans[0] and c.sizes and c.is_sharp())
c.hand = False
pt = json.load(open(f"../p512/probe{i}.json"))[0]["position"]
if sys.argv[3] == "early":
    test(
        "early", lambda: w._pick_plan_element(0, pt, 0.6), lambda: not w.analysis.active
    )
test("prepare", lambda: w._prepare_plan_selection(0), lambda: not w.selection_preparing)
for k in range(20):
    test(
        "click", lambda: w._pick_plan_element(0, pt, 0.6), lambda: not w.analysis.active
    )
    app.processEvents()
    log("selection", str(w.element_selection)[:80])
ls = w.plans[0].layers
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
w.close()
end = clock() + 90
while w.isVisible() or w.jobs.busy:
    app.processEvents()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    assert clock() < end
    time.sleep(0.003)
assert w.jobs.pool.waitForDone(5000)
