"""Run using the packaged runtime on Windows to verify GUI and Vektor-PDF export."""

from importlib.metadata import version
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import monotonic

from PySide6.QtCore import QSettings
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
import pypdfium2

from plancheck.extract import _pdfium_lock
from plancheck.gui.app import Window


def wait(predicate, window):
    deadline = monotonic() + 25
    while not predicate():
        if window.dialogs:
            raise RuntimeError(next(iter(window.dialogs)).informativeText())
        if monotonic() > deadline:
            raise TimeoutError(f"PlanCheck: {window.status.text()}")
        QApplication.processEvents()
        QTest.qWait(10)


def main(directory):
    title = f"PlanCheck {version('plancheck')}"
    source = directory / "Beispiele"
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        app = QApplication([])
        app.setStyle("Fusion")
        settings = QSettings(str(root / "qa.ini"), QSettings.Format.IniFormat)
        window = Window(settings)
        assert window.windowTitle() == title
        assert not window.windowIcon().isNull()
        window.show()
        try:
            for index, revision in enumerate(("alt", "neu")):
                window.set_file(index, source / f"Plan-{revision}.pdf")
            wait(lambda: window.compare_button.isEnabled() and all(view.canvas.image is not None for view in window.previews), window)
            window.start_comparison()
            wait(lambda: window.result.canvas.image is not None, window)
            assert window.report.marked_changes == 1 and window.report.uncertain_changes == 0

            output = root / "Ergebnis.pdf"
            window.save_to(output)
            wait(lambda: output.is_file() and not window.saving, window)
            with _pdfium_lock, pypdfium2.PdfDocument(output) as document:
                page = document[0]
                try:
                    bitmap = page.render(scale=2)
                    try:
                        colors = bitmap.to_pil().convert("RGB").getcolors(1_000_000)
                        palette = {color for _, color in colors}
                        assert {(230, 0, 0), (255, 192, 0)} <= palette
                    finally:
                        bitmap.close()
                finally:
                    page.close()
            print(f"{title}: {app.platformName()} GUI, Vorschauen, Vergleich und Vektor-PDF OK")
        finally:
            for dialog in list(window.dialogs):
                dialog.close()
            window.close()
            QTest.qWait(100)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
