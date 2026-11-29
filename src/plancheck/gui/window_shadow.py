"""Use the Windows compositor for the frameless main window's edges."""

import sys


def apply_window_shadow(window):
    if sys.platform != "win32":
        return

    from ctypes import POINTER, Structure, WinDLL, byref, c_int, c_long
    from ctypes.wintypes import DWORD, HWND

    class Margins(Structure):
        _fields_ = [(edge, c_int) for edge in ("left", "right", "top", "bottom")]

    try:
        dwm = WinDLL("dwmapi")
    except OSError:
        return

    set_attribute = dwm.DwmSetWindowAttribute
    set_attribute.argtypes = (HWND, DWORD, POINTER(c_int), DWORD)
    set_attribute.restype = c_long
    extend_frame = dwm.DwmExtendFrameIntoClientArea
    extend_frame.argtypes = (HWND, POINTER(Margins))
    extend_frame.restype = c_long

    handle = int(window.winId())
    # A one-pixel non-client edge gives DWM a frame to shadow while Qt
    # continues drawing the full client area, including our title bar.
    edge = int(not window.isMaximized() and not window.isFullScreen())
    policy = c_int(2 if edge else 0)  # DWMNCRP_ENABLED / DWMNCRP_USEWINDOWSTYLE
    set_attribute(handle, 2, byref(policy), 4)  # DWMWA_NCRENDERING_POLICY
    extend_frame(handle, byref(Margins(edge, edge, edge, edge)))
    # Windows 11 defines two radii. Use its larger rounding to approach
    # the card corners and let the compositor preserve the outer shadow.
    corners = c_int(2 if edge else 1)  # DWMWCP_ROUND / DWMWCP_DONOTROUND
    set_attribute(handle, 33, byref(corners), 4)  # DWMWA_WINDOW_CORNER_PREFERENCE
