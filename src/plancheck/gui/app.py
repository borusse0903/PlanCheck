"""Anwendung und Steuerung der beiden PlanCheck-Ansichten."""

from collections import OrderedDict
from dataclasses import replace
from functools import partial
from pathlib import Path
from threading import Event
import sys
from tempfile import TemporaryDirectory

from shapely import from_wkt
from PySide6.QtCore import QAbstractAnimation, QCollator, QEasingCurve, QEvent, QObject, QLocale, QPoint, QSettings, QSize, Qt, QTimer, Signal, QVariantAnimation
from PySide6.QtGui import QKeySequence, QRegion, QShortcut
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QDialog, QFileDialog,
    QFrame, QHBoxLayout, QLabel, QMainWindow, QMenu, QMessageBox, QToolButton,
    QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
)

from . import theme
from .frame_hint import hint as frame_hint
from .backend import LayerSelection, TileSession, build_result, page_sizes, render_overview, save_result
from ..pdf_layer_highlight import HIGHLIGHT_RED
from ..extract import UNRESOLVED_LAYER_VISIBILITY
from .frame_base import generation
from .process_lane import Lane
from . import picking
from .jobs import Jobs
from .picking import FrameSelection, pick_element, prepare_selection
from .preview import Preview
from .resize_edges import handle_windows_resize, make_resize_edges, position_resize_edges
from .settings import SettingsDialog, load_preferences, store_preferences
from .widgets import Check, Dropdown, FileField, HoverButton, Sidebar, StartButton, Switch, TitleBar, divider, shadow, swatch, tag
from .window_shadow import apply_window_shadow

TITLES = ("Plan A (Referenz)", "Plan B (Vergleich)")
RESULT_SIDE_MARGIN = 13
SIDEBAR_WIDTH = 440
CHANGE_LABELS = {
    "moved": "verschoben",
    "geometry_changed": "Geometrie",
    "properties_changed": "Eigenschaften",
}


class _StartMenu(QMenu):
    start_button_pressed = Signal()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._awaiting_input = True
        self.aboutToShow.connect(self._reset_selection)
        self.hovered.connect(self._check_selection)

    def _reset_selection(self):
        self._awaiting_input = True
        self.setActiveAction(None)
        self.update()

    def _check_selection(self, action):
        # Qt can activate an item after popup() while the window slides.
        if self._awaiting_input:
            self.setActiveAction(None)

    def _visible_item(self, event):
        pos = self.mapFromGlobal(event.globalPosition().toPoint())
        mask = self.mask()
        return (mask.isEmpty() or mask.contains(pos)) and self.actionAt(pos) is not None

    def mouseMoveEvent(self, event):
        if self._visible_item(event):
            self._awaiting_input = False
        elif self._awaiting_input:
            return
        super().mouseMoveEvent(event)

    def keyPressEvent(self, event):
        self._awaiting_input = False
        super().keyPressEvent(event)

    def _over_start_button(self, event):
        button = self.parentWidget()
        return (event.button() == Qt.MouseButton.LeftButton
                and button.rect().contains(button.mapFromGlobal(event.globalPosition().toPoint())))

    def mousePressEvent(self, event):
        # A visible Qt popup receives the mouse press outside its own window.
        if self._over_start_button(event):
            self.start_button_pressed.emit()
            event.accept()
            return
        if self._visible_item(event):
            self._awaiting_input = False
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if self._over_start_button(event):
            event.accept()
            return
        super().mouseReleaseEvent(event)


class _TooltipFilter(QObject):
    """Suppress hover popups while retaining descriptions for accessibility."""

    def eventFilter(self, watched, event):
        return event.type() == QEvent.Type.ToolTip


class Window(QMainWindow):
    _interactive_resize = False

    def nativeEvent(self, event_type, message):
        if sys.platform == "win32" and event_type == b"windows_generic_MSG":
            handle_windows_resize(self, message)
        return super().nativeEvent(event_type, message)

    def __init__(self, settings=None):
        super().__init__()
        app = QApplication.instance()
        if app.findChild(_TooltipFilter) is None:
            app.installEventFilter(_TooltipFilter(app))
        self.setWindowTitle("PlanCheck 0.17")
        self.setWindowIcon(theme.application_icon())
        self.setWindowFlags(Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint)
        self.setMinimumSize(820, 525)
        self.settings = settings if settings is not None else QSettings("PlanCheck", "PlanCheck")
        self.prefs = load_preferences(self.settings)
        self.jobs = Jobs(self)
        self.workspace = TemporaryDirectory(prefix="plancheck-")
        self.documents = Lane(self.jobs)
        self.analysis = Lane(self.jobs)
        self.generations = [None, None]
        self.pending_layers = set()
        self.layer_abort = [Event(), Event()]
        self.layer_hits = 0
        self.layer_fallbacks = 0
        self.layer_cache = OrderedDict()
        self.source_overviews = [None, None]
        self.retired = set()
        self.jobs.drained.connect(self._collect_previews)
        self.paths = [None, None]
        self.plans = [None, None]
        self.layer_visibility = [{}, {}]
        # Each removed layer retains its own visibility from before removal.
        self.layer_removed = [{}, {}]
        self.layer_excluded = set()
        self.highlighted_layers = set()
        self.element_selection = None
        self.pick_revision = 0
        # GUI-owned completed results never wait behind speculative native work.
        self._confirmed = [OrderedDict(), OrderedDict()]
        self._repeat_count = 0
        self.selection_preparing = {}
        self.selection_preloaded = [None, None]
        self.initial_layer_previews = [False, False]
        self.plan_preload_timer = QTimer(self, interval=1500, singleShot=True)
        self.plan_preload_timer.timeout.connect(self._preload_idle_plans)
        self.layer_preview_revision = [0, 0]
        self.layer_preview_sequence = 0
        self.path_revisions = [0, 0]
        self.report = None
        self.result_file = None
        self.result_sizes = ()
        self.run_id = 0
        self.comparing = self.saving = False
        self.variant_running = False
        self.variants = {}
        self.mark_items = []
        self.active_change = 1
        self.closing = False
        self.dialogs = set()
        self.window_shortcuts = []

        self.shell = QWidget(objectName="shell")
        self.setCentralWidget(self.shell)
        self.setStyleSheet(theme.STYLESHEET)
        root = QVBoxLayout(self.shell)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(TitleBar(self))
        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        self.stack.addWidget(self._input_view())
        self.stack.addWidget(self._result_view())
        root.addWidget(self._footer())
        self.shell.ensurePolished()
        self.setMinimumWidth(max(self.minimumWidth(), self.stack.minimumSizeHint().width()))
        self.resize_edges = make_resize_edges(self)
        self.variant_timer = QTimer(self, interval=120, singleShot=True)
        self.variant_timer.timeout.connect(self._preview_variant)
        self.setAcceptDrops(True)
        for key, callback in (
            ("Ctrl+O", partial(self.choose_file, 0)), ("Ctrl+Shift+O", partial(self.choose_file, 1)),
            ("Ctrl+Return", self.start_comparison), ("Ctrl+S", self.choose_result),
            ("Ctrl+0", self.fit), ("Ctrl+,", self.configure),
        ):
            shortcut = QShortcut(QKeySequence(key), self)
            shortcut.activated.connect(callback)
            self.window_shortcuts.append(shortcut)
        screen = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1440, screen.width() - 24), min(808, screen.height() - 30))
        geometry = self.settings.value("window/geometry")
        if geometry:
            self.restoreGeometry(geometry)
        self.sync.setChecked(self.settings.value("view/sync", True, type=bool))
        self.display.setCurrentIndex(max(0, min(2, self.settings.value("view/display", 0, type=int))))
        self._update_layer_rows()
        self._update_actions()

    def _input_view(self):
        page = QWidget(objectName="inputView")
        column = QVBoxLayout(page)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        top = self.filebar = QWidget(objectName="filebar")
        top.setFixedHeight(126)
        row = QHBoxLayout(top)
        row.setContentsMargins(8, 13, 8, 16)
        row.setSpacing(12)
        self.fields = [FileField(title, name) for title, name in zip(TITLES, ("openA", "openB"))]
        for index, field in enumerate(self.fields):
            field.browse.connect(partial(self.choose_file, index))

        swap = self.swap_button = theme.button("swap", role="plain", size=31, tip="Plan A und Plan B tauschen")
        swap.setObjectName("swapPlans")
        swap.setFixedSize(34, theme.PDF_FIELD_HEIGHT)
        swap.clicked.connect(self.swap)

        # Match the preview columns while keeping the arrow in the same layout pass.
        inset = 20
        uploads = QHBoxLayout()
        uploads.setContentsMargins(inset, 0, inset, 0)
        uploads.setSpacing((2 * inset + row.spacing() - swap.width()) // 2)
        uploads.addWidget(self.fields[0], 1)
        uploads.addWidget(swap, 0, Qt.AlignmentFlag.AlignBottom)
        uploads.addWidget(self.fields[1], 1)
        row.addLayout(uploads, 1)
        action_area = QWidget()
        action_area.setFixedWidth(SIDEBAR_WIDTH)
        actions = QHBoxLayout(action_area)
        actions.setContentsMargins(0, 0, 0, 0)
        self.compare_button = shadow(theme.button("play", "\u00a0Vergleichen", role="red", color=theme.WHITE, size=26))
        self.compare_button.setObjectName("compareButton")
        self.compare_button.setAccessibleName("Vergleichen")
        self.compare_button.setFixedHeight(theme.PDF_FIELD_HEIGHT)
        self.compare_button.clicked.connect(self.start_comparison)
        actions.addWidget(self.compare_button, 0, Qt.AlignmentFlag.AlignBottom)
        actions.addStretch(1)
        row.addWidget(action_area)
        column.addWidget(top)
        body = QHBoxLayout()
        body.setContentsMargins(8, 16, 8, 19)
        body.setSpacing(12)
        preview_area = QWidget()
        preview_row = QHBoxLayout(preview_area)
        preview_row.setContentsMargins(0, 0, 0, 0)
        preview_row.setSpacing(body.spacing())
        body.addWidget(preview_area, 1)
        self.previews = [shadow(Preview(self.jobs, title)) for title in TITLES]
        for index, preview in enumerate(self.previews):
            preview.canvas.mark_color = self.prefs.mark_color
            preview.canvas.setObjectName(f"preview{'A' if index == 0 else 'B'}")
            preview.canvas.changed.connect(partial(self._sync_view, index))
            preview.canvas.changed.connect(self._clear_stale_element_selection)
            preview.canvas.changed.connect(self.plan_preload_timer.start)
            preview.canvas.picked.connect(partial(self._pick_plan_element, index))
            preview.canvas.failed.connect(self._preview_error)
            preview_row.addWidget(preview, 1)
        # Preserve the two-pane minimum when one preview is hidden.
        preview_area.setMinimumWidth(preview_row.minimumSize().width())
        self.layer_master_eye = theme.button("eye-off", role="plain", color=theme.LAYER_MASTER_RED)
        self.layer_master_eye.setObjectName("layerMasterEye")
        self.layer_master_eye.setFixedSize(28, 28)
        self.layer_master_eye.clicked.connect(self._toggle_all_layer_previews)
        self.layers = shadow(Sidebar("Layer", "layers", footer_control=self.layer_master_eye))
        self.frame_timer = QTimer(self, interval=600, singleShot=True)
        self.frame_timer.timeout.connect(self._prepare_layer_base)
        self.layers.installEventFilter(self)
        self.layers.setFixedWidth(SIDEBAR_WIDTH)
        body.addWidget(self.layers)
        column.addLayout(body, 1)
        return page

    def eventFilter(self, watched, event):
        if watched is getattr(self, "layers", None):
            if event.type() == QEvent.Type.Enter:
                self.frame_timer.start()
            elif event.type() in (QEvent.Type.Leave, QEvent.Type.Hide):
                self.frame_timer.stop()
        return super().eventFilter(watched, event)

    def _result_view(self):
        page = QWidget(objectName="resultView")
        body = QHBoxLayout(page)
        body.setContentsMargins(RESULT_SIDE_MARGIN, 59, RESULT_SIDE_MARGIN, 36)
        body.setSpacing(16)
        self.result = shadow(Preview(self.jobs, "Ergebnis – Zusammengeführter Plan"))
        self.result.canvas.setObjectName("resultPreview")
        self.result.canvas.failed.connect(self._preview_error)
        body.addWidget(self.result, 1)
        self.changes = shadow(Sidebar("Abweichungen (0)", "play", result=True))
        self.changes.setFixedWidth(SIDEBAR_WIDTH)
        body.addWidget(self.changes)
        return page

    def _start_button(self):
        button = StartButton()
        size = QSize(theme.START_BUTTON_SIZE, theme.START_BUTTON_SIZE)
        button.setFixedSize(size)
        button.setIconSize(size)
        button.setIcon(theme.application_icon())
        button.setAccessibleName("PlanCheck-Startmenü")
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        menu = _StartMenu(button, objectName="startMenu")
        menu.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        menu.setWindowFlag(Qt.WindowType.NoDropShadowWindowHint)
        menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        new = menu.addAction("Neuer Vergleich", self._new_comparison)
        settings = menu.addAction("Einstellungen", self.configure)
        menu.addAction("Über PlanCheck", self._about)
        menu.addAction("Beenden", self.close)

        reveal = QVariantAnimation(menu)
        reveal.setDuration(250)
        reveal.setEasingCurve(QEasingCurve.Type.OutCubic)
        anchor = QPoint()

        def move_menu(offset):
            menu.move(anchor + QPoint(0, offset))
            if offset:
                # The menu slides through a fixed opening above the footer.
                menu.setMask(QRegion(0, 0, menu.width(), menu.height() - offset))
            else:
                menu.clearMask()

        def toggle_menu():
            nonlocal anchor
            if menu.isVisible():
                reveal.setDirection(QAbstractAnimation.Direction.Backward)
                reveal.start()
                return
            reveal.stop()
            reveal.setDirection(QAbstractAnimation.Direction.Forward)
            new.setEnabled(not self.comparing and not self.saving)
            settings.setEnabled(not self.comparing and not self.saving)
            menu.setAttribute(Qt.WidgetAttribute.WA_NoMouseReplay)
            button.setDown(True)
            # Qt sizes both vertical menu margins from the top padding.
            height = menu.sizeHint().height() + theme.LAYER_RULE_HEIGHT
            menu.setMinimumHeight(height)
            top = self.height() - theme.FOOTER_HEIGHT - height + 1
            anchor = self.mapToGlobal(QPoint(8, top))
            offset = height - 1
            reveal.setStartValue(offset)
            reveal.setEndValue(0)
            menu.setMask(QRegion(0, 0, menu.sizeHint().width(), 1))
            menu.popup(anchor)
            move_menu(offset)
            reveal.start()

        def close_menu():
            reveal.stop()
            menu.clearMask()
            button.setDown(False)

        def finish_animation():
            if reveal.direction() == QAbstractAnimation.Direction.Backward:
                menu.hide()

        reveal.valueChanged.connect(move_menu)
        reveal.finished.connect(finish_animation)
        menu.start_button_pressed.connect(toggle_menu)
        button.clicked.connect(toggle_menu)
        menu.aboutToHide.connect(close_menu)
        return button

    def _new_comparison(self):
        if self.comparing or self.saving or self.closing:
            return
        self.back()
        self.pick_revision += 1
        self.element_selection = None
        self.layer_excluded.clear()
        self.highlighted_layers.clear()
        for index, preview in enumerate(self.previews):
            self.path_revisions[index] += 1
            self.layer_preview_revision[index] += 1
            self._invalidate_document(index)
            self.paths[index] = self.plans[index] = None
            self.initial_layer_previews[index] = False
            self.selection_preloaded[index] = None
            self.layer_visibility[index].clear()
            self.layer_removed[index].clear()
            self.fields[index].set_path(None)
            preview.canvas.set_document(None)
        self.documents.worker.stop()
        self.analysis.worker.stop()
        self.retired.update(entry[0] for entry in self.layer_cache.values())
        self.layer_cache.clear()
        if not self.jobs.busy:
            self._collect_previews()
        self.show_new.setChecked(True)
        self.show_old.setChecked(True)
        self.findChild(QToolButton, "mode_pointer").setChecked(True)
        self._update_layer_rows()
        self._update_actions()
        self._set_status()

    def _about(self):
        QMessageBox.about(self, "Über PlanCheck", "PlanCheck 0.17\nVergleich technischer Vektor-PDF-Pläne.")

    def _footer(self):
        bar = theme.FooterBar()
        bar.setFixedHeight(theme.FOOTER_HEIGHT)
        self.footer_bar = bar
        footer = QVBoxLayout(bar)
        footer.setContentsMargins(0, 0, 0, 0)
        footer.setSpacing(0)
        primary = QWidget()
        primary.setFixedHeight(theme.FOOTER_HEIGHT)
        footer.addWidget(primary)
        row = QHBoxLayout(primary)
        row.setContentsMargins(8, theme.FOOTER_DIVIDER_HEIGHT, 8, 0)
        row.setSpacing(10)
        row.addWidget(self._start_button(), 0, Qt.AlignmentFlag.AlignVCenter)
        self.footer_row = row
        self.section_gaps = []
        self._add_section_gap(row)
        group = QButtonGroup(self)
        group.setExclusive(True)
        for symbol, label in (("pointer", "Zeiger"), ("hand", "Plan verschieben")):
            button = shadow(theme.button(symbol, role="viewTool", size=25, tip=label, button_type=HoverButton))
            button.setObjectName(f"mode_{symbol}")
            button.setFixedSize(theme.FOOTER_TOOL_SIZE, theme.FOOTER_TOOL_SIZE)
            button.setCheckable(True)
            button.setChecked(symbol == "pointer")
            if symbol == "pointer":
                button.setIcon(theme.icon(symbol, theme.WHITE, 25))
                button.toggled.connect(
                    lambda checked, item=button: item.setIcon(
                        theme.icon("pointer", theme.WHITE if checked else theme.INK, 25)
                    )
                )
            if symbol == "hand":
                button.setIcon(theme.hand_tool_icon())
                button.toggled.connect(self._set_hand)
            group.addButton(button)
            row.addWidget(button)
        fit = shadow(theme.button("fit", size=24, tip="Ganzes Blatt anzeigen", button_type=HoverButton))
        fit.setObjectName("fitPlans")
        fit.setFixedSize(theme.FOOTER_TOOL_SIZE, theme.FOOTER_TOOL_SIZE)
        fit.clicked.connect(self.fit)
        row.addWidget(fit)
        self._add_section_gap(row)
        self.footer_divider = divider()
        row.addWidget(self.footer_divider)
        self._add_section_gap(row)

        self.display_controls = QWidget()
        view = QHBoxLayout(self.display_controls)
        view.setContentsMargins(0, 0, 0, 0)
        view.setSpacing(row.spacing())
        self.display_label = tag("Darstellung:", "toolbar")
        view.addWidget(self.display_label)
        self.display = Dropdown(open_upward=True, objectName="displayMode")
        self.display.setAccessibleName("Darstellung")
        self.display.addItems(("Nebeneinander", "Nur Plan A", "Nur Plan B"))
        self.display.setMinimumWidth(156)
        self.display.currentIndexChanged.connect(self._display_mode)
        view.addWidget(self.display)
        self._add_section_gap(view)
        self.sync_divider = divider()
        view.addWidget(self.sync_divider)
        self._add_section_gap(view)
        linked = QLabel(objectName="syncLink")
        linked.setPixmap(theme.icon("link", theme.WHITE, 25).pixmap(25, 25))
        view.addWidget(linked)
        self.sync_label = tag("Synchronisiert", "toolbar")
        view.addWidget(self.sync_label)
        self.sync = Switch("Zoom, Verschiebung und Blattwechsel synchronisieren")
        self.sync.setObjectName("syncPlans")
        self.sync.toggled.connect(self._set_sync)
        view.addWidget(self.sync)
        row.addWidget(self.display_controls)

        self.result_controls = QWidget()
        filters = QHBoxLayout(self.result_controls)
        filters.setContentsMargins(10, 0, 0, 0)
        filters.setSpacing(row.spacing())
        self.filter_label = tag("Änderungen anzeigen:", "toolbar")
        filters.addWidget(self.filter_label)
        result_button_height = 48
        options = QFrame(objectName="markFilters")
        options.setFixedHeight(result_button_height)
        options_row = QHBoxLayout(options)
        options_row.setContentsMargins(12, 8, 12, 8)
        self.show_new = Check(objectName="showNewChanges", checked=True)
        self.show_old = Check(objectName="showOldChanges", checked=True)
        self.new_swatch = swatch(self.prefs.new_color, 19)
        self.old_swatch = swatch(self.prefs.old_color, 19)
        self.new_count = tag("Hinzugekommen (0)", "strong")
        self.old_count = tag("Entfallen (0)", "strong")
        self.show_new.setAccessibleName("Neue Darstellungen anzeigen")
        self.show_old.setAccessibleName("Alte Darstellungen anzeigen")
        self.show_new.toggled.connect(self._change_visibility)
        self.show_old.toggled.connect(self._change_visibility)
        for checkbox, badge, label in (
            (self.show_new, self.new_swatch, self.new_count), (self.show_old, self.old_swatch, self.old_count),
        ):
            options_row.addWidget(checkbox)
            options_row.addWidget(badge)
            options_row.addWidget(label)
            options_row.addSpacing(7)
        filters.addWidget(options)
        self._add_section_gap(filters)
        filters.addWidget(divider())
        self._add_section_gap(filters)
        self.back_button = shadow(theme.button("arrow-left", "Vergleichsansicht", size=24))
        self.back_button.setObjectName("backToComparison")
        self.back_button.setMinimumHeight(result_button_height)
        self.back_button.clicked.connect(self.back)
        filters.addWidget(self.back_button)
        row.addWidget(self.result_controls)
        self.result_controls.hide()

        self.status = QLabel(objectName="status")
        self.status.setMinimumWidth(0)
        self.status.setMaximumWidth(200)
        self.status.setSizePolicy(QSizePolicy.Policy.Ignored,
                                  self.status.sizePolicy().verticalPolicy())
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        row.addWidget(self.status, 1)
        row.addStretch(1)
        self.save_button = shadow(theme.button("download", "Ergebnis (PDF)", size=24))
        self.save_button.setObjectName("saveResult")
        self.save_button.setMinimumHeight(result_button_height)
        self.save_button.setSizePolicy(QSizePolicy.Policy.Fixed, self.save_button.sizePolicy().verticalPolicy())
        self.save_button.clicked.connect(self.choose_result)
        row.addWidget(self.save_button)

        self.compact_result_footer = QWidget()
        self.compact_result_footer.setFixedHeight(60)
        self.compact_result_footer.hide()
        compact = QHBoxLayout(self.compact_result_footer)
        compact.setContentsMargins(8, 0, 8, 10)
        compact.addStretch()
        footer.addWidget(self.compact_result_footer)
        return bar

    def _add_section_gap(self, row):
        row.addSpacing(8)
        self.section_gaps.append(row.itemAt(row.count() - 1).spacerItem())

    def _set_status(self, text=""):
        self.status.setText(text)
        self.status.setToolTip(text)

    def _error(self, title, error):
        if self.closing:
            return
        self._set_status(title)
        box = QMessageBox(QMessageBox.Icon.Warning, "PlanCheck 0.17", title, parent=self)
        box.setInformativeText(str(error))
        self.dialogs.add(box)
        box.finished.connect(lambda: self.dialogs.discard(box))
        box.open()

    def _preview_error(self, error):
        self._set_status(f"Vorschau nicht verfügbar: {error}")

    def _update_actions(self):
        ready = all(self.plans) and not self.comparing and not self.saving
        self.compare_button.setEnabled(bool(ready))
        label = "Vergleich läuft …" if self.comparing else "Vergleichen"
        self.compare_button.setText(f"\u00a0{label}")
        self.compare_button.setAccessibleName(label)
        self.save_button.setText("Speichert …" if self.saving else "Ergebnis (PDF)")
        self.save_button.setEnabled(self.result_file is not None and not self.saving)

    def choose_file(self, index):
        if self.comparing or self.closing:
            return
        if self.stack.currentIndex():
            self.back()
        initial = self.settings.value("files/directory", "")
        path, _ = QFileDialog.getOpenFileName(self, f"{TITLES[index]} öffnen", initial, "PDF-Dateien (*.pdf)")
        if path:
            self.set_file(index, path)

    def set_file(self, index, path):
        if self.comparing or self.closing:
            return
        path = Path(path)
        self.back()
        self.path_revisions[index] += 1
        revision = self.path_revisions[index]
        self.layer_preview_revision[index] += 1
        self._invalidate_document(index)
        self.paths[index], self.plans[index] = path, None
        self.initial_layer_previews[index] = False
        self.selection_preloaded[index] = None
        self.layer_visibility[index].clear()
        self.layer_removed[index].clear()
        self.fields[index].set_path(path)
        self.previews[index].canvas.set_document(path)
        self._update_layer_rows()
        self._update_actions()
        self._set_status("PDF wird gelesen …")
        self.settings.setValue("files/directory", str(path.parent))

        # Navigation can use the original while the worker inspects OCGs.
        # Keep CAD and layer controls gated on the validated PlanInfo.
        early = None

        def dimensions():
            stamp = generation(path)
            return stamp, page_sizes(path)

        def display(result, error):
            nonlocal early
            if (error is None and not self.closing and revision == self.path_revisions[index]
                    and self.paths[index] == path and self.plans[index] is None
                    and self.prefs.plan_mode == "original" and not self.highlighted_layers):
                early, sizes = result
                self.previews[index].canvas.set_document(path, sizes)
                self._set_status("Ebenen werden gelesen …")

        if self.prefs.plan_mode == "original" and not self.highlighted_layers:
            self.jobs.start(dimensions, display, priority=2)

        def inspect():
            stamp = generation(path)
            return stamp, self.documents.worker.call("inspect", path, expected=stamp)

        def loaded(result, error):
            if revision != self.path_revisions[index]:
                return
            if error is not None:
                self.paths[index] = None
                self.fields[index].set_path(None)
                self.previews[index].canvas.set_document(None)
                self._error(f"{TITLES[index]} konnte nicht geöffnet werden.", error)
            else:
                self.generations[index], info = result
                self.plans[index] = info
                canvas = self.previews[index].canvas
                if (early != self.generations[index] or canvas.sizes != info.sizes
                        or self.prefs.plan_mode != "original"):
                    canvas.set_document(path, info.sizes, grayscale=self.prefs.plan_mode != "original")
                else:
                    self.plan_preload_timer.start()
                # A shared row may already be locked in the other plan.
                locked = self._removed_layer_filters()
                for layer in info.layers:
                    if layer.filter_key in locked:
                        self.layer_removed[index][layer.key] = layer.visible
                        if layer.visible:
                            self.layer_visibility[index][layer.key] = False
                if self.layer_visibility[index] or self.prefs.plan_mode != "original" or any(
                    layer.filter_key in self.highlighted_layers for layer in info.layers
                ):
                    self._refresh_layer_preview(index)
                else:
                    # The normal source is already directly viewable. A
                    # frame hidden by a source layer can be repaired later.
                    self.initial_layer_previews[index] = any(not layer.visible for layer in info.layers)
                if self.sync.isChecked() and self.plans[1 - index] is not None:
                    self._sync_view(1 - index)
                self._set_status("")
            self._update_layer_rows()
            self._update_actions()

        self.documents.submit(("open", index), inspect, loaded, priority=2)

    def swap(self):
        if self.comparing or self.closing:
            return
        old = tuple(self.paths)
        if not all(self.plans):
            for index, path in enumerate(reversed(old)):
                if path is not None:
                    self.set_file(index, path)
                else:
                    self.path_revisions[index] += 1
                    self.paths[index] = self.plans[index] = None
                    self.layer_visibility[index].clear()
                    self.layer_removed[index].clear()
                    self.layer_preview_revision[index] += 1
                    self._invalidate_document(index)
                    self.fields[index].set_path(None)
                    self.previews[index].canvas.set_document(None)
            self._update_layer_rows()
            self._update_actions()
            return
        self.source_overviews.reverse()
        self.generations.reverse()
        self.paths.reverse()
        self.plans.reverse()
        self.layer_visibility.reverse()
        self.layer_removed.reverse()
        for index, (path, plan) in enumerate(zip(self.paths, self.plans)):
            self.fields[index].set_path(path)
            self.previews[index].canvas.set_document(path, plan.sizes, grayscale=self.prefs.plan_mode != "original")
            self._refresh_layer_preview(index)
        self._update_layer_rows()

    def _update_layer_rows(self):
        self._update_layer_master_eye()
        groups = {}
        for index, plan in enumerate(self.plans):
            if plan is not None:
                for layer in plan.layers:
                    groups.setdefault(layer.filter_key, []).append((index, layer))
        if not hasattr(self, "_row_timer"):
            self._row_timer = QTimer(self, singleShot=True)
            self._row_timer.timeout.connect(self._append_layer_rows)
        self._row_timer.stop()
        # The existing connections capture the original member list. Reuse
        # only while every member still belongs to the same document.
        if groups and groups == getattr(self, "_row_groups", None):
            for key, (members, eye, picked, selected) in self.layer_eyes.items():
                current = key in self.highlighted_layers
                active = self._picked_layer(key)
                include, delete = self.layer_controls[key]
                if current != selected:
                    row = eye.parentWidget()
                    label = row.layout().itemAt(1).widget()
                    label.setStyleSheet(f"color:{HIGHLIGHT_RED}" if current else "")
                    include.setProperty("accent", HIGHLIGHT_RED if current else None)
                    include.update()
                    row.setProperty("layerHighlighted", current)
                    delete.setProperty("highlighted", current)
                    for widget in (row, delete):
                        widget.style().unpolish(widget)
                        widget.style().polish(widget)
                        widget.update()
                self.layer_eyes[key] = members, eye, active, current
                self._sync_layer_controls(key)
                if active:
                    QTimer.singleShot(0, partial(self._scroll_to_layer, eye.parentWidget().objectName(),
                                                 self.element_selection))
            self._refresh_eyes()
            if self._row_keys:
                self._row_timer.start(1)
            return
        self._row_groups = groups
        self._row_keys = []
        self.layer_eyes = {}
        self.layer_controls = {}
        self.layers.clear()
        if not any(self.plans):
            row = self.layers.add()
            row.addWidget(QLabel("PDF-Pläne auswählen"))
            return
        if not groups:
            row = self.layers.add()
            row.addWidget(QLabel("Keine PDF-Ebenen vorhanden"), 1)
            return

        collator = QCollator(QLocale(QLocale.Language.German))
        collator.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        keys = sorted(groups, key=lambda key: (key is None, collator.sortKey(key or "")))
        self._row_keys = list(reversed(list(enumerate(keys))))
        self._append_layer_rows()

    def _picked_layer(self, key):
        return (self.element_selection is not None and self.element_selection[3] == key
                and not isinstance(self.previews[self.element_selection[0]].canvas.selected, FrameSelection))

    def _append_layer_rows(self):
        from time import monotonic
        deadline = monotonic() + .008
        picked_row = None
        for count in range(12):
            if not self._row_keys or (count and monotonic() >= deadline):
                break
            number, key = self._row_keys.pop()
            members = self._row_groups[key]
            name = members[0][1].name
            selected = key in self.highlighted_layers
            row = self.layers.add(height=54, action=lambda key=key: self._toggle_layer_highlight(key))
            row.parentWidget().setObjectName(f"layerRow_{number}")
            if selected:
                row.parentWidget().setProperty("layerHighlighted", True)
            values = [self.layer_visibility[index].get(layer.key, layer.visible) for index, layer in members]
            visible = all(values)
            icon = "eye" if visible else "eye-mixed" if any(values) else "eye-off"
            picked = self._picked_layer(key)
            eye = theme.button(
                "eye-mixed" if picked else icon, role="plain",
                color=self.prefs.mark_color if picked else HIGHLIGHT_RED if selected else theme.INK,
                tip=f"{name} in der Vorschau {'ausblenden' if visible else 'einblenden'}",
            )
            eye.setObjectName(f"layerEye_{number}")
            eye.clicked.connect(
                lambda checked=False, items=members: self._set_layer_previews(items, not self._visible(items))
            )
            self.layer_eyes[key] = (members, eye, picked, selected)
            row.addWidget(eye)
            if picked:
                picked_row = row.parentWidget().objectName()
            label = tag(name, "strong")
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setToolTip(name)
            label.setWordWrap(True)
            if selected:
                label.setStyleSheet(f"color:{HIGHLIGHT_RED}")
            row.addWidget(label, 1)

            removed = any(layer.key in self.layer_removed[index] for index, layer in members)
            eye.setEnabled(not removed)
            if removed:
                eye.setIcon(theme.icon("eye-off", theme.DISABLED_CONTROL, 22))
                eye.setAccessibleName(f"{name} durch Papierkorb ausgeblendet")
            include = Check(
                objectName=f"layerCompare_{number}",
                checked=key not in self.layer_excluded and not removed,
            )
            if selected:
                include.setProperty("accent", HIGHLIGHT_RED)
            include.setEnabled(not removed)
            include.setAccessibleName(f"{name} in den Vergleich einbeziehen")
            include.setToolTip("Gleichnamige Ebenen in beiden Plänen in den Vergleich einbeziehen")
            include.clicked.connect(lambda checked, group=key: self._toggle_layer_compare(group, checked))
            row.addWidget(include)

            delete = theme.button(
                "trash", role="mode", color=HIGHLIGHT_RED if selected else theme.INK,
                tip=(f"{name} wieder in die Ergebnis-PDF aufnehmen" if removed else
                     f"{name} ausblenden und aus der Ergebnis-PDF weglassen"),
            )
            delete.setObjectName(f"layerDelete_{number}")
            delete.setCheckable(True)
            delete.setChecked(removed)
            if selected:
                delete.setProperty("highlighted", True)
            elif removed:
                delete.setIcon(theme.icon("trash", theme.WHITE))
            delete.clicked.connect(
                lambda checked, items=members: self._toggle_layer_removal(items, checked)
            )
            row.addWidget(delete)
            self.layer_controls[key] = (include, delete)

        if self._row_keys:
            self._row_timer.start(1)
        if picked_row is not None:
            QTimer.singleShot(0, partial(self._scroll_to_layer, picked_row, self.element_selection))

    def _scroll_to_layer(self, name, selection):
        if selection == self.element_selection:
            row = self.layers.body.findChild(QFrame, name)
            if row is not None:
                self.layers.scroll.ensureWidgetVisible(row, 0, 8)

    def _clear_stale_element_selection(self):
        if self.element_selection is None:
            return
        index, path, page, _ = self.element_selection
        canvas = self.previews[index].canvas
        if canvas.selected is None or (canvas.path, canvas.index) != (path, page):
            self.element_selection = None
            self._update_layer_rows()

    def _invalidate_document(self, index):
        self.layer_abort[index].set()
        self.pending_layers.discard(index)
        self.source_overviews[index] = None
        old = self.generations[index]
        if old is not None and old != self.generations[1-index]:
            for key in list(self.layer_cache):
                if key[0] == old:
                    self.retired.add(self.layer_cache.pop(key)[0])
        self._confirmed[index].clear()
        self.generations[index] = None
        self.frame_timer.stop()
        for slot in range(2):
            self.documents.cancel(("frames", slot), interrupt=True)
        self.documents.cancel(("open", index), interrupt=True)
        self.documents.cancel(("layer", index), interrupt=True)
        self.analysis.cancel(("prepare", index), interrupt=True)
        self.analysis.cancel(("pick", index), interrupt=True)

    def _collect_previews(self):
        if self.closing:
            return
        live = {preview.canvas.path for preview in self.previews}
        for path in self.retired - live:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                continue
            self.retired.discard(path)

    def _selection_work(self, operation, *args):
        # Keep injected local analysis providers together in the same address space.
        if prepare_selection is not picking.prepare_selection or pick_element is not picking.pick_element:
            return (prepare_selection if operation == "prepare" else pick_element)(*args)
        return self.analysis.worker.call(operation, *args)

    def _selection_batch(self, operation, key, interrupt):
        # Keep each checkpoint interruptible without scheduling a Qt job
        # per chunk. Bound the batch so another page also gets a turn.
        from time import monotonic
        deadline = monotonic() + 0.12
        while True:
            result = self._selection_work(operation, *key)
            if (result not in ("more", "normalizing") or interrupt.is_set()
                    or monotonic() >= deadline):
                return result

    def _prepare_layer_base(self):
        # A sustained visit to the layer panel is the only speculative trigger.
        # Never guess which of two different plans the user intends to edit.
        if (self.closing or self.comparing or self.stack.currentIndex() or self.pending_layers
                or self.documents.active is not None or self.analysis.active is not None
                or not self.layers.underMouse() or not self.layers.isVisible()):
            return
        indices = [i for i, path in enumerate(self.paths) if path is not None]
        if not indices:
            return
        index = indices[0]
        stamp = self.generations[index]
        if stamp is None or any(self.generations[i] != stamp for i in indices):
            return
        for i in indices:
            canvas = self.previews[i].canvas
            if (not self.plans[i] or not self.plans[i].layers or canvas.rendering
                    or canvas.timer.isActive() or not canvas.is_sharp()):
                return
        # The worker owns the cache. Failure is optional and foreground
        # preparation still performs all validations and fallback handling.
        session = self.previews[index].canvas.session
        self.documents.submit(("frames", index),
                              lambda: self.documents.worker.call("prepare_frames", stamp[0],
                                                                  frame_hint(session, stamp), expected=stamp),
                              lambda *_: None, priority=-1)

    def _preload_idle_plans(self):
        if self.closing or self.comparing or self.pending_layers or self.stack.currentIndex():
            return
        visible = [(index, preview.canvas) for index, preview in enumerate(self.previews)
                   if preview.isVisible() and self.paths[index] is not None]
        if any(self.plans[index] is None or canvas.image is None or canvas.rendering or not canvas.is_sharp()
               for index, canvas in visible):
            self.plan_preload_timer.start()
            return
        for index, _ in visible:
            if self.initial_layer_previews[index]:
                self._refresh_layer_preview(index, on_ready=self.plan_preload_timer.start)
                return
        if self.frame_timer.isActive() or (
            self.documents.active and self.documents.active[0] == "frames"
        ):
            self.plan_preload_timer.start()
            return
        for index, _ in visible:
            self._prepare_plan_selection(index)

    def _prepare_plan_selection(self, index):
        canvas = self.previews[index].canvas
        if self.closing or self.highlighted_layers or index in self.pending_layers or canvas.path is None or not canvas.sizes:
            return
        key = (canvas.path, canvas.index)
        if key in self.selection_preparing or key == self.selection_preloaded[index]:
            return
        self.selection_preloaded[index] = key
        self.selection_preparing[key] = None

        # Yield the serial lane at safe checkpoints. A click for the same
        # page consumes completed stages before speculative work continues.
        staged = prepare_selection is picking.prepare_selection and pick_element is picking.pick_element
        steps = iter(("slice", "normalize", "prepare") if staged else ("prepare",))
        revision = canvas.document_revision

        def submit(operation):
            interrupt = self.analysis.worker.preempt
            self.analysis.submit(("prepare", index), partial(self._selection_batch, operation, key, interrupt),
                                 ready, priority=-1)

        def ready(done, error):
            waiting = self.selection_preparing[key]
            following = ("slice" if done == "more" else "normalize" if done == "normalizing" else None)
            if following is None:
                following = next(steps, None)
            current = (not self.closing and canvas.document_revision == revision
                       and (canvas.path, canvas.index) == key and index not in self.pending_layers)
            if error is None and current and done is not True and following and waiting is None:
                submit(following)
                return
            self.selection_preparing.pop(key)
            if self.selection_preloaded[index] == key and (error or (following and done is not True)):
                self.selection_preloaded[index] = None
            if waiting is not None:
                waiting()

        submit(next(steps))

    def _pick_plan_element(self, index, point, tolerance):
        self.pick_revision += 1
        if index in self.pending_layers or (self.plans[index] is None and self.highlighted_layers):
            return
        revision = self.pick_revision
        path_revision = self.path_revisions[index]
        layer_revision = self.layer_preview_revision[index]
        canvas = self.previews[index].canvas
        source, page = canvas.path, canvas.index
        view_revision = (canvas.document_revision, canvas.page_revision)

        def current():
            return (not self.closing and revision == self.pick_revision
                    and path_revision == self.path_revisions[index] and not canvas.hand
                    and layer_revision == self.layer_preview_revision[index]
                    and view_revision == (canvas.document_revision, canvas.page_revision)
                    and (canvas.path, canvas.index) == (source, page))

        cache = self._confirmed[index]
        request = None
        if (source is not None and point is not None and not self.highlighted_layers
                and pick_element is picking.pick_element and prepare_selection is picking.prepare_selection):
            try:
                request = (generation(source), path_revision, layer_revision, view_revision,
                           page, tuple(point), tolerance)
            except OSError:
                cache.clear()  # The worker reports missing files through its usual error path.

        def ready(hit, error):
            if not current():
                return
            if error is not None:
                self._error("Planelement konnte nicht ausgewählt werden.", error)
                return
            if request is not None and hit is not None:
                try:
                    if generation(source) != request[0]:
                        cache.clear()
                        return
                except OSError:
                    cache.clear()
                    return
                if request not in cache:
                    cache[request] = hit
                    if len(cache) > 16:
                        cache.popitem(last=False)
            if (hit is not None and self.element_selection == (index, source, page, hit[1])
                    and canvas.selected == hit[0] and (canvas.is_sharp() or canvas.rendering or canvas.timer.isActive())):
                return  # Leave the identical painted or scheduled overlay intact.
            if self.element_selection is not None and (hit is None or self.element_selection[0] != index):
                self.previews[self.element_selection[0]].canvas.select_object(None)
            self.element_selection = None
            if hit is not None:
                object_path, layer = hit
                self.element_selection = (index, source, page, layer)
                canvas.select_object(object_path)
            self._update_layer_rows()

        if point is None:
            ready(None, None)
        elif self.highlighted_layers:
            previous = self.highlighted_layers
            self.highlighted_layers = set()
            self._update_layer_rows()

            def retry():
                if revision == self.pick_revision and canvas.index == page and not canvas.hand:
                    self._pick_plan_element(index, point, tolerance)

            for plan_index, plan in enumerate(self.plans):
                if plan_index == index:
                    self._refresh_layer_preview(plan_index, on_ready=retry)
                elif plan is not None and any(layer.filter_key in previous for layer in plan.layers):
                    self._refresh_layer_preview(plan_index)
        elif request is not None and request in cache:
            cache.move_to_end(request)
            self._repeat_count += 1
            ready(cache[request], None)
        elif source is not None:
            key = (source, page)
            self.analysis.worker.preempt.set()

            def start_pick():
                if current():
                    # A click can start the cold grouping before the idle
                    # timer fires. Reserve the same page until it finishes.
                    self.selection_preparing[key] = None

                    def complete(hit, error):
                        pending = self.selection_preparing.pop(key)
                        ready(hit, error)
                        if (current() and error is None and pending is None
                                and self.selection_preloaded[index] != key
                                and prepare_selection is picking.prepare_selection
                                and pick_element is picking.pick_element):
                            self.plan_preload_timer.start()
                        if pending is not None:
                            pending()

                    self.analysis.submit(("pick", index),
                                         partial(self._selection_work, "pick", source, page, point, tolerance),
                                         complete, priority=1)

            # A queued preload has done no useful work yet. A real click
            # can use the direct label path without waiting for normalization.
            queued = ("prepare", index)
            if (self.selection_preloaded[index] == key and queued in self.analysis.waiting
                    and key in self.selection_preparing):
                self.analysis.cancel(queued)
                self.selection_preloaded[index] = None
            if key in self.selection_preparing:
                self.selection_preparing[key] = start_pick
            else:
                start_pick()

    def _toggle_layer_highlight(self, key):
        self.pick_revision += 1
        for preview in self.previews:
            if preview.canvas.selected is not None:
                preview.canvas.select_object(None)
        self.element_selection = None
        previous = self.highlighted_layers
        self.highlighted_layers = set() if key in previous else {key}
        affected = previous | self.highlighted_layers
        self._update_layer_rows()
        for index, plan in enumerate(self.plans):
            if plan is not None and any(layer.filter_key in affected for layer in plan.layers):
                self._refresh_layer_preview(index)

    def _layer_eye_values(self):
        return [
            self.layer_visibility[index].get(layer.key, layer.visible)
            for index, plan in enumerate(self.plans) if plan is not None
            for layer in plan.layers if layer.key not in self.layer_removed[index]
        ]

    def _update_layer_master_eye(self):
        values = self._layer_eye_values()
        if values and all(values):
            icon, description = "eye", "Alle Layer ausblenden"
        elif any(values):
            icon, description = "eye-mixed", "Einige Layer sichtbar. Alle einblenden"
        else:
            icon, description = "eye-off", "Alle Layer einblenden"
        button = self.layer_master_eye
        button.setEnabled(bool(values))
        button.setIcon(theme.icon(icon, theme.LAYER_MASTER_RED))
        button.setToolTip(description)
        button.setAccessibleName(description)

    def _toggle_all_layer_previews(self):
        values = self._layer_eye_values()
        if not values:
            return
        visible = not all(values)
        changed = []
        for index, plan in enumerate(self.plans):
            if plan is None:
                continue
            overrides = {
                layer.key: show for layer in plan.layers
                if (show := visible and layer.key not in self.layer_removed[index]) != layer.visible
            }
            if overrides != self.layer_visibility[index]:
                self.layer_visibility[index] = overrides
                changed.append(index)
        self._refresh_eyes()
        for index in changed:
            self._refresh_layer_preview(index)

    def _refresh_eyes(self, keys=None):
        self._update_layer_master_eye()
        for key in self.layer_eyes if keys is None else keys:
            if key not in self.layer_eyes:
                continue
            group, eye, picked, selected = self.layer_eyes[key]
            if not eye.isEnabled():
                continue
            values = [self.layer_visibility[i].get(layer.key, layer.visible) for i, layer in group]
            state = "eye" if all(values) else "eye-mixed" if any(values) else "eye-off"
            eye.setIcon(theme.icon("eye-mixed" if picked else state,
                                   self.prefs.mark_color if picked else HIGHLIGHT_RED if selected else theme.INK, 22))
            action = "ausblenden" if all(values) else "einblenden"
            eye.setToolTip(f"{group[0][1].name} in der Vorschau {action}")
            eye.setAccessibleName(eye.toolTip())

    def _visible(self, members):
        return all(self.layer_visibility[i].get(layer.key, layer.visible) for i, layer in members)

    def _set_layer_previews(self, members, visible):
        changed = set()
        for index, layer in members:
            if visible and layer.key in self.layer_removed[index]:
                continue
            state = self.layer_visibility[index]
            if state.get(layer.key, layer.visible) == visible:
                continue
            if layer.visible == visible:
                state.pop(layer.key, None)
            else:
                state[layer.key] = visible
            changed.add(index)
        self._refresh_eyes({layer.filter_key for _, layer in members})
        for index in sorted(changed):
            self._refresh_layer_preview(index)

    def _refresh_layer_preview(self, index, *, on_ready=None):
        superseding = index in self.pending_layers
        self.initial_layer_previews[index] = False
        self.layer_preview_revision[index] += 1
        revision = self.layer_preview_revision[index]
        self.layer_abort[index].set()
        abort = self.layer_abort[index] = Event()
        self.documents.cancel(("layer", index))
        self.analysis.cancel(("prepare", index), interrupt=True)
        self.analysis.cancel(("pick", index), interrupt=True)
        self.selection_preloaded[index] = None
        self.pending_layers.discard(index)
        source, info = self.paths[index], self.plans[index]
        canvas = self.previews[index].canvas
        stamp = self.generations[index]
        if canvas.path == source and not canvas.grayscale and canvas.selected is None and canvas.image is not None:
            self.source_overviews[index] = (stamp, canvas.index, canvas.image)
        visibility = dict(self.layer_visibility[index])
        highlighted = frozenset(layer.key for layer in info.layers if layer.filter_key in self.highlighted_layers)
        mode = self.prefs.plan_mode
        grayscale = mode in ("black", "grayscale") and not highlighted
        if not visibility and not highlighted and mode == "original" and all(layer.visible for layer in info.layers):
            if not self.pending_layers and self.status.text() == "Ebenen werden aktualisiert …":
                self._set_status()
            if canvas.path != source or canvas.grayscale:
                previous = self.source_overviews[index]
                overview = None
                if previous and previous[:2] == (stamp, canvas.index):
                    try:
                        if generation(source) == stamp:
                            overview = previous[1:]
                    except OSError:
                        pass
                canvas.set_document(source, info.sizes, preserve=True, overview=overview)
            if on_ready is not None:
                on_ready()
            return
        self.pending_layers.add(index)
        self._set_status("Ebenen werden aktualisiert …")
        self.layer_preview_sequence += 1
        destination = Path(self.workspace.name) / f"layer-preview-{self.layer_preview_sequence}.pdf"

        page_index = canvas.index
        # A detached session may be transferred once, never shared between
        # the pending preview and the currently displayed document.
        geometry = canvas._tile_view(canvas._rect())
        source_session = canvas.session
        pending_page = TileSession() if not highlighted and geometry else None
        protect_frame = bool(visibility or highlighted) or any(not layer.visible for layer in info.layers)

        cache_key = (stamp, source, frozenset(visibility.items()), highlighted, mode, protect_frame)
        cached = self.layer_cache.get(cache_key)

        def file_stamp(path):
            try:
                return generation(path)
            except OSError:
                return None

        def build_preview():
            if stamp is not None and generation(source) != stamp:
                raise RuntimeError("Die Quelldatei wurde geändert. Bitte neu öffnen.")
            reuse = cached is not None and cached[3] is not None and cached[3] == file_stamp(cached[0])
            fallbacks = 0
            if reuse:
                path, previous_page, image, _ = cached
                if previous_page == page_index:
                    return path, image, True, 0
            else:
                # Coalesce rapid checkbox input before any PDF rewriting starts.
                if abort.wait(.055 if superseding else .012):
                    raise InterruptedError()
                fallbacks = self.documents.worker.call(
                    "preview", source, str(destination), list(visibility.items()),
                    list(highlighted), mode, protect_frame,
                    frame_hint(source_session, stamp) if protect_frame else None, expected=stamp)
                path = destination
            if abort.is_set():
                raise InterruptedError()
            if pending_page is None:
                image = render_overview(path, page_index, info.sizes[page_index], grayscale=grayscale)
            else:
                pending_page.cancel = abort
                try:
                    image = render_overview(path, page_index, info.sizes[page_index],
                                            grayscale=grayscale, session=pending_page)
                    if abort.is_set():
                        pending_page.close()
                except Exception:
                    pending_page.close()
                    raise
                finally:
                    pending_page.cancel = None
            return path, image, reuse, fallbacks

        def ready(result, error):
            if revision != self.layer_preview_revision[index] or self.closing:
                if pending_page is not None and pending_page.document is not None:
                    self.jobs.start(pending_page.close, lambda *_: None, priority=1)
                self.retired.add(destination)
                return
            self.pending_layers.discard(index)
            if not self.pending_layers and self.status.text() == "Ebenen werden aktualisiert …":
                self._set_status()
            if error is not None:
                self.retired.add(destination)
                if highlighted:
                    key = next(iter(self.highlighted_layers))
                    self._toggle_layer_highlight(key)
                else:
                    self.layer_visibility[index].clear()
                    canvas.set_document(source, info.sizes, preserve=True, grayscale=grayscale)
                    self._update_layer_rows()
                self._error("Planvorschau konnte nicht aktualisiert werden.", error)
                return
            path, image, reused, fallbacks = result
            self.layer_hits += int(reused)
            self.layer_fallbacks += fallbacks
            if cached and cached[0] != path:
                self.retired.add(cached[0])
            self.layer_cache[cache_key] = (path, page_index, image, file_stamp(path))
            self.layer_cache.move_to_end(cache_key)
            while len(self.layer_cache) > 4 or (
                    len(self.layer_cache) > 1 and
                    sum(entry[2].sizeInBytes() for entry in self.layer_cache.values()) > 12 * 1024**2):
                self.retired.add(self.layer_cache.popitem(last=False)[1][0])
            canvas.set_document(path, info.sizes, preserve=True, grayscale=grayscale, overview=(page_index, image))
            if pending_page is not None and pending_page.document is not None:
                if canvas._overview_covers(image, geometry[0]):
                    # Publish the completed bitmap before releasing the
                    # native page. It owns no pixels in the detached image.
                    self.jobs.start(pending_page.close, lambda *_: None, priority=-1)
                else:
                    canvas.session = pending_page
                    canvas.page_idle.start()
            if on_ready is not None:
                on_ready()

        self.documents.submit(("layer", index), build_preview, ready)

    def _toggle_layer_compare(self, key, checked):
        (self.layer_excluded.discard if checked else self.layer_excluded.add)(key)
        self._update_layer_rows()

    def _removed_layer_filters(self):
        return {
            layer.filter_key for index, plan in enumerate(self.plans) if plan is not None
            for layer in plan.layers if layer.key in self.layer_removed[index]
        }

    def _toggle_layer_removal(self, members, checked):
        restore = []
        for index, layer in members:
            removed = self.layer_removed[index]
            if checked:
                removed.setdefault(layer.key, self.layer_visibility[index].get(layer.key, layer.visible))
            elif removed.pop(layer.key, False):
                restore.append((index, layer))
        if checked:
            self._set_layer_previews(members, False)
        elif restore:
            self._set_layer_previews(restore, True)
        # Visibility and membership changed, but row order and labels did
        # not. Preserve widgets, keyboard focus and the current scroll offset.
        keys = {layer.filter_key for _, layer in members}
        for key in keys:
            if key in self.layer_eyes:
                self._sync_layer_controls(key)
        self._refresh_eyes(keys)

    def _sync_layer_controls(self, key):
        group, eye, _, selected = self.layer_eyes[key]
        include, delete = self.layer_controls[key]
        locked = any(layer.key in self.layer_removed[i] for i, layer in group)
        name = group[0][1].name
        eye.setEnabled(not locked)
        if locked:
            eye.setIcon(theme.icon("eye-off", theme.DISABLED_CONTROL, 22))
            eye.setAccessibleName(f"{name} durch Papierkorb ausgeblendet")
        include.setEnabled(not locked)
        include.setChecked(not locked and key not in self.layer_excluded)
        delete.setChecked(locked)
        color = HIGHLIGHT_RED if selected else theme.WHITE if locked else theme.INK
        delete.setIcon(theme.icon("trash", color))
        action = ("wieder in die Ergebnis-PDF aufnehmen" if locked else
                  "ausblenden und aus der Ergebnis-PDF weglassen")
        delete.setToolTip(f"{name} {action}")
        delete.setAccessibleName(delete.toolTip())

    def configure(self):
        if self.comparing or self.saving:
            return
        dialog = SettingsDialog(self.prefs, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            preferences = dialog.preferences()
            if replace(preferences, mark_color=self.prefs.mark_color) != self.prefs:
                self.back()
            mode_changed = preferences.plan_mode != self.prefs.plan_mode
            mark_changed = preferences.mark_color != self.prefs.mark_color
            self.prefs = preferences
            store_preferences(self.settings, self.prefs)
            if mark_changed:
                for preview in self.previews:
                    canvas = preview.canvas
                    canvas.mark_color = preferences.mark_color
                    if canvas.selected is not None and not mode_changed:
                        canvas.select_object(canvas.selected)
                self._refresh_eyes()
            if mode_changed:
                for index, plan in enumerate(self.plans):
                    if plan is not None:
                        self._refresh_layer_preview(index)

    def _display_mode(self, mode):
        for index, preview in enumerate(self.previews):
            preview.setVisible(mode in (0, index + 1))
        self.plan_preload_timer.start()
        self.settings.setValue("view/display", mode)

    def _sync_view(self, index):
        if not hasattr(self, "sync") or not self.sync.isChecked():
            return
        source, other = (self.previews[item].canvas for item in (index, 1 - index))
        if source.sizes and other.sizes:
            other.set_view(source.zoom, source.center, source.index, notify=False)
            self.previews[1 - index]._update_controls()

    def _set_sync(self, checked):
        self.settings.setValue("view/sync", checked)
        if checked:
            self._sync_view(0)

    def _set_hand(self, checked):
        for preview in (*self.previews, self.result):
            preview.canvas.set_hand(checked)

    def fit(self):
        if self.stack.currentIndex():
            self.result.canvas.fit()
        else:
            for preview in self.previews:
                preview.canvas.fit()

    def start_comparison(self):
        if not all(self.plans) or self.comparing or self.saving or self.stack.currentIndex():
            return
        self.run_id += 1
        run = self.run_id
        self.comparing = True
        self.stack.widget(0).setEnabled(False)
        self._update_actions()
        self._set_status("Vergleich läuft …")
        path = Path(self.workspace.name) / f"result-{run}.pdf"
        self.result_inputs = tuple(self.paths)
        self.result_prefs = self.prefs
        self.result_layers = LayerSelection(
            frozenset(self.layer_excluded | self._removed_layer_filters()),
            frozenset(self.layer_removed[0]), frozenset(self.layer_removed[1]),
        )

        def ready(value, error):
            self.comparing = False
            self.stack.widget(0).setEnabled(True)
            if error is not None:
                self._update_actions()
                self._error("Der Vergleich konnte nicht abgeschlossen werden.", error)
                return
            self.report, self.result_sizes = value
            self.result_file = path
            self.variants = {(True, True): (path, self.result_sizes)}
            for checkbox in (self.show_new, self.show_old):
                checkbox.blockSignals(True)
                checkbox.setChecked(True)
                checkbox.blockSignals(False)
            self.new_swatch.setStyleSheet(f"background:{self.prefs.new_color}; border-radius:5px")
            self.old_swatch.setStyleSheet(f"background:{self.prefs.old_color}; border-radius:5px")
            self.result.canvas.set_document(path, self.result_sizes)
            self._build_change_list()
            self._show_screen(True)
            self._update_actions()
            visible_warnings = [warning for warning in self.report.warnings
                                if not warning.endswith(UNRESOLVED_LAYER_VISIBILITY)]
            if visible_warnings:
                self._set_status(f"{len(visible_warnings)} Hinweise zur Auswertung")
                self.status.setToolTip("\n".join(visible_warnings))
            else:
                self._set_status()

        self.jobs.start(partial(build_result, *self.result_inputs, path, self.result_prefs, layers=self.result_layers),
                        ready, priority=2)

    def _build_change_list(self):
        self.mark_items = []
        self.active_change = 1
        for number, page in enumerate(self.report.page_comparisons):
            for change in page.changes:
                if change.category in {"unchanged", "uncertain"}:
                    continue
                description = CHANGE_LABELS.get(change.category)
                if change.after_id is not None and change.after_region_wkt != "":
                    bounds = (from_wkt(change.after_region_wkt).bounds if change.after_region_wkt
                              else page.after_elements[change.after_id].bounds_mm)
                    self._add_change_marks("new", number, bounds,
                                           change.after_sections_mm, f"{description}, neu" if description else "neu")
                if change.before_id is not None and change.before_region_wkt != "":
                    bounds = (from_wkt(change.before_region_wkt).bounds if change.before_region_wkt
                              else page.before_elements[change.before_id].bounds_mm)
                    self._add_change_marks("old", number, bounds,
                                           change.before_sections_mm, f"{description}, alt" if description else "entfallen")
        self.mark_items.sort(key=lambda row: row[0])
        self.changes.title.setText(f"Abweichungen ({len(self.mark_items)})")
        self.new_count.setText(f"Hinzugekommen ({sum(row[0] == 'new' for row in self.mark_items)})")
        self.old_count.setText(f"Entfallen ({sum(row[0] == 'old' for row in self.mark_items)})")
        self._change_rows()

    def _add_change_marks(self, kind, page, bounds, sections, description):
        if sections is None:
            self.mark_items.append((kind, page, bounds, description))
            return
        for (x0, y0), (x1, y1) in sections:
            bounds = min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)
            self.mark_items.append((kind, page, bounds, description))

    def _change_rows(self):
        self.changes.clear()
        for index, (kind, page, bounds, description) in enumerate(self.mark_items, start=1):
            if kind == "new" and not self.show_new.isChecked() or kind == "old" and not self.show_old.isChecked():
                continue
            row = self.changes.add(height=49)
            row.parentWidget().setProperty("selected", index == self.active_change)
            row.parentWidget().setObjectName(f"changeRow{index}")
            row.addWidget(swatch(self.result_prefs.new_color if kind == "new" else self.result_prefs.old_color))
            row.addWidget(tag(f"Änderung {index}", "strong"), 1)
            label = QLabel(f"({description})")
            row.addWidget(label)
            focus = theme.button("target", role="plain", size=24, tip=f"Änderung {index} auf Blatt {page+1} zeigen")
            focus.setObjectName(f"focusChange{index}")
            focus.clicked.connect(lambda checked=False, i=index, p=page, b=bounds: self._focus_change(i, p, b))
            row.addWidget(focus)

    def _focus_change(self, index, page, bounds):
        previous = self.active_change
        self.active_change = index
        for current in {previous, index}:
            frame = self.changes.findChild(QFrame, f"changeRow{current}")
            if frame is not None:
                frame.setProperty("selected", current == index)
                frame.style().unpolish(frame)
                frame.style().polish(frame)
                frame.update()
        self.result.canvas.focus_rect(page, bounds)

    def _change_visibility(self):
        if not self.result_file:
            return
        self._change_rows()
        self.variant_timer.start()

    def _preview_variant(self):
        if not self.result_file or self.variant_running:
            return
        key = self.show_new.isChecked(), self.show_old.isChecked()
        if key in self.variants:
            path, sizes = self.variants[key]
            if self.result.canvas.path != path:
                self.result.canvas.set_document(path, sizes, preserve=True)
            return
        run = self.run_id
        path = Path(self.workspace.name) / f"result-{run}-{int(key[0])}{int(key[1])}.pdf"
        self.variant_running = True
        self._set_status("Vorschau wird aktualisiert …")

        def ready(value, error):
            self.variant_running = False
            if run != self.run_id or self.result_file is None:
                if self.result_file:
                    self.variant_timer.start()
                return
            if error is not None:
                self._error("Die Vorschau konnte nicht aktualisiert werden.", error)
                return
            self.variants[key] = (path, value[1])
            self._set_status("")
            self._preview_variant()

        self.jobs.start(partial(build_result, *self.result_inputs, path, self.result_prefs,
                                show_new=key[0], show_old=key[1], details=False,
                                layers=self.result_layers), ready, priority=1)

    def choose_result(self):
        if not self.result_file or self.saving:
            return
        default = self.paths[1].with_name(f"{self.paths[1].stem}-Ergebnis.pdf")
        filename, _ = QFileDialog.getSaveFileName(self, "Ergebnis-PDF speichern", str(default), "PDF-Dateien (*.pdf)")
        if filename:
            target = Path(filename)
            self.save_to(target if target.suffix.lower() == ".pdf" else target.with_suffix(".pdf"))

    def save_to(self, path):
        if not self.result_file or self.saving:
            return
        self.saving = True
        self._update_actions()
        self._set_status("Ergebnis wird gespeichert …")

        def done(value, error):
            self.saving = False
            self._update_actions()
            if error is not None:
                self._error("Die Ergebnis-PDF konnte nicht gespeichert werden.", error)
            else:
                self._set_status("Ergebnis gespeichert")

        self.jobs.start(partial(save_result, self.result_file, path, self.result_inputs), done, priority=2)

    def _show_screen(self, result):
        self.stack.setCurrentIndex(int(result))
        if not result:
            self.plan_preload_timer.start()
        self.display_controls.setVisible(not result)
        self.result_controls.setVisible(result)
        margins = self.footer_row.contentsMargins()
        self.footer_row.setContentsMargins(
            margins.left(), margins.top(), RESULT_SIDE_MARGIN if result else 8, margins.bottom(),
        )
        self._layout_result_footer()

    def _layout_result_footer(self):
        compact = self.compact_result_footer.layout()
        stacked = compact.indexOf(self.result_controls) >= 0
        required = self.footer_row.minimumSize().width()
        if stacked:
            required += self.result_controls.minimumSizeHint().width() + self.footer_row.spacing()
        result = bool(self.stack.currentIndex())
        wrap = result and required > self.width()
        if wrap != stacked:
            if wrap:
                compact.insertWidget(0, self.result_controls)
            else:
                self.footer_row.insertWidget(self.footer_row.indexOf(self.status), self.result_controls)
            self.result_controls.setVisible(result)
        self.compact_result_footer.setVisible(wrap)
        self.footer_bar.setFixedHeight(theme.FOOTER_HEIGHT + (self.compact_result_footer.height() if wrap else 0))

    def back(self):
        if self.comparing or not self.stack.currentIndex():
            return
        self.run_id += 1
        self.variant_timer.stop()
        self.result_file = self.report = None
        self.variants.clear()
        self.mark_items.clear()
        self.result.canvas.set_document(None)
        self._show_screen(False)
        self._update_actions()
        self._set_status("")

    def _dropped_pdfs(self, event):
        if self.comparing or self.closing or self.stack.currentIndex():
            return []
        return [url.toLocalFile() for url in event.mimeData().urls()
                if url.isLocalFile() and url.toLocalFile().lower().endswith(".pdf")]

    def _drop_field(self, event):
        position = self.mapToGlobal(event.position().toPoint())
        return next((index for index, field in enumerate(self.fields)
                     if field.panel.rect().contains(field.panel.mapFromGlobal(position))), None)

    def _highlight_drop_field(self, target):
        for index, field in enumerate(self.fields):
            panel = field.panel
            highlighted = index == target
            if bool(panel.property("dropTarget")) != highlighted:
                panel.setProperty("dropTarget", highlighted)
                panel.style().unpolish(panel)
                panel.style().polish(panel)
                panel.update()

    def dragEnterEvent(self, event):
        self.dragMoveEvent(event)

    def dragMoveEvent(self, event):
        pdfs = self._dropped_pdfs(event)
        self._highlight_drop_field(self._drop_field(event) if len(pdfs) == 1 else None)
        if pdfs:
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, event):
        self._highlight_drop_field(None)

    def dropEvent(self, event):
        self._highlight_drop_field(None)
        pdfs = self._dropped_pdfs(event)
        if not pdfs:
            event.ignore()
            return
        if len(pdfs) > 1:
            self.set_file(0, pdfs[0])
            self.set_file(1, pdfs[1])
        else:
            index = self._drop_field(event)
            if index is None:
                index = int(bool(self.paths[0]) and not self.paths[1])
            self.set_file(index, pdfs[0])
        event.acceptProposedAction()

    def showEvent(self, event):
        super().showEvent(event)
        position_resize_edges(self, self.resize_edges)
        apply_window_shadow(self)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange and self.isVisible():
            position_resize_edges(self, self.resize_edges)
            apply_window_shadow(self)

    def resizeEvent(self, event):
        if hasattr(self, "resize_edges"):
            position_resize_edges(self, self.resize_edges)
        if hasattr(self, "sync_label"):
            extra_gap = 8 + min(32, max(0, (self.width() - 1000) // 20))
            if self.section_gaps[0].sizeHint().width() != extra_gap:
                for gap in self.section_gaps:
                    gap.changeSize(extra_gap, 0)
                self.display_controls.layout().invalidate()
                self.result_controls.layout().invalidate()
                self.footer_row.invalidate()
            wide = self.width() >= 1080
            self.display_label.setVisible(self.width() >= 960)
            self.sync_label.setVisible(wide)
            self.filter_label.setVisible(wide)
            for button in (self.compare_button, self.save_button, self.back_button):
                compact = self.width() < 1240
                if button.property("compact") != compact:
                    button.setProperty("compact", compact)
                    button.style().unpolish(button)
                    button.style().polish(button)
                    button.updateGeometry()
            self.compare_button.setFixedWidth(max(self.compare_button.sizeHint().width(),
                                                  min(282, int(self.width() * .13))))
            self._layout_result_footer()
        super().resizeEvent(event)
        if self._interactive_resize and self.isVisible():
            # Merge child invalidations into one frame after layout settles.
            self.update()

    def closeEvent(self, event):
        self.frame_timer.stop()
        self.plan_preload_timer.stop()
        for abort in self.layer_abort:
            abort.set()
        for preview in (*self.previews, self.result):
            canvas = preview.canvas
            canvas.timer.stop()
            canvas.prefetch_timer.stop()
            canvas.page_idle.stop()
            canvas.session.retired = True
        self.documents.close()
        self.analysis.close()
        if self.jobs.busy:
            event.ignore()
            if not self.closing:
                self.closing = True
                self._set_status("Laufende Arbeit wird beendet …")
                self.setEnabled(False)
                self.jobs.drained.connect(self.close)
                self.jobs.close()
            return
        # No worker can still be painting. Release native pages before
        # accepting the last close, even without another event-loop turn.
        for preview in (*self.previews, self.result):
            preview.canvas.session.close()
        self.settings.setValue("window/geometry", self.saveGeometry())
        self.settings.sync()
        self.jobs.close()
        self.workspace.cleanup()
        event.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("PlanCheck")
    app.setApplicationVersion("0.17")
    app.setWindowIcon(theme.application_icon())
    app.setStyle("Fusion")
    window = Window()
    window.show()
    return app.exec()
