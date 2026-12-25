"""Run with the extracted Windows runtime, only synthetic inputs."""
from pathlib import Path
import sys
import tempfile

import pikepdf
import plancheck
from PySide6.QtCore import QSettings, QPointF
from PySide6.QtWidgets import QApplication
from plancheck.gui.app import Window
from plancheck.native_check import main
from plancheck.gui.process_lane import Worker
from time import monotonic, sleep


def wait(fn):
    stop = monotonic() + 40
    while not fn():
        QApplication.processEvents()
        sleep(.01)
        assert monotonic() < stop, "state timeout"


root = Path(sys.argv[1]).resolve()
assert Path(plancheck.__file__).resolve().is_relative_to(root)
assert main() == 0
app = QApplication([])
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "Prüfung mit Leerzeichen.pdf"
    with pikepdf.new() as pdf:
        group = pdf.make_indirect(pikepdf.Dictionary(Type=pikepdf.Name.OCG, Name="Layer"))
        pdf.Root.OCProperties = pikepdf.Dictionary(OCGs=[group], D=pikepdf.Dictionary(Order=[group]))
        page = pdf.add_blank_page(page_size=(300, 300))
        page.Resources = pikepdf.Dictionary(Properties=pikepdf.Dictionary(A=group))
        page.Contents = pdf.make_stream(b"/OC /A BDC 2 w 50 150 m 250 150 l S EMC")
        pdf.save(path)
    w = Window(QSettings(str(path.with_suffix(".ini")), QSettings.Format.IniFormat))
    w.show()
    c = w.previews[0].canvas
    try:
        for i in range(3):
            w.set_file(0, path)
            wait(lambda: w.plans[0] and c.is_sharp())
            c.set_view(2, QPointF(.5, .5))
            wait(c.is_sharp)
            assert w.analysis.worker.call("pick", path, 0, [.5, .5], .6)
            layer = next(l for l in w.plans[0].layers if l.visible)
            for visible in (False, True):
                rev = c.document_revision
                w._set_layer_previews([(0, layer)], visible)
                wait(lambda: not w.pending_layers and c.document_revision > rev and c.is_sharp())
            w._new_comparison()
            wait(lambda: not w.jobs.busy)
    finally:
        w.close()
        wait(lambda: not w.isVisible() and not w.jobs.busy)
    path.rename(path.with_suffix(".done"))
print("Native, pick, zoom, layers, reset, reopen and rename OK")
