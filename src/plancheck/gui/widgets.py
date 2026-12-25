"""Bausteine der PlanCheck-Fensteransichten."""

from PySide6.QtCore import QAbstractAnimation, QEasingCurve, QEvent, QPoint, QPointF, QPropertyAnimation, QRectF, QSize, Qt, Signal, QVariantAnimation
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap, QRegion
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFrame, QGraphicsDropShadowEffect, QGraphicsOpacityEffect,
    QHBoxLayout, QLabel, QLineEdit, QListView,
    QScrollArea, QSizePolicy, QStyle, QStyledItemDelegate, QStyleOptionFrame, QStyleOptionToolButton,
    QToolButton, QVBoxLayout, QWidget,
)

from . import theme


def tag(text, key):
    label = QLabel(text)
    label.setProperty(key, True)
    return label


def shadow(widget):
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(11)
    effect.setOffset(0, 2)
    effect.setColor(QColor(22, 37, 54, 95))
    widget.setGraphicsEffect(effect)
    return widget


class FadeButton(QToolButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.opacity_effect = QGraphicsOpacityEffect(self)
        self.opacity_effect.setOpacity(1.0)
        self.setGraphicsEffect(self.opacity_effect)
        self.fade = QPropertyAnimation(self.opacity_effect, b"opacity", self)
        self.fade.setDuration(theme.HOVER_DURATION_MS)
        self.fade.setEasingCurve(QEasingCurve.Type.InOutSine)

    def enterEvent(self, event):
        super().enterEvent(event)
        self._fade_to(theme.START_BUTTON_HOVER_OPACITY)

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self._fade_to(1.0)

    def _fade_to(self, opacity):
        self.fade.stop()
        self.fade.setStartValue(self.opacity_effect.opacity())
        self.fade.setEndValue(opacity)
        self.fade.start()


class StartButton(FadeButton):
    def __init__(self):
        super().__init__(objectName="footerLogo")


class HoverButton(QToolButton):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.hover = QVariantAnimation(self)
        self.hover.setDuration(theme.HOVER_DURATION_MS)
        self.hover.setEasingCurve(QEasingCurve.Type.InOutSine)
        self.hover.setStartValue(1.)
        self.hover.setEndValue(1.)
        self.hover.valueChanged.connect(self.update)

    def enterEvent(self, event):
        super().enterEvent(event)
        self._hover_to(theme.START_BUTTON_HOVER_OPACITY)

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self._hover_to(1.)

    def _hover_to(self, end):
        current = self.hover.currentValue()
        self.hover.stop()
        self.hover.setStartValue(current)
        self.hover.setEndValue(end)
        self.hover.start()

    def paintEvent(self, event):
        option = QStyleOptionToolButton()
        self.initStyleOption(option)
        option.state &= ~QStyle.StateFlag.State_MouseOver
        control = QStyle.ComplexControl.CC_ToolButton
        opacity = self.hover.currentValue() if self.isEnabled() else 1.
        with QPainter(self) as painter:
            if opacity == 1.:
                self.style().drawComplexControl(control, option, painter, self)
                return
            # Composite icon and background together. The widget's graphics
            # effect slot is already occupied by the footer drop shadow.
            ratio = self.devicePixelRatioF()
            image = QPixmap(self.size() * ratio)
            image.setDevicePixelRatio(ratio)
            image.fill(Qt.GlobalColor.transparent)
            with QPainter(image) as layer:
                self.style().drawComplexControl(control, option, layer, self)
            painter.setOpacity(opacity)
            painter.drawPixmap(0, 0, image)


class TitleBar(QFrame):
    def __init__(self, window):
        super().__init__(objectName="titleBar")
        self.window = window
        self.drag_origin = None
        self.setFixedHeight(theme.TITLE_HEIGHT)
        row = QHBoxLayout(self)
        row.setContentsMargins(14, 0, 6, 0)
        row.setSpacing(12)
        name = QLabel('<span style="color:white">Plan</span><span style="color:#ff0909">Check</span> <span style="color:white">0.18</span>')
        name.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        name.setObjectName("wordmark")
        row.addWidget(name)
        row.addStretch()
        for icon, title, action in (
            ("minimize", "Minimieren", window.showMinimized),
            ("maximize", "Maximieren oder wiederherstellen", self.toggle),
            ("close", "Schließen", window.close),
        ):
            control = theme.button(icon, role="window", color=theme.WHITE, size=20, tip=title)
            control.setFixedSize(44, 37)
            control.clicked.connect(action)
            row.addWidget(control)
            if icon == "maximize":
                self.maximize = control
            if icon == "close":
                control.setObjectName("closeWindow")

    def toggle(self):
        self.window.showNormal() if self.window.isMaximized() else self.window.showMaximized()
        self.maximize.setIcon(theme.icon("restore" if self.window.isMaximized() else "maximize", theme.WHITE))

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            handle = self.window.windowHandle()
            if not handle or not handle.startSystemMove():
                self.drag_origin = event.globalPosition().toPoint() - self.window.pos()

    def mouseMoveEvent(self, event):
        if self.drag_origin is not None and not self.window.isMaximized():
            self.window.move(event.globalPosition().toPoint() - self.drag_origin)

    def mouseReleaseEvent(self, event):
        self.drag_origin = None


class FilenameField(QLineEdit):
    def __init__(self):
        self.filename = ""
        super().__init__(objectName="filename", readOnly=True)

    def set_path(self, path):
        self.filename = (path.stem if path.suffix.lower() == ".pdf" else path.name) if path else ""
        self._refresh_text()

    def _refresh_text(self):
        option = QStyleOptionFrame()
        self.initStyleOption(option)
        contents = self.style().subElementRect(QStyle.SubElement.SE_LineEditContents, option, self)
        margins = self.textMargins()
        width = max(0, contents.width() - margins.left() - margins.right() - 4)
        self.setText(self.fontMetrics().elidedText(self.filename, Qt.TextElideMode.ElideMiddle, width))
        self.setCursorPosition(0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._refresh_text()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() in (QEvent.Type.FontChange, QEvent.Type.StyleChange):
            self._refresh_text()


class UploadButton(QToolButton):
    """Shade the panel before Qt paints its text and icons."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.shade = QVariantAnimation(self)
        self.shade.setDuration(theme.HOVER_DURATION_MS)
        self.shade.setEasingCurve(QEasingCurve.Type.InOutSine)
        self.shade.setStartValue(0)
        self.shade.setEndValue(round(255 * 0.15))
        self.shade.valueChanged.connect(lambda _: self.update())

    def enterEvent(self, event):
        super().enterEvent(event)
        self.shade.setDirection(QAbstractAnimation.Direction.Forward)
        self.shade.start()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        self.shade.setDirection(QAbstractAnimation.Direction.Backward)
        self.shade.start()

    def paintEvent(self, event):
        super().paintEvent(event)
        alpha = self.shade.currentValue()
        if alpha and not self.property("dropTarget"):
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(0, 30, 65, alpha))
            painter.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 10, 10)
            painter.end()


class FileField(QWidget):
    browse = Signal()

    def __init__(self, title, identifier):
        super().__init__()
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(4)
        column.addWidget(tag(title, "caption"))
        panel = self.panel = UploadButton(objectName=identifier)
        panel.setProperty("role", "fileField")
        panel.setAccessibleName(f"{title} öffnen")
        panel.setToolTip(panel.accessibleName())
        panel.setCursor(Qt.CursorShape.PointingHandCursor)
        panel.clicked.connect(self.browse)
        panel.setFixedHeight(theme.PDF_FIELD_HEIGHT)
        panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        row = QHBoxLayout(panel)
        row.setContentsMargins(12, 0, 7, 0)
        symbol = QLabel()
        symbol.setPixmap(theme.pdf_file_pixmap())
        row.addWidget(symbol)
        self.text = FilenameField()
        self.text.setPlaceholderText("PDF-Datei auswählen")
        self.text.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.text.setAcceptDrops(False)
        row.addWidget(self.text, 1)
        folder = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        folder.setPixmap(theme.icon("folder", size=27).pixmap(27, 27))
        folder.setFixedSize(43, 40)
        row.addWidget(folder)
        for child in (symbol, self.text, folder):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        column.addWidget(panel)

    def set_path(self, path):
        self.text.set_path(path)
        self.panel.setToolTip(path.name if path else self.panel.accessibleName())


class SidebarRow(QFrame):
    activated = Signal()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.cursor().shape() == Qt.CursorShape.PointingHandCursor:
            self.activated.emit()
            event.accept()
        else:
            super().mouseReleaseEvent(event)


class Sidebar(QFrame):
    def __init__(self, title, symbol, result=False, *, footer_control=None):
        super().__init__(objectName="card")
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        column = QVBoxLayout(self)
        column.setContentsMargins(1, 1, 1, 1)
        column.setSpacing(0)
        header = QFrame(objectName="resultHeader" if result else "cardHeader")
        header.setFixedHeight(56 if result else 47)
        head = QHBoxLayout(header)
        head.setContentsMargins(17, 0, 12, 0)
        head.setSpacing(14)
        mark = QLabel()
        mark.setPixmap(theme.icon(symbol, theme.WHITE, 26).pixmap(26, 26))
        head.addWidget(mark)
        self.title = tag(title, "heading")
        head.addWidget(self.title, 1)
        column.addWidget(header)
        if not result:
            line = QFrame(objectName="redRule")
            line.setFixedHeight(theme.LAYER_RULE_HEIGHT)
            column.addWidget(line)
        scroll = self.scroll = QScrollArea()
        scroll.verticalScrollBar().setObjectName("sidebarScrollBar")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.body = QWidget(objectName="rows")
        self.rows = QVBoxLayout(self.body)
        self.rows.setContentsMargins(0 if not result else 8, 7, 0 if not result else 8, 0)
        self.rows.setSpacing(0)
        self.rows.addStretch()
        scroll.setWidget(self.body)
        column.addWidget(scroll, 1)
        ribbon = theme.Ribbon()
        if footer_control is not None:
            footer = QHBoxLayout(ribbon)
            footer.setContentsMargins(10, 0, 0, 0)
            footer.addWidget(footer_control, 0, Qt.AlignmentFlag.AlignVCenter)
            footer.addStretch()
        column.addWidget(ribbon)

    def clear(self):
        while self.rows.count() > 1:
            widget = self.rows.takeAt(0).widget()
            widget.hide()
            widget.setParent(None)
            widget.deleteLater()

    def add(self, *, height=42, action=None):
        frame = SidebarRow()
        if action is not None:
            frame.setCursor(Qt.CursorShape.PointingHandCursor)
            frame.activated.connect(action)
        frame.setProperty("row", True)
        frame.setFixedHeight(height)
        row = QHBoxLayout(frame)
        row.setContentsMargins(12, 1, 11, 1)
        row.setSpacing(8)
        self.rows.insertWidget(self.rows.count() - 1, frame)
        return row


class Switch(QToolButton):
    def __init__(self, label):
        super().__init__()
        self.setCheckable(True)
        self.setFixedSize(53, 31)
        self.setAccessibleName(label)
        self.setToolTip(label)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        track = QRectF(self.rect()).adjusted(1, 2, -1, -2)
        cap_radius = track.height() / 2
        p.setBrush(QColor(theme.CONTROL_RED if self.isChecked() else "#778490"))
        p.drawRoundedRect(track, cap_radius, cap_radius)
        p.setBrush(QColor("white"))
        radius = cap_radius - 3
        x = track.right() - cap_radius if self.isChecked() else track.left() + cap_radius
        p.drawEllipse(QPointF(x, track.center().y()), radius, radius)
        if self.hasFocus():
            p.setPen(QColor("#98c5ff"))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(0, 1, 52, 29), 14, 14)
        p.end()


def divider():
    line = QFrame()
    line.setObjectName("divider")
    line.setFixedSize(1, 37)
    return line


def swatch(color, size=22):
    mark = QFrame()
    mark.setFixedSize(QSize(size, size))
    mark.setStyleSheet(f"background:{color}; border-radius:5px;")
    return mark


class _DropdownJoin(QWidget):
    overlap = 8
    shadow_depth = 2

    def __init__(self, field, popup):
        super().__init__(popup)
        self.field = field
        self.field_image = QPixmap()
        self.setFixedHeight(self.overlap + self.shadow_depth)

    def paintEvent(self, event):
        field = self.field
        origin = field.mapToGlobal(QPoint()) - self.mapToGlobal(QPoint())
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(origin.x(), origin.y(), field.width(), field.height()), 8, 8)
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(theme.WHITE))
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for width, opacity in ((4, 8), (2, 18)):
            painter.setPen(QPen(QColor(21, 33, 47, opacity), width))
            painter.drawPath(shape)
        # Native combo popups are above their parent window. Composite the
        # actual rounded field over the popup at the join.
        painter.setClipPath(shape)
        painter.drawPixmap(origin, self.field_image)
        painter.end()

    def mousePressEvent(self, event):
        self.parentWidget().collapse()
        event.accept()


class _DisplayPopup(QWidget):
    def __init__(self, field, upward):
        super().__init__(field, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.offset = 0
        self.list_clip = QWidget(self)
        self.choices = QListView(self.list_clip, objectName="displayChoices")
        self.choices.setModel(field.model())
        self.choices.setMouseTracking(True)
        self.choices.entered.connect(self.choices.setCurrentIndex)
        self.choices.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.choices.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.choices.viewport().setAutoFillBackground(False)
        self.upward = upward
        self.join = _DropdownJoin(field, self)
        self.slide = QVariantAnimation(self)
        self.slide.setDuration(250)
        self.slide.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.slide.valueChanged.connect(self._slide)
        self.slide.finished.connect(self._finished)

    def reveal(self, anchor):
        self.slide.stop()
        # Keep the seam outside the scrolling list, even on interrupted slides.
        self.move(anchor)
        join_y = self.height() - self.join.height() if self.upward else 0
        self.join.setGeometry(1, join_y, self.width() - 2, self.join.height())
        self.join.update()
        self.list_clip.setGeometry(1, 1 if self.upward else self.join.height(),
                                   self.width() - 2, self.choices.height())
        self.choices.resize(self.list_clip.size())
        self.extent = self.height() - self.join.overlap
        self.slide.setDirection(QAbstractAnimation.Direction.Forward)
        self.slide.setStartValue(self.extent - 1)
        self.slide.setEndValue(0)
        self._slide(self.extent - 1)
        self.show()
        self.slide.start()

    def collapse(self):
        if self.slide.direction() == QAbstractAnimation.Direction.Backward:
            return
        self.slide.setDirection(QAbstractAnimation.Direction.Backward)
        self.slide.start()

    def _finished(self):
        if self.slide.direction() == QAbstractAnimation.Direction.Backward:
            self.parentWidget().hidePopup()

    def _slide(self, offset):
        self.offset = offset if self.upward else -offset
        self.choices.move(0, self.offset)
        if offset:
            self.setMask(QRegion(0, max(0, self.offset), self.width(), self.height() - offset))
        else:
            self.clearMask()
        self.update()

    def hideEvent(self, event):
        self.slide.stop()
        self.clearMask()
        super().hideEvent(event)

    def _over_field(self, event):
        field = self.parentWidget()
        return (event.button() == Qt.MouseButton.LeftButton
                and field.rect().contains(field.mapFromGlobal(event.globalPosition().toPoint())))

    def mousePressEvent(self, event):
        if self._over_field(event):
            self.collapse()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        if self._over_field(event):
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        radius = theme.DISPLAY_POPUP_RADIUS
        bounds = QRectF(self.rect()).translated(0, self.offset).adjusted(.5, .5 if self.upward else -radius,
                                              -.5, radius if self.upward else -.5)
        outline = QPainterPath()
        outline.addRoundedRect(bounds, radius, radius)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setBrush(QColor(theme.WHITE))
        painter.setPen(QPen(QColor("#bcc5cf"), 1))
        painter.drawPath(outline)
        painter.end()


class Dropdown(QComboBox):
    def __init__(self, *, open_upward=False, **kwargs):
        super().__init__(**kwargs)
        self.display_popup = _DisplayPopup(self, open_upward)
        self.setItemDelegate(QStyledItemDelegate(self))
        self.display_popup.installEventFilter(self)
        self.display_popup.choices.installEventFilter(self)
        self.display_popup.choices.clicked.connect(self._select_display_index)

    def mousePressEvent(self, event):
        if (self.display_popup.isVisible()
                and event.button() == Qt.MouseButton.LeftButton):
            self.display_popup.collapse()
            event.accept()
            return
        super().mousePressEvent(event)

    def showPopup(self):
        popup = self.display_popup
        view = popup.choices
        view.ensurePolished()
        view.setFixedHeight(sum(view.sizeHintForRow(row) for row in range(self.count())))
        popup.setFixedSize(self.width(), view.height() + popup.join.height() + 1)
        anchor = self.mapToGlobal(QPoint())
        screen = self.screen().availableGeometry()
        left = max(screen.left(), min(anchor.x(), screen.right() + 1 - popup.width()))
        if popup.upward:
            top = max(anchor.y() + popup.join.overlap - popup.height(), screen.top())
        else:
            top = anchor.y() + self.height() - popup.join.overlap
        popup.join.field_image = self.grab()
        view.setCurrentIndex(self.model().index(self.currentIndex(), self.modelColumn()))
        popup.setAttribute(Qt.WidgetAttribute.WA_NoMouseReplay)
        popup.reveal(QPoint(left, top))
        view.setFocus(Qt.FocusReason.PopupFocusReason)

    def hidePopup(self):
        if self.display_popup is not None:
            self.display_popup.hide()
        super().hidePopup()

    def _select_display_index(self, index):
        if index.isValid():
            self.setCurrentIndex(index.row())
            self.activated.emit(index.row())
            self.textActivated.emit(self.currentText())
            self.hidePopup()

    def eventFilter(self, watched, event):
        popup = getattr(self, "display_popup", None)
        if popup is not None:
            if watched is popup and event.type() == QEvent.Type.Hide:
                super().hidePopup()
            if watched is popup.choices and event.type() == QEvent.Type.KeyPress:
                if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
                    self._select_display_index(popup.choices.currentIndex())
                    return True
                if event.key() == Qt.Key.Key_Escape:
                    self.hidePopup()
                    return True
        return super().eventFilter(watched, event)

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        theme.icon("down", size=18).paint(painter, self.width()-24, (self.height()-18)//2, 18, 18)
        painter.end()


class Check(QCheckBox):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.setFixedSize(23, 23)

    def hitButton(self, position):
        return self.rect().contains(position)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        enabled = self.isEnabled()
        accent = self.property("accent")
        foreground = accent or ("#26323e" if enabled else theme.DISABLED_CONTROL)
        p.setPen(QPen(QColor(foreground), 2))
        p.setBrush(QColor(foreground if self.isChecked() and enabled else "#fafbfc"))
        p.drawRoundedRect(QRectF(3, 3, 17, 17), 2.5, 2.5)
        if self.isChecked():
            p.setPen(QPen(QColor("#ffffff" if enabled else "#8c9ba9"), 2,
                          Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawLine(7, 11, 10, 14)
            p.drawLine(10, 14, 16, 8)
        if self.hasFocus():
            p.setPen(QColor("#517aa9"))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(0, 0, 22, 22)
        p.end()
