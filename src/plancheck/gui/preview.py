"""Blattvorschau mit sichtbereichsbezogenem PDFium-Rendering."""

from collections import deque
import os
from time import monotonic_ns
from bisect import bisect_right
from functools import partial
from math import sqrt
from threading import Event

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget

from . import theme
from .backend import DEFAULT_MARK_COLOR, PREVIEW_PIXEL_BUDGET, TileSession, render_overview, render_tiles
from .preview_tiles import TILE_BLEED, TILE_EDGE, TileCache, TileGrid, level_for_scale


class Canvas(QWidget):
    ZOOM_LEVELS = tuple(percent / 100 for percent in (
        *range(30, 100, 10), *range(100, 500, 25),
        *range(500, 1000, 50), *range(1000, 2501, 100),
    ))
    MAX_ZOOM = ZOOM_LEVELS[-1]
    changed = Signal()
    page_changed = Signal()
    failed = Signal(str)
    picked = Signal(object, float)

    def __init__(self, jobs):
        super().__init__()
        self.jobs = jobs
        self.mark_color = DEFAULT_MARK_COLOR
        self.path = None
        self.grayscale = False
        self.selected = None
        self.sizes = ()
        self.index = 0
        self._wheel_delta = 0
        self.zoom = 1.0
        self.center = QPointF(.5, .5)
        self.motion = QPointF()
        self.hand = False
        self.drag = None
        self.tile_cache = TileCache()
        self.cancel_prefetch = Event()
        self.cancel_level = Event()
        self.page_idle = QTimer(self, interval=30000, singleShot=True)
        self.page_idle.timeout.connect(self.release_page)
        self.session = TileSession()
        self.document_revision = 0
        self.page_revision = 0
        self.selection_revision = 0
        self.painted_state = None
        self.rendering = False
        self.retries = 0
        self.trace = deque(maxlen=256) if os.getenv("PLANCHECK_TRACE") == "1" else None
        self.recheck = QTimer(self, interval=750, singleShot=True)
        self.recheck.timeout.connect(self._recover_idle_view)
        self.timer = QTimer(self, interval=40, singleShot=True)
        self.timer.timeout.connect(self._render)
        self.prefetch_timer = QTimer(self, interval=250, singleShot=True)
        self.prefetch_timer.timeout.connect(partial(self._render, prefetch=True))
        self.setMinimumSize(100, 100)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAccessibleName("Planvorschau")

    def set_document(self, path, sizes=(), preserve=False, *, grayscale=False, overview=None):
        self.release_page()
        self.motion = QPointF()
        self.path = path
        self.selected = None
        self.setToolTip("")
        self.grayscale = grayscale
        self.sizes = sizes
        self.index = min(self.index, len(sizes) - 1) if sizes and preserve else 0
        if not preserve:
            self._wheel_delta = 0
            self.zoom, self.center = 1.0, QPointF(.5, .5)
        self.document_revision += 1
        self.tile_cache.clear()
        if overview is not None and overview[0] == self.index:
            key = (self._render_state(),)
            self.tile_cache.put(key, overview[1], {key})
        self.invalidate(immediate=True)
        self.changed.emit()

    def release_page(self):
        self.page_idle.stop()
        previous, self.session = self.session, TileSession()
        previous.retired = True
        if previous.document is not None:
            self.jobs.start(previous.close, lambda *_: None, priority=1)

    def select_object(self, object_path):
        self.selected = object_path
        self.selection_revision += 1
        checks = getattr(object_path, "measurement_checks", ())
        notes = [f"OCR {check.evidence.original or 'ohne Wert'} · plausible Lesart {check.reading}"
                 for check in checks if check.status == "alternative"]
        unclear = sum(check.status not in {"confirmed", "alternative"} for check in checks)
        if unclear:
            notes.append(f"Maßwerte mit offener Prüfung ({unclear})")
        self.setToolTip("\n".join(notes))
        self.invalidate(immediate=True)

    def _record(self, event):
        if self.trace is not None:
            self.trace.append((monotonic_ns(), event, self.document_revision,
                               self.page_revision, self.selection_revision, self.index,
                               self.width(), self.height(), self.zoom, self.isVisible(),
                               self.rendering, self.timer.isActive(), self.recheck.isActive(),
                               self.retries))

    def _recover_idle_view(self):
        self._record("check")
        if not self.sizes or not self.isVisible() or self.jobs.closed:
            return  # showEvent and resizeEvent invalidate again
        if self.rendering or self.timer.isActive():
            self.recheck.start()
            return
        if self.is_sharp():
            self.update()
            return
        if self.retries >= 3:
            self._record("exhausted")
            self.failed.emit("Vorschau unvollständig. Bitte Dokument erneut öffnen.")
            return
        self.retries += 1
        self.recheck.start()
        if self._tile_view(self._rect()) is not None:
            self.timer.start(0)
        self.update()

    def invalidate(self, *, immediate=False):
        self.retries = 0
        self._record("invalidate")
        if self.sizes:
            self.recheck.start()
        else:
            self.recheck.stop()
        self.prefetch_timer.stop()
        self.cancel_prefetch.set()
        # Coalesce a burst without indefinitely postponing visible tiles.
        if immediate or not self.timer.isActive():
            self.timer.start(0 if immediate else 16)
        self.update()

    def _render_state(self, *, unmarked=False):
        mark = 0 if self.selected is None or unmarked else self.selection_revision
        return self.document_revision, self.index, self.grayscale, mark

    @property
    def image(self):
        return self.tile_cache.get((self._render_state(),))

    @property
    def image_region(self):
        if self.image is None or not self.sizes:
            return None
        page = self.sizes[self.index]
        return 0., 0., page.width, page.height

    def _tile_view(self, area):
        if area.isEmpty() or not self.sizes:
            return None
        visible = area.intersected(QRectF(self.rect()))
        if visible.isEmpty():
            return None
        page = self.sizes[self.index]
        desired = area.width() / page.width * self.devicePixelRatioF()
        # Leave headroom for the overview, tile borders and prefetch even
        # on very large displays. One canvas owns one independent budget.
        pixel_limit = self.tile_cache.budget / 12
        screen_pixels = visible.width() * visible.height() * self.devicePixelRatioF()**2
        desired *= min(1., sqrt(pixel_limit / screen_pixels))
        view = ((visible.left()-area.left())/area.width(), (visible.top()-area.top())/area.height(),
                (visible.right()-area.left())/area.width(), (visible.bottom()-area.top())/area.height())
        grid = TileGrid.for_page(page, level_for_scale(desired))
        # Bound the entire visible working set, including padding and
        # both neutral and marked overviews, to avoid cache churn.
        overview_width = min(page.width * 4, 960 * page.width / max(page.width, page.height))
        overview_height = overview_width * page.height / page.width
        tile_budget = self.tile_cache.budget - 8 * (overview_width+1) * (overview_height+1)
        while True:
            boxes = (grid.box(x, y, TILE_BLEED) for x, y in grid.coordinates(view))
            if 4 * sum((c-a)*(d-b) for a, b, c, d in boxes) <= max(4, tile_budget):
                break
            grid = TileGrid.for_page(page, grid.level - 1)
        return grid, view

    def _visible_keys(self, state, grid, view):
        return [(state, grid.level, x, y) for x, y in grid.coordinates(view)]

    def is_sharp(self):
        geometry = self._tile_view(self._rect())
        return geometry is not None and self._is_sharp(self._render_state(), *geometry)

    def _is_sharp(self, state, grid, view):
        return (
            self._overview_covers(self.tile_cache.get((state,)), grid)
            or all(key in self.tile_cache for key in self._visible_keys(state, grid, view))
        )

    @staticmethod
    def _overview_covers(image, grid):
        return image is not None and image.width() >= grid.width and image.height() >= grid.height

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
        self._record("paint")
        p = QPainter(self)
        # The canvas is inset by the card's one-pixel border. Keep its
        # fill inside the same silhouette that casts the card's shadow.
        radius = theme.CARD_RADIUS - 1
        border = QPainterPath()
        border.addRoundedRect(QRectF(self.rect()).adjusted(0, -radius, 0, 0), radius, radius)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillPath(border, QColor("#fcfcfd" if self.path else "#f9fafc"))
        p.setClipPath(border)
        if self.objectName() == "resultPreview":
            p.fillRect(0, 0, self.width(), min(57, self.height()//6), QColor("#edf0f3"))
        rect = self._rect()
        if self.sizes:
            p.fillRect(rect, QColor("white"))
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
            geometry = self._tile_view(rect)
            state = self._render_state()
            if geometry is not None:
                # Keep the last complete frame while a click replaces the
                # mark. The low-resolution overview thickens fine strokes.
                if self._is_sharp(state, *geometry):
                    self.painted_state = state
                elif self.painted_state is not None and self.painted_state[:3] == state[:3]:
                    state = self.painted_state
            overview = self.tile_cache.get((state,))
            if overview is None:
                overview = self.tile_cache.get((self._render_state(unmarked=True),))
            if overview is not None:
                p.drawImage(rect, overview)
            if geometry is not None and not self._overview_covers(overview, geometry[0]):
                grid, view = geometry
                known = [level for level in self.tile_cache.levels(state) if level != grid.level]
                if known:
                    fallback = min(known, key=lambda level: abs(level-grid.level))
                    self._draw_tiles(p, rect, state, TileGrid.for_page(self.sizes[self.index], fallback), view)
                self._draw_tiles(p, rect, state, grid, view)
        else:
            p.setPen(QColor("#627080"))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                       "PDF wird geladen …" if self.path else "PDF-Plan auswählen")
        p.end()

    def _draw_tiles(self, painter, area, state, grid, view):
        dpr = self.devicePixelRatioF()

        def target(box, snap=False):
            x0, y0, x1, y1 = box
            positions = (area.left() + area.width()*x0/grid.width,
                         area.top() + area.height()*y0/grid.height,
                         area.left() + area.width()*x1/grid.width,
                         area.top() + area.height()*y1/grid.height)
            a, b, c, d = (round(value*dpr)/dpr for value in positions) if snap else positions
            return QRectF(a, b, c-a, d-b)

        for x, y in grid.coordinates(view):
            image = self.tile_cache.get((state, grid.level, x, y))
            if image is None:
                continue
            # Paint the padded tile but clip at a shared device-pixel edge.
            # Filtering can still sample the neighbour ink in the padding.
            painter.save()
            painter.setClipRect(target(grid.box(x, y), snap=True), Qt.ClipOperation.IntersectClip)
            painter.drawImage(target(grid.box(x, y, TILE_BLEED)), image)
            painter.restore()

    def _protected_keys(self):
        state = self._render_state()
        keys = {(state,), (self._render_state(unmarked=True),)}
        geometry = self._tile_view(self._rect())
        if geometry is not None:
            keys.update(self._visible_keys(state, *geometry))
        return keys

    def _render(self, *, prefetch=False):
        if self.rendering or not self.sizes or not self.isVisible():
            return
        state = self._render_state()
        page = self.sizes[self.index]
        options = dict(grayscale=self.grayscale, selected=self.selected)
        if self.selected is not None:
            options["mark_color"] = self.mark_color
        overview = (state,)
        needs_overview = overview not in self.tile_cache
        if needs_overview:
            key_list = [overview]
            render = partial(render_overview, self.path, self.index, page, session=self.session, **options)
            priority = 1
        else:
            geometry = self._tile_view(self._rect())
            if geometry is None:
                return
            grid, view = geometry
            if self._overview_covers(self.image, grid):
                return
            visible = self._visible_keys(state, grid, view)
            key_list = [key for key in visible if key not in self.tile_cache][:6]
            priority = 0
            if not key_list:
                if not prefetch:
                    self.prefetch_timer.start()
                    return
                neighbors = [(state, grid.level, x, y) for x, y in grid.coordinates(view, margin=1)]
                # Prefer the leading edge, keeping the existing two-tile limit.
                outside = [key for key in neighbors if key not in visible and key not in self.tile_cache]
                dx, dy = self.motion.x() * grid.width, self.motion.y() * grid.height
                if dx or dy:
                    def trailing(key):
                        x = (key[2] + .5) * TILE_EDGE - grid.width * (view[0] + view[2]) / 2
                        y = (key[3] + .5) * TILE_EDGE - grid.height * (view[1] + view[3]) / 2
                        return x * dx + y * dy <= 0

                    outside.sort(key=trailing)
                key_list = outside[:2]
                priority = -1
            if not key_list:
                return
            boxes = [grid.box(key[2], key[3], TILE_BLEED) for key in key_list]
            # Keep each batch within one PDFium paint. Six disjoint tile
            # paints can cost much more on a dense vector sheet.
            while len(boxes) > 1:
                width = max(box[2] for box in boxes) - min(box[0] for box in boxes)
                height = max(box[3] for box in boxes) - min(box[1] for box in boxes)
                # Do not rasterise a large empty gap between speculative
                # neighbours on opposite sides of a high-zoom viewport.
                useful = sum((x1-x0)*(y1-y0) for x0,y0,x1,y1 in boxes)
                if width * height <= (min(PREVIEW_PIXEL_BUDGET, 2*useful)
                                      if prefetch else PREVIEW_PIXEL_BUDGET):
                    break
                key_list.pop()
                boxes.pop()
            render = partial(render_tiles, self.path, self.index, page, boxes, grid.scale, session=self.session, **options)

        self.page_idle.stop()
        self.rendering = True
        self._record("start")
        if priority < 0 and self.selected is not None:
            cancel = self.cancel_prefetch = Event()
            background = render

            def render():
                return () if cancel.is_set() else background()

        elif priority <= 0 or (needs_overview and self.selected is None):
            cancel = Event()
            if priority < 0:
                self.cancel_prefetch = cancel
            elif priority == 0:
                self.cancel_level = cancel
            session = self.session
            background = render

            def render():
                session.cancel = cancel
                try:
                    return () if cancel.is_set() else background()
                except InterruptedError:
                    if not (cancel.is_set() or session.retired):
                        raise
                    return ()
                finally:
                    session.cancel = None

        def ready(images, error):
            self.rendering = False
            self._record("ready" if error is None else "error")
            self.page_idle.start()
            current = self._render_state()
            valid = state[0] == current[0] and (state[3] == 0 or state == current)
            if valid and error is None and images:
                protected = self._protected_keys()
                for key, image in zip(key_list, (images,) if needs_overview else images):
                    self.tile_cache.put(key, image, protected)
                self.update()
            elif error is not None and state == current:
                self.recheck.stop()
                self.failed.emit(str(error))
                return
            if not self.timer.isActive() and (priority >= 0 or state != current or not self.is_sharp()):
                self.timer.start(0)

        self.jobs.start(render, ready, priority=priority)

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
            self.release_page()
            self.page_revision += 1
            self.selected = None
            self.setToolTip("")
        zooming_out = zoom < self.zoom
        self.motion = center - self.center if zoom == self.zoom and new_index == old else QPointF()
        self.zoom = self.ZOOM_LEVELS[max(0, bisect_right(self.ZOOM_LEVELS, zoom) - 1)]
        self.center = QPointF(max(0, min(1, center.x())), max(0, min(1, center.y())))
        # A previous level can affect antialiased edge pixels even under
        # complete tiles. Only skip it if the overview alone covers the target.
        if zooming_out and self.rendering and self.image is not None:
            geometry = self._tile_view(self._rect())
            if geometry and self._overview_covers(self.image, geometry[0]):
                self.cancel_level.set()
        self.invalidate(immediate=new_index != old)
        if new_index != old:
            self.page_changed.emit()
        if notify:
            self.changed.emit()

    def step_zoom(self, direction, position=None):
        if direction * self._wheel_delta < 0:
            self._wheel_delta = 0
        self._wheel_delta += round(direction * 120)
        steps = int(self._wheel_delta / 120)
        self._wheel_delta -= steps * 120
        if not steps:
            if not self.timer.isActive():
                self.timer.start(16)
            return
        center = QPointF(self.center)
        index = self.ZOOM_LEVELS.index(self.zoom) + steps
        target = self.ZOOM_LEVELS[max(0, min(len(self.ZOOM_LEVELS) - 1, index))]
        if target == self.zoom:
            return
        rect = self._rect()
        if position is not None and rect.width() > 0:
            ratio = 1 - self.zoom / target
            center += QPointF((position.x() - self.width()/2) * ratio / rect.width(),
                              (position.y() - self.height()/2) * ratio / rect.height())
        self.set_view(target, center)

    def fit(self):
        self._wheel_delta = 0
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
        delta = event.angleDelta().y() or event.pixelDelta().y()
        if self.sizes and delta:
            self.step_zoom(delta / 120, event.position())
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
        elif event.button() == Qt.MouseButton.LeftButton and not self.hand and self.sizes and (self.image is not None
                or (self._render_state(unmarked=True),) in self.tile_cache):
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
