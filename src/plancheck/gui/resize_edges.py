"""Invisible resize handles for the frameless main window."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget

_EDGE_WIDTH = 5
_CORNER_WIDTH = 10


class ResizeEdge(QWidget):
    def __init__(self, window, edges, cursor):
        super().__init__(window)
        self.edges = edges
        self.setCursor(cursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def mousePressEvent(self, event):
        handle = self.window().windowHandle()
        if event.button() == Qt.MouseButton.LeftButton and handle and handle.startSystemResize(self.edges):
            event.accept()
        else:
            super().mousePressEvent(event)


def make_resize_edges(window):
    top, bottom, left, right = Qt.Edge.TopEdge, Qt.Edge.BottomEdge, Qt.Edge.LeftEdge, Qt.Edge.RightEdge
    horizontal = Qt.CursorShape.SizeHorCursor
    vertical = Qt.CursorShape.SizeVerCursor
    diagonal = Qt.CursorShape.SizeFDiagCursor
    reverse = Qt.CursorShape.SizeBDiagCursor
    return [
        ResizeEdge(window, edges, cursor)
        for edges, cursor in (
            (top, vertical), (bottom, vertical), (left, horizontal), (right, horizontal),
            (top | left, diagonal), (top | right, reverse),
            (bottom | left, reverse), (bottom | right, diagonal),
        )
    ]


def position_resize_edges(window, handles):
    w, h = window.width(), window.height()
    edge, corner = _EDGE_WIDTH, _CORNER_WIDTH
    positions = (
        (corner, 0, w - 2 * corner, edge), (corner, h - edge, w - 2 * corner, edge),
        (0, corner, edge, h - 2 * corner), (w - edge, corner, edge, h - 2 * corner),
        (0, 0, corner, corner), (w - corner, 0, corner, corner),
        (0, h - corner, corner, corner), (w - corner, h - corner, corner, corner),
    )
    visible = not (window.isMaximized() or window.isFullScreen())
    for handle, bounds in zip(handles, positions):
        handle.setGeometry(*bounds)
        handle.setVisible(visible)
        handle.raise_()
