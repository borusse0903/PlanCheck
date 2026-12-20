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
