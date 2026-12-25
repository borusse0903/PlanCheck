"""Gespeicherte Vergleichs- und Ausgabeeinstellungen."""

from dataclasses import replace

from PySide6.QtCore import QPoint, QSettings, QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QColorDialog, QDialog, QDialogButtonBox, QFormLayout,
    QGridLayout, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from ..normalize import KINDS
from ..pdf_export import DEFAULT_NEW_COLOR, DEFAULT_OLD_COLOR
from . import theme
from .backend import DEFAULT_MARK_COLOR, Preferences
from .widgets import Check, Dropdown

TYPE_NAMES = {
    "line": "Linien", "curve": "Kurven", "hatch": "Schraffuren", "text": "Texte",
    "axis": "Achsen", "dimension": "Bemaßungen", "image": "Bilder", "area": "Flächen",
}
PLAN_MODES = (("Schwarz", "black"), ("Grau", "gray"), ("Graustufen", "grayscale"), ("Originalfarben", "original"))
STANDARD_COLOR_ROWS = (
    ("#32333D", "#484A53", "#5F6168", "#76777E", "#8D8E93", "#A4A4A9", "#D1D2D4", "#E8E8E9"),
    ("#003366", "#004D99", "#0066CC", "#0080FF", "#3399FF", "#66B3FF", "#99CCFF", "#CCE6FF"),
    ("#660033", "#99004D", "#C00000", "#E60000", "#FF5050", "#FF8DA1", "#FFC5D3", "#FFE9FF"),
    ("#385724", "#548235", "#70AD47", "#00B050", "#92D050", "#A9D18E", "#C5E0B4", "#E2F0D9"),
    ("#993300", "#CC6600", "#FE5A1D", "#FE8116", "#FFA80F", "#FFC000", "#FFF600", "#FFFF99"),
    ("#7030A0", "#9900FF", "#9966FF", "#CC99FF", "#FF00FF", "#FF66FF", "#FF99FF", "#FFCCFF"),
    ("#336699", "#0099CC", "#33CCCC", "#66FFCC", "#33CC33", "#66FF66", "#99FF66", "#CCFF99"),
)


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
    hidden = types("filter/hidden")
    if not settings.value("filter/migratedHatchComparisonDefault", False, type=bool):
        excluded -= {"hatch"}
        hidden -= {"hatch"}
        if settings.contains("filter/excluded"):
            settings.setValue("filter/excluded", ",".join(sorted(excluded)))
            settings.setValue("filter/hidden", ",".join(sorted(hidden)))
        settings.setValue("filter/migratedHatchComparisonDefault", True)
        settings.sync()
    if not settings.value("filter/dimensionConfigured", False, type=bool):
        excluded |= {"dimension"}
    if not settings.value("filter/axisConfigured", False, type=bool):
        excluded |= {"axis"}
        hidden -= {"axis"}
    mark = QColor(str(settings.value("colors/mark", DEFAULT_MARK_COLOR)))
    prefs = Preferences(
        excluded=excluded, hidden=hidden & excluded,
        plan_mode=str(settings.value("colors/mode", "original")),
        new_color=str(settings.value("colors/new", DEFAULT_NEW_COLOR)),
        old_color=old_color,
        mark_color=mark.name().upper() if mark.isValid() else DEFAULT_MARK_COLOR,
    )
    try:
        prefs.export()
    except ValueError:
        return replace(prefs, plan_mode="original", new_color=DEFAULT_NEW_COLOR, old_color=DEFAULT_OLD_COLOR)
    return prefs


def store_preferences(settings: QSettings, prefs):
    settings.setValue("filter/migratedHatchComparisonDefault", True)
    settings.setValue("filter/dimensionConfigured", True)
    settings.setValue("filter/axisConfigured", True)
    settings.setValue("filter/excluded", ",".join(sorted(prefs.excluded)))
    settings.setValue("filter/hidden", ",".join(sorted(prefs.hidden)))
    settings.setValue("colors/mode", prefs.plan_mode)
    settings.setValue("colors/new", prefs.new_color)
    settings.setValue("colors/old", prefs.old_color)
    settings.setValue("colors/mark", prefs.mark_color)
    settings.sync()


class SettingsDialog(QDialog):
    def __init__(self, prefs, parent):
        super().__init__(parent)
        self.setObjectName("settingsDialog")
        self.setWindowTitle("PlanCheck 0.18 – Einstellungen")
        self.setMinimumWidth(470)
        self.colors = {"new_color": prefs.new_color, "old_color": prefs.old_color, "mark_color": prefs.mark_color}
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
        for key, label in (("new_color", "Neue Elemente"), ("old_color", "Entfernte Elemente"),
                           ("mark_color", "Markierte Elemente")):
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
        for index, kind in enumerate(TYPE_NAMES, start=1):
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
        # Qt numbers the six rows of its standard palette column by column.
        native_rows = 6
        for row, colors in enumerate(STANDARD_COLOR_ROWS[:native_rows]):
            for column, value in enumerate(colors):
                QColorDialog.setStandardColor(column * native_rows + row, QColor(value))
        dialog = QColorDialog(QColor(self.colors[key]), self)
        dialog.setObjectName("changeColorDialog")
        dialog.setWindowTitle("Markierungsfarbe auswählen" if key == "mark_color" else "Änderungsfarbe auswählen")
        dialog.setOption(QColorDialog.ColorDialogOption.DontUseNativeDialog)
        buttons = dialog.findChild(QDialogButtonBox)
        if buttons is not None:
            buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Abbrechen")
        channel_labels = {
            "Hue:": "&Farbton:", "Sat:": "&Sättigung:", "Val:": "&Helligkeit:",
            "Red:": "&Rot:", "Green:": "&Grün:", "Blue:": "&Blau:",
        }
        color_panel = None
        for label in dialog.findChildren(QLabel):
            source = label.text().replace("&", "")
            text = channel_labels.get(source)
            if text is not None:
                label.setText(text)
                field = label.buddy()
                if field is not None:
                    field.setFixedWidth(47)
            if source == "Basic colors":
                label.setText("&Standardfarben")
                if label.buddy() is not None:
                    self._add_palette_row(dialog, label.buddy(), STANDARD_COLOR_ROWS[native_rows])
            elif source == "Custom colors":
                label.setText("&Eigene Farben")
            elif source == "HTML:" and label.buddy() is not None:
                panel = label.parentWidget()
                grid = panel.layout()
                if isinstance(grid, QGridLayout):
                    color_panel = panel
                    grid.setHorizontalSpacing(5)
                    grid.setVerticalSpacing(5)
                    label.buddy().setMaximumWidth(113)
                    preview = grid.itemAtPosition(0, 0)
                    if preview is not None and preview.widget() is not None:
                        preview.widget().setFixedWidth(53)
        for action in dialog.findChildren(QPushButton):
            source = action.text().replace("&", "")
            if source == "Add to Custom Colors":
                action.setText("Eigene Farbe &hinzufügen")
                inset = QWidget(dialog)
                if dialog.layout().replaceWidget(action, inset) is not None:
                    row = QHBoxLayout(inset)
                    # Qt leaves a three-pixel gutter at each edge of the palette.
                    row.setContentsMargins(3, 0, 3, 0)
                    row.addWidget(action)
                else:
                    inset.deleteLater()
            elif source == "Pick Screen Color":
                self._place_eyedropper(dialog, action)
        if color_panel is not None:
            self._align_color_picker(dialog, color_panel)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            color = dialog.selectedColor()
            self.colors[key] = color.name().upper()
            self._set_color(button, self.colors[key])
        dialog.deleteLater()

    @staticmethod
    def _add_palette_row(dialog, palette, colors):
        top = dialog.layout().itemAt(0).layout()
        column = top.itemAt(0).layout() if top is not None else None
        if not isinstance(column, QVBoxLayout) or column.indexOf(palette) < 0:
            return
        row = QWidget(dialog)
        layout = QHBoxLayout(row)
        layout.setContentsMargins(3, 0, 3, 3)
        layout.setSpacing(6)
        for value in colors:
            swatch = QPushButton(row, objectName=f"standardColor{value[1:]}")
            swatch.setFixedSize(22, 18)
            swatch.setAutoDefault(False)
            swatch.setAccessibleName(value)
            swatch.setToolTip(value)
            swatch.setStyleSheet(f"background:{value}; border:1px solid #aaa; border-radius:0; padding:0;")
            swatch.clicked.connect(lambda checked=False, color=QColor(value): dialog.setCurrentColor(color))
            layout.addWidget(swatch)
        column.insertWidget(column.indexOf(palette) + 1, row, 0, Qt.AlignmentFlag.AlignLeft)

    @staticmethod
    def _align_color_picker(dialog, panel):
        # The desktop color dialog puts the picker above the color fields.
        root = dialog.layout()
        top = root.itemAt(0).layout() if root and root.count() else None
        right = top.itemAt(top.count() - 1).layout() if top and top.count() else None
        if right is not None and right.indexOf(panel) > 0:
            picker = right.itemAt(0).layout()
            if picker is not None:
                margins = picker.contentsMargins()
                margins.setTop(0)
                picker.setContentsMargins(margins)
                swatch = dialog.findChild(QPushButton, "standardColor336699")
                spectrum_column = picker.itemAt(0).layout()
                if swatch is not None and spectrum_column is not None and spectrum_column.count() > 1:
                    spectrum = spectrum_column.itemAt(1).widget()
                    if spectrum is not None:
                        root.activate()
                        bottom = swatch.mapTo(dialog, QPoint(0, swatch.height())).y()
                        target = bottom - spectrum.mapTo(dialog, QPoint()).y()
                        if 0 < target < spectrum.height():
                            margins.setBottom(margins.bottom() + spectrum.height() - target)
                            spectrum.setFixedHeight(target)
                            picker.setContentsMargins(margins)

    @staticmethod
    def _place_eyedropper(dialog, button):
        box = dialog.findChild(QDialogButtonBox)
        layout = dialog.layout()
        if box is None or not isinstance(layout, QVBoxLayout):
            return
        index = layout.indexOf(box)
        if index < 0:
            return
        layout.removeWidget(box)
        button.setObjectName("pickScreenColorIcon")
        button.setText("")
        button.setIcon(theme.icon("eyedropper", size=20))
        button.setIconSize(QSize(20, 20))
        button.setToolTip("Bildschirmfarbe aufnehmen")
        button.setAccessibleName("Bildschirmfarbe aufnehmen")
        button.setFixedSize(32, box.button(QDialogButtonBox.StandardButton.Ok).sizeHint().height())
        row = QHBoxLayout()
        row.addSpacing(3)
        row.addWidget(button, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addStretch()
        row.addWidget(box, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.insertLayout(index, row)

    def preferences(self):
        return Preferences(
            excluded=frozenset(kind for kind, (compare, _) in self.types.items() if not compare.isChecked()),
            hidden=frozenset(kind for kind, (compare, keep) in self.types.items()
                             if not compare.isChecked() and not keep.isChecked()),
            plan_mode=self.mode.currentData(), **self.colors,
        )
