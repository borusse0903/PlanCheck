"""Gespeicherte Vergleichs- und Ausgabeeinstellungen."""

from dataclasses import replace

from PySide6.QtCore import QSettings, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QColorDialog, QDialog, QDialogButtonBox, QFormLayout,
    QGridLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from ..normalize import KINDS
from ..pdf_export import DEFAULT_NEW_COLOR, DEFAULT_OLD_COLOR
from .backend import Preferences
from .widgets import Check, Dropdown

TYPE_NAMES = {"line": "Linien", "curve": "Kurven", "area": "Flächen", "text": "Texte", "image": "Bilder", "hatch": "Schraffuren", "dimension": "Bemaßungen"}
PLAN_MODES = (("Originalfarben", "original"), ("Schwarz", "black"), ("Grau", "gray"), ("Graustufen", "grayscale"))


def load_preferences(settings: QSettings):
    def types(key):
        return frozenset(str(settings.value(key, "")).split(",")) & frozenset(KINDS)

    old_color = str(settings.value("colors/old", DEFAULT_OLD_COLOR))
    if not settings.value("colors/migratedYellowDefault", False, type=bool):
        if old_color.upper() == "#B69200":
            old_color = DEFAULT_OLD_COLOR
            settings.setValue("colors/old", old_color)
        settings.setValue("colors/migratedYellowDefault", True)
        settings.sync()

    excluded = types("filter/excluded") if settings.contains("filter/excluded") else Preferences().excluded
    if not settings.value("filter/hatchConfigured", False, type=bool):
        excluded |= {"hatch"}
    if not settings.value("filter/dimensionConfigured", False, type=bool):
        excluded |= {"dimension"}
    prefs = Preferences(
        excluded=excluded, hidden=types("filter/hidden") & excluded,
        plan_mode=str(settings.value("colors/mode", "original")),
        new_color=str(settings.value("colors/new", DEFAULT_NEW_COLOR)),
        old_color=old_color,
    )
    try:
        prefs.export()
    except ValueError:
        return replace(prefs, plan_mode="original", new_color=DEFAULT_NEW_COLOR, old_color=DEFAULT_OLD_COLOR)
    return prefs


def store_preferences(settings: QSettings, prefs):
    settings.setValue("filter/hatchConfigured", True)
    settings.setValue("filter/dimensionConfigured", True)
    settings.setValue("filter/excluded", ",".join(sorted(prefs.excluded)))
    settings.setValue("filter/hidden", ",".join(sorted(prefs.hidden)))
    settings.setValue("colors/mode", prefs.plan_mode)
    settings.setValue("colors/new", prefs.new_color)
    settings.setValue("colors/old", prefs.old_color)
    settings.sync()


class SettingsDialog(QDialog):
    def __init__(self, prefs, parent):
        super().__init__(parent)
        self.setObjectName("settingsDialog")
        self.setWindowTitle("PlanCheck 0.5 – Einstellungen")
        self.setMinimumWidth(470)
        self.colors = {"new_color": prefs.new_color, "old_color": prefs.old_color}
        self.types = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 19, 22, 18)
        layout.setSpacing(14)
        heading = QLabel("Einstellungen")
        heading.setProperty("caption", True)
        layout.addWidget(heading)
        form = QFormLayout()
        form.setVerticalSpacing(8)
        layout.addLayout(form)
        self.mode = Dropdown(objectName="planColors")
        for name, value in PLAN_MODES:
            self.mode.addItem(name, value)
        self.mode.setCurrentIndex(self.mode.findData(prefs.plan_mode))
        form.addRow("Planfarben", self.mode)
        for key, label in (("new_color", "Neue Darstellung"), ("old_color", "Alte Darstellung")):
            pick = QPushButton(objectName=key)
            pick.clicked.connect(lambda checked=False, k=key, b=pick: self._choose(k, b))
            self._set_color(pick, self.colors[key])
            form.addRow(label, pick)
        line = QWidget()
        line.setFixedHeight(1)
        line.setStyleSheet("background:#b9c2cc")
        layout.addWidget(line)
        filters = QGridLayout()
        filters.setHorizontalSpacing(18)
        filters.setVerticalSpacing(9)
        layout.addLayout(filters)
        filters.addWidget(QLabel("Elementtyp"), 0, 0)
        filters.addWidget(QLabel("Vergleichen"), 0, 1)
        filters.addWidget(QLabel("In Ausgabe behalten"), 0, 2)
        for index, kind in enumerate(KINDS, start=1):
            compare = Check(objectName=f"compare_{kind}")
            compare.setAccessibleName(f"{TYPE_NAMES[kind]} vergleichen")
            keep = Check(objectName=f"keep_{kind}")
            keep.setAccessibleName(f"{TYPE_NAMES[kind]} in Ausgabe behalten")
            compare.setChecked(kind not in prefs.excluded)
            keep.setChecked(kind not in prefs.hidden)
            keep.setEnabled(not compare.isChecked())
            compare.toggled.connect(lambda checked, box=keep: self._allow_filter(checked, box))
            self.types[kind] = compare, keep
            filters.addWidget(QLabel(TYPE_NAMES[kind]), index, 0)
            filters.addWidget(compare, index, 1, Qt.AlignmentFlag.AlignHCenter)
            filters.addWidget(keep, index, 2, Qt.AlignmentFlag.AlignHCenter)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Übernehmen")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Abbrechen")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    @staticmethod
    def _allow_filter(checked, box):
        box.setEnabled(not checked)
        if checked:
            box.setChecked(True)

    @staticmethod
    def _set_color(button, value):
        color = QColor(value)
        ink = "white" if color.lightness() < 128 else "black"
        button.setText(value.upper())
        button.setStyleSheet(f"background:{value}; color:{ink}; min-height:23px;")

    def _choose(self, key, button):
        color = QColorDialog.getColor(QColor(self.colors[key]), self, "Änderungsfarbe auswählen")
        if color.isValid():
            self.colors[key] = color.name().upper()
            self._set_color(button, self.colors[key])

    def preferences(self):
        return Preferences(
            excluded=frozenset(kind for kind, (compare, _) in self.types.items() if not compare.isChecked()),
            hidden=frozenset(kind for kind, (compare, keep) in self.types.items()
                             if not compare.isChecked() and not keep.isChecked()),
            plan_mode=self.mode.currentData(), **self.colors,
        )
