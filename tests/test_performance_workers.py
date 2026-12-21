"""Process and preview regressions on synthetic, unidentifiable documents."""
from pathlib import Path
import time

import pikepdf
import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from plancheck.gui.app import Window
from plancheck.gui.backend import page_sizes, render_overview
from plancheck.gui.frame_base import FrameBases, generation
from plancheck.gui.process_lane import Worker
from plancheck.pdf_layers import read_layers, write_layer_preview


def document(path):
    with pikepdf.new() as pdf:
        groups = [pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.OCG, Name="Doppelt"))
                  for _ in range(2)]
        pdf.Root.OCProperties = pikepdf.Dictionary(
            OCGs=groups, D=pikepdf.Dictionary(ON=groups, OFF=[]))
        for rotate in [0, 90]:
            page = pdf.add_blank_page(page_size=(310, 210))
            page.Rotate = rotate
            page.UserUnit = 1.5
            page.CropBox = [10, 5, 300, 205]
            page.Resources = pikepdf.Dictionary(Properties=pikepdf.Dictionary(A=groups[0], B=groups[1]))
            page.Contents = pdf.make_stream(
                b"/OC /A BDC 30 30 20 80 re f EMC /OC /B BDC 80 30 80 40 re f EMC")
        pdf.save(path)
    with pikepdf.open(path) as pdf:
        return read_layers(pdf)


def raster(path):
    images = []
    for index, size in enumerate(page_sizes(path)):
        image = render_overview(path, index, size)
        rgba = image.convertToFormat(image.Format.Format_RGBA8888)
        images.append(bytes(rgba.constBits()))
    return images


def test_protected_base_matches_reference(tmp_path):
    source, a, b = [tmp_path / f"{n}.pdf" for n in range(3)]
    layers = document(source)
    original = source.read_bytes()
    bases = FrameBases()
    results = []
    for layer in layers:
        state = {layer.key: False}
        write_layer_preview(source, a, state)
        bases.write(source, b, state, set(), "original", True)
        with pikepdf.open(b) as pdf:
            assert "/PlanCheckLayerOrigins" not in pdf.Root
        results.append(raster(b))
        assert results[-1] == raster(a)
    assert results[0] != results[1]
    assert len(bases.entries) == 1 and not bases.fallbacks
    assert source.read_bytes() == original


def test_budget_uses_original_pipeline(tmp_path):
    path = tmp_path / "source.pdf"
    state = {document(path)[0].key: False}
    bases = FrameBases(1)
    bases.write(path, tmp_path / "derived.pdf", state, set(), "original", True)
    assert bases.fallbacks == 1 and not bases.entries
    assert raster(path) != raster(tmp_path / "derived.pdf")


def test_worker_restarts_and_checks_generation(tmp_path):
    f = tmp_path / "Straße mit Leerzeichen.pdf"
    layers = document(f)
    worker = Worker()
    try:
        assert worker.call("inspect", f).layers[:2] == layers
        worker.process.kill()
        worker.process.wait(timeout=5)
        assert worker.call("inspect", f).layers[:2] == layers
        assert worker.starts == 2
        old = generation(f)
        with f.open("ab") as stream:
            stream.write(b"\n")
        with pytest.raises(RuntimeError, match="geändert"):
            worker.call("inspect", f, expected=old)
    finally:
        worker.stop(close=True)


def test_latest_layer_state_and_cache_recovery(tmp_path):
    app = QApplication.instance() or QApplication([])
    win = Window(QSettings(str(tmp_path / "prefs.ini"), QSettings.IniFormat))
    win.show()
    f = tmp_path / "source.pdf"
    document(f)
    c = win.previews[0].canvas

    def wait(predicate):
        limit = time.monotonic() + 15
        while not predicate():
            app.processEvents()
            time.sleep(.005)
            assert time.monotonic() < limit

    try:
        win.set_file(0, f)
        wait(lambda: win.plans[0] and c.sizes and c.is_sharp())
        layer = win.plans[0].layers[0]

        def switch(on):
            win._set_layer_previews([(0, layer)], on)

        for _ in range(50):
            switch(False)
            switch(True)
        switch(False)
        wait(lambda: c.path != f and not win.pending_layers)
        assert win.documents.started <= 3
        first = c.path
        expected = raster(first)
        switch(True)
        switch(False)
        wait(lambda: not win.pending_layers)
        assert win.layer_hits == 1 and c.path == first
        switch(True)
        first.write_bytes(b"damaged temporary copy")
        switch(False)
        wait(lambda: not win.pending_layers)
        assert c.path != first and raster(c.path) == expected
        assert win.layer_hits == 1
        switch(True)
        assert c.path == f
    finally:
        win.close()
        wait(lambda: not win.isVisible())
    assert win.documents.worker.closed and win.analysis.worker.closed


def test_replace_pending_document_and_reset(tmp_path):
    app = QApplication.instance() or QApplication([])
    win = Window(QSettings(str(tmp_path / "settings.ini"), QSettings.IniFormat))
    win.show()
    first, second = tmp_path / "first.pdf", tmp_path / "second.pdf"
    document(first)
    document(second)

    def settle():
        limit = time.monotonic() + 20
        while win.jobs.busy or win.pending_layers:
            app.processEvents()
            time.sleep(.005)
            assert time.monotonic() < limit

    try:
        win.set_file(0, first)
        win.set_file(0, second)
        settle()
        assert win.paths[0] == second and win.plans[0]
        layer = win.plans[0].layers[0]
        win._set_layer_previews([(0, layer)], False)
        win._new_comparison()
        settle()
        assert not win.pending_layers and not win.layer_cache
        assert win.previews[0].canvas.path is None
        win.set_file(0, first)
        settle()
        assert win.plans[0] and win.previews[0].canvas.path == first
    finally:
        win.close()
        settle()


@pytest.mark.parametrize("mode,highlight", [
    ("original", True), ("black", False), ("grayscale", False),
])
def test_layer_mapping_across_modes(tmp_path, mode, highlight):
    f = tmp_path / "duplicate.pdf"
    first, second = document(f)
    bases = FrameBases()
    for chosen, marked in ((first, second), (second, first)):
        state = {chosen.key: False}
        marks = frozenset([marked.key]) if highlight else frozenset()
        old = write_layer_preview(f, tmp_path / "old.pdf", state, marks, mode)
        new = bases.write(f, tmp_path / "new.pdf", state, marks, mode, True)
        assert raster(old) == raster(new)
        with pikepdf.open(old) as a, pikepdf.open(new) as b:
            assert [(l.name, l.visible) for l in read_layers(a)] == [
                (l.name, l.visible) for l in read_layers(b)
            ]
    assert not bases.fallbacks


def test_catalogue_collision_uses_fallback(tmp_path):
    source = tmp_path / "first.pdf"
    target = tmp_path / "marked.pdf"
    document(source)
    with pikepdf.open(source) as pdf:
        pdf.Root.PlanCheckLayerOrigins = pikepdf.String("keep")
        pdf.save(target)
    with pikepdf.open(target) as pdf:
        layer = read_layers(pdf)[0]
    cache = FrameBases()
    result = cache.write(target, tmp_path / "out.pdf", {layer.key: False}, set(),
                         "original", True)
    with pikepdf.open(result) as pdf:
        assert str(pdf.Root.PlanCheckLayerOrigins) == "keep"
    assert cache.fallbacks == 1


def test_navigation_during_inspection(tmp_path, monkeypatch):
    from threading import Event
    app = QApplication.instance() or QApplication([])
    win = Window(QSettings(str(tmp_path / "early.ini"), QSettings.IniFormat))
    source = tmp_path / "early.pdf"
    document(source)
    release = Event()
    call = win.documents.worker.call

    def slow(*args, **kwargs):
        assert release.wait(10)
        return call(*args, **kwargs)

    def wait(done):
        end = time.monotonic() + 10
        while not done():
            app.processEvents()
            time.sleep(.005)
            assert time.monotonic() < end

    monkeypatch.setattr(win.documents.worker, "call", slow)
    win.show()
    try:
        win.set_file(0, source)
        canvas = win.previews[0].canvas
        wait(lambda: canvas.image is not None)
        assert win.plans[0] is None
        canvas.step_zoom(1)
        zoom = canvas.zoom
        assert zoom > 1
        release.set()
        wait(lambda: win.plans[0] is not None)
        assert canvas.zoom == zoom
    finally:
        release.set()
        win.close()
        wait(lambda: not win.isVisible())


@pytest.mark.parametrize("extra,fast", [
    (b"", True), (b"% S in comment\n", False), (b"/Tag << /K ( S ) >> BDC EMC", False),
    (b"BI /W 1 /H 1 /BPC 8 /CS /G ID x EI", False),
])
def test_preview_strokes_keep_frame_and_fail_closed(tmp_path, extra, fast):
    from plancheck.plan_frame import preview_frames, source_frames
    from plancheck.preview_strokes import rewrite_preview
    f = tmp_path / "frame.pdf"
    with pikepdf.new() as pdf:
        for rotation in (0, 90, 180, 270):
            page = pdf.add_blank_page(page_size=(310, 210))
            page.Rotate = rotation
            page.UserUnit = 2
            page.Contents = pdf.make_stream(
                b"10 10 290 190 re S 80 10 m 80 15 l S 80 200 m 80 195 l S "
                b"80 80 m 110 110 l S " + extra)
        pdf.save(f)
    frames = {i: p.elements for i, p in enumerate(preview_frames(f).pages)}
    assert all(len(items) == 3 for items in frames.values())
    assert frames == {i: p.elements for i, p in enumerate(source_frames(f).pages)}
    with pikepdf.open(f) as pdf:
        original = [page.Contents.read_bytes() for page in pdf.pages]
        assert rewrite_preview(pdf, frames) == fast
        if not fast:
            assert original == [page.Contents.read_bytes() for page in pdf.pages]
    ref, actual = tmp_path / "ref.pdf", tmp_path / "actual.pdf"
    write_layer_preview(f, ref, {})
    FrameBases().write(f, actual, {}, set(), "original", True)
    assert raster(ref) == raster(actual)


def test_split_stream_frame_verification(tmp_path):
    from plancheck.plan_frame import preview_frames
    from plancheck.preview_strokes import rewrite_preview
    source = tmp_path / "parts.pdf"
    with pikepdf.new() as pdf:
        for extra in (b"", b"% S\n"):
            page = pdf.add_blank_page(page_size=(310, 210))
            page.Contents = pikepdf.Array([pdf.make_stream(b"10 10 290 190 re "),
                                          pdf.make_stream(b"S\n" + extra)])
        pdf.save(source)
    frames = {i: p.elements for i, p in enumerate(preview_frames(source).pages)}
    assert all(len(frame) == 1 for frame in frames.values())
    with pikepdf.open(source) as pdf:
        assert not rewrite_preview(pdf, frames)
        assert all(isinstance(p.Contents, pikepdf.Array) for p in pdf.pages)
        assert rewrite_preview(pdf, {0: frames[0]})
        assert b"190 re n" in b" ".join(pdf.pages[0].Contents.read_bytes().split())


@pytest.mark.parametrize("paint", [
    b"0 0 20 20 re f*", b"0 0 m 1 1 l s", b"BT (a) Tj ET",
    b"BT [(b)] TJ ET", b"BT (a) ' ET", b'BT 1 1 (b) " ET',
    b"BI /W 1 /H 1 /BPC 8 /CS /G ID x EI", b"/Sh sh",
])
def test_filtered_layer_scan_keeps_unassigned_paints(paint):
    from plancheck.pdf_layers import _has_unassigned_content
    with pikepdf.new() as pdf:
        page = pdf.add_blank_page()
        form = pdf.make_stream(b"/OC /A BDC /Other BMC " + paint + b" EMC EMC")
        form.Subtype = pikepdf.Name.Form
        form.BBox = [0, 0, 30, 30]
        page.Resources = pikepdf.Dictionary(XObject=pikepdf.Dictionary(F=form))
        page.Contents = pdf.make_stream(b"/F Do")
        assert not _has_unassigned_content(pdf)
        form.write(paint)
        assert _has_unassigned_content(pdf)


def test_navigation_reuses_only_unmodified_pages(tmp_path):
    from plancheck.gui.backend import TileSession, render_region
    source = tmp_path / "Technik ä.pdf"
    document(source)
    sizes = page_sizes(source)
    session = TileSession()
    try:
        for index in (0, 0, 1):
            size = sizes[index]
            region = (0., 0., size.width, size.height)
            cached = render_region(source, index, size, region, 2, session=session)
            assert cached == render_region(source, index, size, region, 2)
            assert session.key[1] == index
            original = session.page
            render_overview(source, index, size, session=session)
            assert original is session.page
        source.write_bytes(source.read_bytes() + b"\n% new generation\n")
        render_overview(source, index, size, session=session)
        assert original is not session.page
        assert session.key[0] == generation(source)
    finally:
        session.close()
    assert session.page is session.document is None


def test_fractional_zoom_keeps_anchor_and_timer(tmp_path):
    from PySide6.QtCore import QPointF
    from plancheck.gui.preview import Canvas
    from plancheck.gui.jobs import Jobs
    app = QApplication.instance() or QApplication([])
    source = tmp_path / "zoom.pdf"
    document(source)
    c = Canvas(Jobs())
    c.resize(800, 600)
    c.set_document(source, page_sizes(source))
    c.timer.stop()
    point = QPointF(365, 288)

    def anchor():
        rect = c._rect()
        return ((point.x()-rect.left())/rect.width(), (point.y()-rect.top())/rect.height())

    initial = anchor()
    c.step_zoom(.25, point)
    timer = c.timer.timerId()
    for _ in range(3):
        c.step_zoom(.25, point)
    assert c.timer.timerId() == timer
    assert c.zoom == pytest.approx(1.25)
    assert anchor() == pytest.approx(initial)
    c.step_zoom(-1, point)
    assert c.zoom == pytest.approx(1)
    assert anchor() == pytest.approx(initial)
    c.close()
    app.processEvents()


def test_close_releases_page_before_last_window_exits(tmp_path):
    app = QApplication.instance() or QApplication([])
    win = Window(QSettings(str(tmp_path / "exit.ini"), QSettings.IniFormat))
    source = tmp_path / "exit.pdf"
    document(source)
    canvas = win.previews[0].canvas
    render_overview(source, 0, page_sizes(source)[0], session=canvas.session)
    assert canvas.session.document is not None
    win.show()
    assert win.close()
    assert canvas.session.page is canvas.session.document is None
    app.processEvents()


def test_exit_joins_native_jobs_before_library_shutdown(tmp_path):
    import os
    import subprocess
    import sys

    marker = tmp_path / "order"
    code = """
import atexit, sys, time
from pathlib import Path
from PySide6.QtCore import QCoreApplication
from plancheck.gui.jobs import Jobs

app = QCoreApplication([])
def mark(value):
    with Path(sys.argv[1]).open('a') as stream:
        stream.write(value)

atexit.register(mark, 'shutdown')
jobs = Jobs()
jobs.start(lambda: (time.sleep(0.15), mark('finished')), lambda *_: None)
"""
    env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"))
    subprocess.run([sys.executable, "-c", code, str(marker)], env=env, check=True, timeout=15)
    assert marker.read_text() == "finishedshutdown"


def test_cancel_tile_then_render_exact_pixels(tmp_path, monkeypatch):
    from threading import Event
    import pypdfium2.raw as raw
    from plancheck.gui.backend import TileSession, render_tiles

    path = tmp_path / "synthetic.pdf"
    document(path)
    size = page_sizes(path)[0]
    boxes = [(2, 3, 120, 110), (115, 3, 225, 110)]
    expected = render_tiles(path, 0, size, boxes, 1.5)
    session = TileSession()
    session.cancel = Event()
    try:
        session.cancel.set()
        with pytest.raises(InterruptedError):
            render_tiles(path, 0, size, boxes, 1.5, session=session)
        session.cancel.clear()
        start = raw.FPDF_RenderPageBitmap_Start

        def pause(*args):
            start(*args)
            session.cancel.set()
            return raw.FPDF_RENDER_TOBECONTINUED

        with monkeypatch.context() as context:
            context.setattr(raw, "FPDF_RenderPageBitmap_Start", pause)
            with pytest.raises(InterruptedError):
                render_tiles(path, 0, size, boxes, 1.5, session=session)
        session.cancel.clear()
        assert render_tiles(path, 0, size, boxes, 1.5, session=session) == expected
    finally:
        session.close()


def test_cancel_only_on_return_to_complete_overview(tmp_path):
    from PySide6.QtCore import QPointF
    from plancheck.gui.jobs import Jobs
    from plancheck.gui.preview import Canvas

    app = QApplication.instance() or QApplication([])
    path = tmp_path / "return.pdf"
    document(path)
    sizes = page_sizes(path)
    canvas = Canvas(Jobs())
    canvas.resize(800, 580)
    canvas.set_document(path, sizes, overview=(0, render_overview(path, 0, sizes[0])))
    canvas.rendering = True
    for zoom in (3, 6, 3):
        canvas.set_view(zoom, QPointF(.5, .5))
        assert not canvas.cancel_level.is_set()
    canvas.set_view(.5, QPointF(.5, .5))
    assert canvas.cancel_level.is_set()
    canvas.rendering = False
    canvas.close()


def test_frame_preparation_reused_and_bounded(tmp_path, monkeypatch):
    from plancheck.gui import frame_base
    from plancheck.gui.worker import execute

    sources = [tmp_path / f"sheet-{i}.pdf" for i in range(3)]
    for source in sources:
        document(source)
    calls = []
    original = frame_base._build

    def track(source):
        calls.append(source)
        return original(source)

    monkeypatch.setattr(frame_base, "_build", track)
    bases = FrameBases()
    for path in sources:
        execute(bases, "prepare_frames", path, ())
        bases.write(path, tmp_path / "view.pdf", {}, frozenset(), "original", True)
    assert calls == sources
    assert len(bases.entries) == 2
    assert generation(sources[0]) not in bases.entries
    old = generation(sources[-1])
    with sources[-1].open("ab") as stream:
        stream.write(b"\n")
    with pytest.raises(RuntimeError):
        bases.prepare(sources[-1], old)
    bases.prepare(sources[-1])
    assert len(calls) == 4


def test_frame_intent_does_not_speculate_across_plans(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    win = Window(QSettings(str(tmp_path / "frame.ini"), QSettings.IniFormat))
    win.show()
    source = tmp_path / "one.pdf"
    other = tmp_path / "two.pdf"
    document(source)
    document(other)
    from plancheck.gui.backend import inspect_plan
    calls = []
    canvas = win.previews[0].canvas
    monkeypatch.setattr(win.layers, "underMouse", lambda: True)
    monkeypatch.setattr(canvas, "is_sharp", lambda: True)
    monkeypatch.setattr(win.documents, "submit", lambda key, *a, **k: calls.append(key))
    try:
        canvas.timer.stop()
        win.paths[0] = source
        win.generations[0] = generation(source)
        win.plans[0] = inspect_plan(source)
        win.paths[1] = other
        win.generations[1] = generation(other)
        win._prepare_layer_base()
        win.paths[1] = None
        win.pending_layers.add(0)
        win._prepare_layer_base()
        assert not calls
        win.pending_layers.clear()
        win._prepare_layer_base()
        assert calls == [("frames", 0)]
    finally:
        win.close()


def test_pick_session_isolates_pages_and_generations(tmp_path):
    from plancheck.gui.picking import PickSession, pick_element

    path = tmp_path / "session.pdf"
    document(path)
    session = PickSession()
    try:
        for index in (0, 0, 1, 0):
            expected = pick_element(path, index, (.1, .7), .6)
            assert pick_element(path, index, (.1, .7), .6, session=session) == expected
            current = session.page
            pick_element(path, index, (.3, .7), .6, session=session)
            assert session.page is current
        # A separate path must evict the previous live page even at equal size.
        other = tmp_path / "second.pdf"
        other.write_bytes(path.read_bytes())
        pick_element(other, 0, (.1, .7), .6, session=session)
        assert session.page is not current
        assert not current.raw
    finally:
        session.close()
    assert session.page is None


def test_hatch_miss_does_not_prejudge_another_point(monkeypatch):
    from types import SimpleNamespace
    from plancheck.gui import hatch_picking as hp
    from plancheck.model import Affine

    seed = SimpleNamespace(style=SimpleNamespace(fill_rule=None, dash_array=()),
                           object_path=(1,), layer_name=None, bounds=(0, 0, 5, 5))
    index = hp.HatchIndex(None, Affine(), {}, set())
    index.paths = {(1,): seed}
    calls = []
    monkeypatch.setattr(hp, "_straight_ink", lambda *_: [1])
    monkeypatch.setattr(hp, "_distance", lambda *_: 0)
    monkeypatch.setattr(hp, "_regions", lambda *args: calls.append(args[-1].x) or [])
    for x in (1, 2, 1):
        assert not index.pick((1,), (x, x), .1)
    assert calls == [1, 2]


def test_continuation_reuses_only_exact_raw_strokes(tmp_path, monkeypatch):
    from plancheck.gui import picking
    from plancheck.normalize import StrokeCache

    cache = StrokeCache(limit=1)
    monkeypatch.setattr(picking, "_strokes", cache)
    for n, y in enumerate((30, 30, 40)):
        path = tmp_path / f"stroke-{n}.pdf"
        with pikepdf.new() as pdf:
            page = pdf.add_blank_page(page_size=(100, 100))
            page.Contents = pdf.make_stream(f"5 {y} m 90 {y} l S 5 80 m 90 80 l S".encode())
            pdf.save(path)
        state = picking._selection_page(path, 0)
        state.prepare_claims()
        assert state.stages is not None
        result = state.complete()
        assert state.stages is None and state.complete() is result
        assert len(cache.entries) == 1
        assert picking.pick_element(path, 0, (.5, 1-y/100), .1)[0] == (0,)
    assert (cache.hits, cache.misses) == (1, 2)


def test_long_text_keeps_unicode_buffer_fallback(tmp_path):
    from plancheck.extract import analyze_pdf

    with pikepdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(2000, 100))
        page.Resources = pikepdf.Dictionary(Font=pikepdf.Dictionary(F=pikepdf.Dictionary(
            Type=pikepdf.Name.Font, Subtype=pikepdf.Name.Type1, BaseFont=pikepdf.Name.Courier)))
        page.Contents = pdf.make_stream(b"BT /F 6 Tf 10 30 Td (" + b"AB" * 170 + b") Tj ET")
        path = tmp_path / "long.pdf"
        pdf.save(path)
    assert analyze_pdf(path).pages[0].elements[0].text == "AB" * 170


def test_suspended_extraction_handoff_and_resume(tmp_path, monkeypatch):
    from plancheck import extract, normalize
    from plancheck.gui import picking

    path = tmp_path / "blocks.pdf"
    with pikepdf.Pdf.new() as pdf:
        page = pdf.add_blank_page(page_size=(220, 220))
        page.Contents = pdf.make_stream(b"".join(
            f"0 {n} m 180 {n} l S\n".encode() for n in range(1, 200)))
        pdf.save(path)
    original = extract.analyze_pdf(path)
    ticks = iter(range(10000))
    monkeypatch.setattr(extract, "monotonic", lambda: next(ticks))
    monkeypatch.setattr(normalize, "monotonic", lambda: next(ticks))
    monkeypatch.setattr(extract, "_worker_index", {})
    try:
        assert picking.extract_slice(path, 0) is None
        assert picking._scans
        state = picking._selection_page(path, 0)
        assert not picking._scans
        assert state.pending[0] == original.pages[0]
        assert state.prepare_claims(pause=True) == "normalizing"
        assert not state.settled
        state.prepare_claims()
        assert state.partial is None
        assert state.complete() is state.complete()
        assert picking.extract_slice(path, 0) is state
    finally:
        picking._group_selections.cache_clear()


def test_indexed_layer_visibility_matches_uncached(tmp_path, monkeypatch):
    from plancheck import extract

    path = tmp_path / "layers.pdf"
    document(path)
    reference = extract.analyze_pdf(path, page_index=0)
    monkeypatch.setattr(extract, "_worker_index", {})
    for _ in range(2):
        assert extract.analyze_pdf(path, page_index=0) == reference
    assert len(extract._worker_index) == 1


def test_selection_batch_yields_on_click():
    from threading import Event
    from types import SimpleNamespace

    interrupt = Event()
    calls = []

    def step(op, *key):
        calls.append((op, key))
        if len(calls) == 2:
            interrupt.set()
        return "more"

    host = SimpleNamespace(_selection_work=step)
    assert Window._selection_batch(host, "slice", ("pdf", 0), interrupt) == "more"
    assert calls == [("slice", ("pdf", 0))] * 2


def test_stroke_boundaries_ignore_operator_suffixes():
    from plancheck.preview_strokes import _STROKE, _REGULAR

    data = b"gs /AS BTs S s SC"
    assert [m.start() for m in _STROKE.finditer(data)
            if not m.start() or not _REGULAR.match(data, m.start() - 1)] == [11, 13]
