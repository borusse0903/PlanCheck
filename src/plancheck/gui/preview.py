"""Blattvorschau mit sichtbereichsbezogenem PDFium-Rendering."""

from functools import partial

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from . import theme
from .backend import render_region


class Canvas(QWidget):
    changed = Signal()
    page_changed = Signal()
    failed = Signal(str)
    picked = Signal(object, float)

    def __init__(self, jobs):
        super().__init__()
        self.jobs = jobs
        self.path = None
        self.grayscale = False
        self.selected = None
        self.sizes = ()
        self.index = 0
        self.zoom = 1.0
        self.center = QPointF(.5, .5)
        self.hand = False
        self.drag = None
        self.image = None
        self.image_region = None
        self.revision = 0
        self.rendering = False
        self.timer = QTimer(self, interval=40, singleShot=True)
        self.timer.timeout.connect(self._render)
        self.setMinimumSize(100, 100)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAccessibleName("Planvorschau")

    def set_document(self, path, sizes=(), preserve=False, *, grayscale=False):
        self.path = path
        self.selected = None
        self.setToolTip("")
        self.grayscale = grayscale
        self.sizes = sizes
        self.index = min(self.index, len(sizes) - 1) if sizes and preserve else 0
        if not preserve:
            self.zoom, self.center = 1.0, QPointF(.5, .5)
        self.invalidate(clear=True)
        self.changed.emit()

    def select_object(self, object_path):
        self.selected = object_path
        checks = getattr(object_path, "measurement_checks", ())
        notes = [f"OCR {check.evidence.original or 'ohne Wert'} · plausible Lesart {check.reading}"
                 for check in checks if check.status == "alternative"]
        unclear = sum(check.status not in {"confirmed", "alternative"} for check in checks)
        if unclear:
            notes.append(f"Maßwerte mit offener Prüfung ({unclear})")
        self.setToolTip("\n".join(notes))
        self.invalidate()

    def invalidate(self, clear=False):
        self.revision += 1
        if clear:
            self.image = self.image_region = None
        self.timer.start()
        self.update()

    def _rect(self):
        if not self.sizes:
            return QRectF()
        page = self.sizes[self.index]
        padding = 88 if self.objectName() == "resultPreview" else 38
        factor = min(max(1, self.width() - 42) / page.width, max(1, self.height() - padding) / page.height)
        width, height = page.width * factor * self.zoom, page.height * factor * self.zoom
        return QRectF(self.width()/2 - self.center.x()*width,
                      self.height()/2 - self.center.y()*height, width, height)

    def paintEvent(self, event):
        p = QPainter(self)
        border = QPainterPath()
        border.addRoundedRect(QRectF(self.rect()).adjusted(0, -12, 0, 0), 11, 11)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setClipPath(border)
        p.fillRect(self.rect(), QColor("#fcfcfd" if self.path else "#f9fafc"))
        if self.objectName() == "resultPreview":
            p.fillRect(0, 0, self.width(), min(57, self.height()//6), QColor("#edf0f3"))
        rect = self._rect()
        if self.sizes:
            p.fillRect(rect, QColor("white"))
            if self.image is not None:
                x, y, w, h = self.image_region
                size = self.sizes[self.index]
                factor = rect.width() / size.width
                target = QRectF(rect.x() + x * factor, rect.y() + y * factor, w * factor, h * factor)
                p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                p.drawImage(target, self.image)
        else:
            p.setPen(QColor("#627080"))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                       "PDF wird geladen …" if self.path else "PDF-Plan auswählen")
        p.end()

    def _render(self):
        if self.rendering or not self.sizes or not self.isVisible():
            return
        area = self._rect()
        visible = area.intersected(QRectF(self.rect()).adjusted(-45, -45, 45, 45))
        if visible.isEmpty():
            return
        page = self.sizes[self.index]
        factor = area.width() / page.width
        region = ((visible.x() - area.x()) / factor, (visible.y() - area.y()) / factor,
                  visible.width() / factor, visible.height() / factor)
        revision = self.revision
        self.rendering = True

        def ready(image, error):
            self.rendering = False
            if revision != self.revision:
                self.timer.start()
                return
            if error is not None:
                self.failed.emit(str(error))
                return
            self.image, self.image_region = image, region
            self.update()

        self.jobs.start(partial(render_region, self.path, self.index, page, region,
                                factor * self.devicePixelRatioF(), grayscale=self.grayscale,
                                selected=self.selected), ready)

    def resizeEvent(self, event):
        self.invalidate()

    def showEvent(self, event):
        self.invalidate()

    def set_view(self, zoom, center, index=None, *, notify=True):
        if index is not None and self.sizes:
            new_index = max(0, min(index, len(self.sizes) - 1))
        else:
            new_index = self.index
        old = self.index
        self.index = new_index
        if new_index != old:
            self.selected = None
            self.setToolTip("")
        self.zoom = max(.35, min(16, zoom))
        self.center = QPointF(max(0, min(1, center.x())), max(0, min(1, center.y())))
        self.invalidate(clear=new_index != old)
        if new_index != old:
            self.page_changed.emit()
        if notify:
            self.changed.emit()

    def step_zoom(self, direction, position=None):
        center = QPointF(self.center)
        target = max(.35, min(16, self.zoom * (1.25 if direction > 0 else .8)))
        rect = self._rect()
        if position is not None and rect.width() > 0:
            ratio = 1 - self.zoom / target
            center += QPointF((position.x() - self.width()/2) * ratio / rect.width(),
                              (position.y() - self.height()/2) * ratio / rect.height())
        self.set_view(target, center)

    def fit(self):
        self.set_view(1, QPointF(.5, .5))

    def focus_rect(self, page, bounds):
        if not self.sizes or page >= len(self.sizes):
            return
        size = self.sizes[page]
        x0, y0, x1, y1 = bounds
        scale = size.user_unit * 25.4 / 72
        width, height = size.width * scale, size.height * scale
        zoom = min(6, .52 * min(width / max(x1 - x0, 1), height / max(y1 - y0, 1)))
        self.set_view(max(1, zoom), QPointF((x0+x1) / (2*width), 1 - (y0+y1) / (2*height)), page)

    def set_hand(self, active):
        self.hand = active
        self.setCursor(Qt.CursorShape.OpenHandCursor if active else Qt.CursorShape.ArrowCursor)

    def wheelEvent(self, event):
        if self.sizes and event.angleDelta().y():
            self.step_zoom(event.angleDelta().y(), event.position())
            event.accept()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.MiddleButton or (
            self.hand and event.button() == Qt.MouseButton.LeftButton
        ):
            self.drag = event.position()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()

    def mouseMoveEvent(self, event):
        if self.drag is not None:
            rect = self._rect()
            if rect.width() > 0:
                delta = self.drag - event.position()
                self.set_view(self.zoom, self.center + QPointF(delta.x()/rect.width(), delta.y()/rect.height()))
            self.drag = event.position()

    def mouseReleaseEvent(self, event):
        if self.drag is not None:
            self.drag = None
            self.set_hand(self.hand)
        elif event.button() == Qt.MouseButton.LeftButton and not self.hand and self.sizes and self.image is not None:
            rect = self._rect()
            position = event.position()
            if rect.contains(position):
                point = ((position.x() - rect.x()) / rect.width(), (position.y() - rect.y()) / rect.height())
                self.picked.emit(point, self.sizes[self.index].width * 6 / rect.width())
            else:
                self.picked.emit(None, 0.0)


class Preview(QFrame):
    def __init__(self, jobs, title):
        super().__init__()
        self.setObjectName("card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(1, 1, 1, 1)
        layout.setSpacing(0)
        header = QFrame(objectName="cardHeader")
        header.setFixedHeight(theme.TITLE_HEIGHT)
        controls = QHBoxLayout(header)
        controls.setContentsMargins(16, 4, 11, 4)
        controls.setSpacing(8)
        heading = QLabel(title)
        heading.setProperty("heading", True)
        controls.addWidget(heading, 1)
        self.canvas = Canvas(jobs)
        self.pages = QWidget()
        page_controls = QHBoxLayout(self.pages)
        page_controls.setContentsMargins(0, 0, 0, 0)
        page_controls.setSpacing(3)
        previous = theme.button("left", role="outline", color=theme.WHITE, size=15, tip="Vorheriges Blatt")
        following = theme.button("right", role="outline", color=theme.WHITE, size=15, tip="Nächstes Blatt")
        self.page_label = QLabel()
        self.page_label.setProperty("toolbar", True)
        previous.clicked.connect(lambda: self.canvas.set_view(self.canvas.zoom, self.canvas.center, self.canvas.index-1))
        following.clicked.connect(lambda: self.canvas.set_view(self.canvas.zoom, self.canvas.center, self.canvas.index+1))
        for widget in (previous, self.page_label, following):
            page_controls.addWidget(widget)
        controls.addWidget(self.pages)
        self.pages.hide()
        pill = QFrame(objectName="pill")
        steps = QHBoxLayout(pill)
        steps.setContentsMargins(0, 0, 0, 0)
        steps.setSpacing(0)
        self.zoom = QLabel("100 %", objectName="zoom")
        self.zoom.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.zoom.setMinimumWidth(69)
        for direction, symbol in [(-1, "minus"), (1, "plus")]:
            item = theme.button(symbol, role="pill", size=19, tip="Verkleinern" if direction < 0 else "Vergrößern")
            item.setFixedSize(QSize(36, 31))
            item.clicked.connect(lambda checked=False, step=direction: self.canvas.step_zoom(step))
            steps.addWidget(item)
            if direction < 0:
                steps.addWidget(self.zoom)
        controls.addWidget(pill)
        layout.addWidget(header)
        layout.addWidget(self.canvas, 1)
        self.canvas.changed.connect(self._update_controls)

    def _update_controls(self):
        self.zoom.setText(f"{round(self.canvas.zoom*100)} %")
        self.pages.setVisible(len(self.canvas.sizes) > 1)
        self.page_label.setText(f"{self.canvas.index+1}/{len(self.canvas.sizes)}")
