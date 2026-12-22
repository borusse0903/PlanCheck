"""Invisible resize handles for the frameless main window."""

from ctypes import Structure, c_int, c_uint, c_void_p

from PySide6.QtCore import QCoreApplication, QEvent, Qt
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


class WindowPos(Structure):
    _fields_ = [("hwnd", c_void_p), ("after", c_void_p),
                ("x", c_int), ("y", c_int), ("cx", c_int), ("cy", c_int),
                ("flags", c_uint)]


def handle_windows_resize(window, message):
    """Keep the previous client image from following the opposite edge."""
    from ctypes.wintypes import MSG

    msg = MSG.from_address(int(message))
    if window._interactive_resize and msg.message in (0x0214, 0x0232):
        # Finish pending paint before the next sizing step or release.
        QCoreApplication.sendPostedEvents(window, QEvent.Type.UpdateRequest)
    if msg.message == 0x0214:  # WM_SIZING, WMSZ_LEFT through WMSZ_BOTTOMRIGHT
        window._interactive_resize = 1 <= msg.wParam <= 8
    elif msg.message == 0x0232:  # WM_EXITSIZEMOVE
        window._interactive_resize = False
    elif msg.message == 0x0046 and window._interactive_resize and msg.lParam:
        # WM_WINDOWPOSCHANGING carries a writable WINDOWPOS.
        pos = WindowPos.from_address(msg.lParam)
        if not pos.flags & 0x0001:  # SWP_NOSIZE excludes pure moves
            pos.flags |= 0x0100  # SWP_NOCOPYBITS
