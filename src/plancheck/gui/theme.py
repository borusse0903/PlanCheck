"""Zentrale Gestaltung für beide Ansichten von PlanCheck 0.4."""

from functools import lru_cache
from math import cos, pi, sin
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QFrame, QToolButton

INK = "#11171d"
DISABLED_CONTROL = "#aeb9c4"
WHITE = "#ffffff"
DIALOG_BACKGROUND = "#f0f3f6"
RED = "#f20000"
FONT = "Segoe UI"
TITLE_HEIGHT = 50
CARD_RADIUS = 13
PDF_FIELD_HEIGHT = 55
FOOTER_HEIGHT = 81
FOOTER_DIVIDER_HEIGHT = 1
START_BUTTON_SIZE = 64
START_BUTTON_HOVER_OPACITY = 0.6
HOVER_DURATION_MS = 300
FOOTER_TOOL_SIZE = 48
LAYER_MASTER_RED = "#e60000"
LAYER_RULE_RED = "#e90000"
LAYER_RULE_HEIGHT = 5

DARK = "qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #505a65,stop:.25 #303943,stop:1 #111820)"
LIGHT = "qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #ffffff,stop:.6 #fcfcfd,stop:1 #dce1e7)"
ACCENT = "qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #ff150e,stop:.38 #e90000,stop:1 #a40000)"
CONTROL_RED = "#c52e32"
CONTROL_RED_GRADIENT = f"qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 {CONTROL_RED},stop:1 #9f2429)"
DISPLAY_POPUP_RADIUS = 7

STYLESHEET = f"""
QWidget {{ color:{INK}; font-family:"{FONT}","Arial"; font-size:14px; }}
QWidget#shell {{ background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #dbe1e8,stop:.47 #fbfcfd,stop:1 #c5cdd6); }}
QWidget#filebar {{ background:qlineargradient(x1:0,y1:0,x2:.8,y2:1,stop:0 #f6f8fb,stop:.6 #e6eaf0,stop:1 #cbd2dc); border-bottom:2px solid white; }}
QFrame#card {{ background:white; border:1px solid #a9b3bf; border-radius:{CARD_RADIUS}px; }}
QFrame#titleBar {{ background:{DARK}; border-bottom:1px solid #cbd3dc; }}
QFrame#cardHeader {{ background:{DARK}; border-top-left-radius:12px; border-top-right-radius:12px; }}
QFrame#resultHeader {{ background:{ACCENT}; border-top-left-radius:12px; border-top-right-radius:12px; }}
QLabel[heading="true"] {{ color:white; font-size:23px; font-weight:700; }}
QLabel[caption="true"] {{ font-size:21px; font-weight:700; }}
QLabel[toolbar="true"] {{ color:white; font-size:18px; font-weight:600; }}
QToolButton, QPushButton {{ border:1px solid #c1c9d3; border-radius:9px; background:{LIGHT}; padding:4px 9px; font-weight:650; }}
QToolButton:hover, QPushButton:hover {{ background:#e6ebf1; }}
QToolButton:focus-visible, QPushButton:focus-visible, QComboBox:focus-visible {{ border:2px solid #517aa9; }}
QToolButton:disabled, QPushButton:disabled {{ color:#65707b; }}
QToolButton[role="mode"]:checked {{ color:white; border:1px solid #fd3531; background:{ACCENT}; }}
QToolButton[role="mode"]:checked:hover {{ background:#d00000; }}
QToolButton[role="red"], QToolButton[role="viewTool"]:checked {{
    color:white; border:1px solid #d05053; background:{CONTROL_RED_GRADIENT};
}}
QToolButton[role="red"]:hover, QToolButton[role="viewTool"]:checked:hover {{ background:{CONTROL_RED}; }}
QToolButton[role="red"]:disabled {{ background:#984945; border-color:#9d5350; color:#e8dede; }}
QToolButton[role="plain"], QToolButton[role="window"] {{ border:0; background:transparent; padding:1px; }}
QToolButton[role="plain"]:hover {{ background:#e7ecf2; }}
QToolButton[role="window"]:hover {{ background:#59636e; }}
QToolButton#closeWindow:hover {{ background:#d02020; }}
QToolButton[role="outline"] {{ background:transparent; color:white; border:1px solid #eef2f5; }}
QToolButton[role="outline"]:hover {{ background:#424b55; }}
QToolButton[role="fileField"] {{ background:{LIGHT}; border:1px solid #b4becb; border-radius:11px; padding:0; }}
QToolButton[role="fileField"][dropTarget="true"] {{ background:#e7ecf2; }}
QToolButton[role="fileField"]:focus-visible {{ border-color:#517aa9; }}
QLineEdit#filename {{ background:transparent; border:0; padding:0; font-size:20px; font-weight:650; }}
/* The luminance picker paints its pointer margin using the child window color. */
QColorDialog#changeColorDialog QWidget {{ background-color:{DIALOG_BACKGROUND}; }}
QColorDialog#changeColorDialog QPushButton {{ background:{LIGHT}; }}
QColorDialog#changeColorDialog QPushButton:hover {{ background:#e6ebf1; }}
QColorDialog#changeColorDialog QLineEdit, QColorDialog#changeColorDialog QSpinBox {{
    background:{WHITE}; color:{INK};
}}
QFrame#pill {{ background:{LIGHT}; border:1px solid #aeb7c2; border-radius:16px; }}
QToolButton[role="pill"] {{ border-radius:14px; background:{LIGHT}; padding:1px; }}
QLabel#zoom {{ font-size:20px; font-weight:750; }}
QComboBox {{ background:{LIGHT}; border:1px solid #bcc5cf; border-radius:8px; min-height:30px; padding:2px 10px; font-weight:700; }}
QComboBox#planColors, QComboBox#displayMode {{ combobox-popup: 0; }}
QComboBox#planColors QAbstractItemView {{ outline: 0; }}
QComboBox::drop-down {{ border:0; width:25px; }}
QComboBoxPrivateContainer {{ background:{WHITE}; }}
QComboBox QAbstractItemView {{
    background:{WHITE}; color:{INK}; border:1px solid #bcc5cf;
    selection-background-color:#dce4ee; selection-color:{INK};
}}
QComboBox QAbstractItemView::item {{ min-height:26px; padding:2px 8px; }}
QComboBox QAbstractItemView::item:selected {{ background:#dce4ee; color:{INK}; }}
QListView#displayChoices {{ outline:0; border:0; background:transparent; color:{INK}; font-weight:700; }}
QListView#displayChoices::item {{ min-height:26px; padding:2px 8px; }}
QListView#displayChoices::item:selected {{ background:#dce4ee; color:{INK}; }}
QScrollArea, QWidget#rows {{ background:transparent; border:0; }}
QScrollBar#sidebarScrollBar:vertical {{ width:12px; margin:0; border:0; background:#edf0f3; }}
QScrollBar#sidebarScrollBar::handle:vertical {{ min-height:24px; background:#69747f; }}
QScrollBar#sidebarScrollBar::handle:vertical:hover {{ background:#4e5b68; }}
QScrollBar#sidebarScrollBar::add-line:vertical, QScrollBar#sidebarScrollBar::sub-line:vertical {{ height:0; border:0; background:transparent; }}
QScrollBar#sidebarScrollBar::add-page:vertical, QScrollBar#sidebarScrollBar::sub-page:vertical {{ background:transparent; }}
QFrame[row="true"] {{ border:0; border-bottom:1px solid #edf0f3; background:rgba(255,255,255,130); }}
QFrame[row="true"]:hover {{ background:#e7ebf0; }}
QFrame[row="true"][layerHighlighted="true"] {{ background:#fff0f0; }}
QToolButton[role="mode"][highlighted="true"]:checked {{ background:#fff0f0; border-color:#e60000; }}
QFrame[row="true"][selected="true"] {{ background:#ebeff2; border-radius:8px; }}
QLabel[strong="true"] {{ font-size:18px; font-weight:700; }}
QCheckBox {{ spacing:6px; }}
QCheckBox::indicator {{ width:16px;height:16px;border:2px solid #29323b;border-radius:3px;background:white; }}
QCheckBox::indicator:checked {{ background:#28333e;border-color:#28333e; }}
QLabel#status {{ color:#eef1f4; font-size:13px; }}
QDialog {{ background:{DIALOG_BACKGROUND}; }}
"""


def font(size, bold=False):
    result = QFont(FONT)
    result.setPixelSize(size)
    result.setBold(bold)
    return result


def tint(color):
    return QColor(color)


def application_icon():
    return QIcon(str(Path(__file__).with_name("assets") / "plancheck.ico"))


def _stronger_asset(filename, size, *, fringe_opacity=0.22):
    source = QPixmap(str(Path(__file__).with_name("assets") / filename))
    if source.isNull():
        return source
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    left, top = (size - source.width()) // 2, (size - source.height()) // 2
    # Give the original contour a light one-pixel fringe at toolbar size.
    painter.setOpacity(fringe_opacity)
    for x, y in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        painter.drawPixmap(left + x, top + y, source)
    painter.setOpacity(1)
    painter.drawPixmap(left, top, source)
    painter.end()
    return pixmap


def hand_tool_icon():
    hand = QIcon()
    for filename, state in (("hand.png", QIcon.State.Off), ("hand-active.png", QIcon.State.On)):
        hand.addPixmap(_stronger_asset(filename, 25), QIcon.Mode.Normal, state)
    return hand


def pdf_file_pixmap():
    pixmap = _stronger_asset("pdf.png", 28, fringe_opacity=0.36)
    return icon("pdf", RED, 28).pixmap(28, 28) if pixmap.isNull() else pixmap


def icon(name, color=INK, size=23):
    # QIcon detaches on modification. Share immutable drawing data, not
    # mutable icon instances, between controls in a layer list.
    if isinstance(color, str):
        return QIcon(_cached_icon(name, color, size))
    return _paint_icon(name, color, size)


@lru_cache(maxsize=64)
def _cached_icon(name, color, size):
    return _paint_icon(name, color, size)


def _paint_icon(name, color, size):
    pixmap = QPixmap(size * 2, size * 2)
    pixmap.setDevicePixelRatio(2)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.scale(size / 24, size / 24)
    pen = QPen(tint(color), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)

    def line(*points):
        painter.drawPolyline(QPolygonF([QPointF(*point) for point in points]))

    def polygon(*points):
        painter.setBrush(tint(color))
        painter.drawPolygon(QPolygonF([QPointF(*point) for point in points]))
        painter.setBrush(Qt.BrushStyle.NoBrush)

    def rect(x, y, width, height, radius=1):
        painter.drawRoundedRect(QRectF(x, y, width, height), radius, radius)

    if name in {"plus", "minus", "minimize"}:
        line((5, 12), (19, 12))
        if name == "plus":
            line((12, 5), (12, 19))
    elif name in {"maximize", "restore"}:
        rect(5, 5, 14, 14, 0.5)
        if name == "restore":
            line((8, 3), (21, 3), (21, 16))
    elif name == "close":
        line((5, 5), (19, 19))
        line((19, 5), (5, 19))
    elif name == "folder":
        line((3, 20), (3, 5), (9, 5), (12, 8), (21, 8), (21, 20), (3, 20))
    elif name == "pdf":
        line((4, 22), (4, 2), (15, 2), (20, 7), (20, 22), (4, 22))
        line((15, 2), (15, 7), (20, 7))
        line((7, 18), (10, 15), (13, 9), (13, 12), (16, 16), (18, 17), (13, 16), (7, 18))
    elif name == "swap":
        line((3, 7), (21, 7), (17, 3))
        line((21, 7), (17, 11))
        line((21, 17), (3, 17), (7, 13))
        line((3, 17), (7, 21))
    elif name == "play":
        polygon((5, 2), (22, 12), (5, 22))
    elif name == "pointer":
        polygon((5, 2), (21, 14), (14, 14), (17, 21), (14, 22), (10, 15), (6, 19))
    elif name == "hand":
        line((7, 20), (4, 15), (4, 12), (6, 12), (8, 15), (8, 5), (10, 4), (11, 5),
             (11, 11), (11, 3), (13, 2), (14, 4), (14, 11), (14, 5), (16, 4), (17, 6),
             (17, 12), (18, 7), (20, 8), (20, 15), (17, 21), (10, 22), (7, 20))
    elif name == "fit":
        for a, b, c in [((3, 8), (3, 3), (8, 3)), ((16, 3), (21, 3), (21, 8)),
                        ((3, 16), (3, 21), (8, 21)), ((16, 21), (21, 21), (21, 16))]:
            line(a, b, c)
    elif name in {"eye", "eye-off", "eye-mixed"}:
        path = QPainterPath(QPointF(2, 12))
        path.quadTo(12, 0, 22, 12)
        path.quadTo(12, 24, 2, 12)
        painter.drawPath(path)
        if name != "eye-mixed":
            painter.drawEllipse(QPointF(12, 12), 3, 3)
        if name == "eye-off":
            line((4, 3), (20, 21))
    elif name == "trash":
        rect(6, 7, 12, 14)
        line((4, 6), (20, 6))
        line((9, 6), (9, 3), (15, 3), (15, 6))
        for x in (10, 14):
            line((x, 10), (x, 17))
    elif name == "layers":
        line((2, 7), (12, 2), (22, 7), (12, 12), (2, 7))
        line((2, 12), (12, 17), (22, 12))
        line((2, 17), (12, 22), (22, 17))
    elif name in {"gear", "target"}:
        painter.drawEllipse(QPointF(12, 12), 7, 7)
        painter.drawEllipse(QPointF(12, 12), 2.6, 2.6)
        count = 8 if name == "gear" else 4
        for i in range(count):
            angle = i * 2 * pi / count
            line((12 + 7 * cos(angle), 12 + 7 * sin(angle)), (12 + 10 * cos(angle), 12 + 10 * sin(angle)))
    elif name == "arrow-left":
        line((20, 12), (4, 12), (10, 6))
        line((4, 12), (10, 18))
    elif name == "download":
        line((12, 3), (12, 17), (6, 11))
        line((12, 17), (18, 11))
        line((4, 21), (20, 21))
    elif name == "eyedropper":
        line((12, 5), (3, 5), (3, 17), (21, 17), (21, 12))
        line((8, 21), (16, 21))
        polygon((16, 5), (20, 2), (22, 4), (19, 8))
        line((15, 6), (18, 9))
        line((16, 7), (10, 13), (10, 15), (12, 15), (18, 9))
    elif name == "refresh":
        painter.drawArc(QRectF(4, 4, 16, 16), 28 * 16, 290 * 16)
        line((19, 3), (20, 9), (15, 9))
    elif name == "link":
        painter.translate(12, 12)
        painter.rotate(-45)
        rect(-11, -4, 10, 8, 3)
        rect(1, -4, 10, 8, 3)
        line((-4, 0), (4, 0))
    elif name in {"left", "right", "down"}:
        if name == "left":
            line((15, 5), (8, 12), (15, 19))
        elif name == "right":
            line((9, 5), (16, 12), (9, 19))
        else:
            line((5, 9), (12, 16), (19, 9))
    painter.end()
    result = QIcon(pixmap)
    if color == DISABLED_CONTROL:
        result.addPixmap(pixmap, QIcon.Mode.Disabled)
    return result


def button(symbol, label="", *, role="", color=INK, size=22, tip="", button_type=QToolButton):
    from PySide6.QtCore import QSize

    result = button_type()
    result.setIcon(icon(symbol, color, size))
    result.setIconSize(QSize(size, size))
    result.setText(label)
    result.setToolButtonStyle(
        Qt.ToolButtonStyle.ToolButtonTextBesideIcon if label else Qt.ToolButtonStyle.ToolButtonIconOnly
    )
    result.setProperty("role", role)
    result.setToolTip(tip or label)
    result.setAccessibleName(tip or label)
    result.setCursor(Qt.CursorShape.PointingHandCursor)
    return result


class FooterBar(QFrame):
    def paintEvent(self, event):
        painter = QPainter(self)
        gradient = QLinearGradient(0, FOOTER_DIVIDER_HEIGHT, 0, self.height())
        for offset, color in ((0, "#747e89"), (.28, "#39434e"), (1, "#10171f")):
            gradient.setColorAt(offset, tint(color))
        painter.fillRect(self.rect(), gradient)
        painter.setPen(tint("#cbd3dc"))
        painter.drawLine(0, 0, self.width(), 0)
        painter.end()


class Ribbon(QFrame):
    def __init__(self):
        super().__init__()
        self.setFixedHeight(47)
        self.svg = QSvgRenderer(str(Path(__file__).with_name("assets") / "sidebar-ribbon.svg"), self)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        # Match the card's fixed corner radius at every sidebar width.
        clip = QPainterPath(QPointF(0, 0))
        clip.lineTo(w, 0)
        clip.lineTo(w, h - 10)
        clip.quadTo(w, h, w - 11, h)
        clip.lineTo(0, h)
        clip.closeSubpath()
        painter.setClipPath(clip)
        self.svg.render(painter, QRectF(0, 0, w, h))

STYLESHEET += """
QLabel#wordmark { font-size:28px; font-weight:800; }
QToolButton#compareButton { font-size:25px; padding:5px 14px; }
QToolButton#saveResult { font-size:21px; padding:6px 9px 6px 19px; }
QToolButton#backToComparison { font-size:21px; padding:6px 14px; }
QToolButton#compareButton[compact="true"] { font-size:17px; padding:4px 5px; }
QToolButton#saveResult[compact="true"] { font-size:16px; padding:4px 1px 4px 9px; }
QToolButton#backToComparison[compact="true"] { font-size:16px; padding:4px 6px; }
QFrame#divider { background:#e0e7ed; }
QFrame#markFilters { background:#f8fafb; border:1px solid #c3ccd6; border-radius:9px; }
"""

STYLESHEET += f"""
QToolButton#footerLogo {{ padding:0; border:0; border-radius:0; background:transparent; }}
QToolButton#footerLogo:hover, QToolButton#footerLogo:pressed {{ background:transparent; }}
QToolButton#footerLogo:focus {{ border:1px solid #a4bfdc; }}
QFrame#redRule {{ background:{LAYER_RULE_RED}; }}
QMenu#startMenu {{ background:{DARK}; border:0; border-bottom:{LAYER_RULE_HEIGHT}px solid {LAYER_RULE_RED}; border-top-left-radius:12px;
    border-top-right-radius:12px; padding:6px 5px {4 + LAYER_RULE_HEIGHT}px; }}
QMenu#startMenu::item {{ padding:8px 20px; color:white; }}
QMenu#startMenu::item:selected {{ background:#59636e; border-radius:5px; }}
QMenu#startMenu::item:disabled {{ color:#c1cbd5; }}
"""
