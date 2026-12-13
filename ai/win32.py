"""Accès Win32 minimal : fenêtre du jeu, capture d'écran, clavier, souris.

Utilisé quand le jeu tourne nativement sous Windows (`local/launch.py`). Dans
le conteneur Linux, `ai/screen.py` et `ai/control.py` passent par X11
(`xdotool`, ImageMagick) et n'importent pas ce module.
"""

import ctypes
import time
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

SRCCOPY = 0x00CC0020
CAPTUREBLT = 0x40000000
DIB_RGB_COLORS = 0
PW_RENDERFULLCONTENT = 2
KEYEVENTF_KEYUP = 0x0002
SW_RESTORE = 9
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004

# Noms de touches de ai/config.py → codes virtuels Windows.
VK = {
    "space": 0x20,
    "Up": 0x26,
    "Down": 0x28,
    "Left": 0x25,
    "Right": 0x27,
    "Return": 0x0D,
    "Escape": 0x1B,
}
for _letter in "abcdefghijklmnopqrstuvwxyz":
    VK[_letter] = ord(_letter.upper())


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [
        ("bmiHeader", BITMAPINFOHEADER),
        ("bmiColors", wintypes.DWORD * 3),
    ]


user32.GetDC.argtypes = [wintypes.HWND]
user32.GetDC.restype = wintypes.HDC
user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsIconic.argtypes = [wintypes.HWND]
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.GetForegroundWindow.restype = wintypes.HWND
user32.PrintWindow.argtypes = [wintypes.HWND, wintypes.HDC, wintypes.UINT]
user32.PrintWindow.restype = wintypes.BOOL
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.MapVirtualKeyW.argtypes = [wintypes.UINT, wintypes.UINT]
user32.MapVirtualKeyW.restype = wintypes.UINT
user32.keybd_event.argtypes = [wintypes.BYTE, wintypes.BYTE, wintypes.DWORD,
                               ctypes.c_size_t]
user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
user32.mouse_event.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
                               wintypes.DWORD, ctypes.c_size_t]
user32.GetSystemMetrics.argtypes = [ctypes.c_int]

gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
gdi32.CreateCompatibleDC.restype = wintypes.HDC
gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
gdi32.CreateDIBSection.argtypes = [
    wintypes.HDC, ctypes.POINTER(BITMAPINFO), wintypes.UINT,
    ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD,
]
gdi32.CreateDIBSection.restype = wintypes.HBITMAP
gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
gdi32.SelectObject.restype = wintypes.HGDIOBJ
gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
gdi32.DeleteDC.argtypes = [wintypes.HDC]
gdi32.BitBlt.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                         ctypes.c_int, wintypes.HDC, ctypes.c_int, ctypes.c_int,
                         wintypes.DWORD]
gdi32.GetDIBits.argtypes = [wintypes.HDC, wintypes.HBITMAP, wintypes.UINT,
                            wintypes.UINT, ctypes.c_void_p,
                            ctypes.POINTER(BITMAPINFO), wintypes.UINT]


def enable_dpi_awareness() -> None:
    """Coordonnées en pixels physiques, comme celles du jeu."""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            user32.SetProcessDPIAware()
        except Exception:
            pass


def window_title(hwnd) -> str:
    length = user32.GetWindowTextLengthW(hwnd)
    if length <= 0:
        return ""
    buffer = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buffer, length + 1)
    return buffer.value


def window_rect(hwnd):
    rect = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return 0, 0, 0, 0
    return rect.left, rect.top, rect.right, rect.bottom


def find_window(title: str):
    """Fenêtre visible du jeu : plus grande fenêtre portant ce titre."""
    matches = []
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND,
                                       wintypes.LPARAM)

    def visit(hwnd, _lparam):
        if user32.IsWindowVisible(hwnd):
            name = window_title(hwnd)
            if name == title:
                matches.append(hwnd)
        return True

    user32.EnumWindows(callback_type(visit), 0)
    if not matches:
        def visit_prefix(hwnd, _lparam):
            if user32.IsWindowVisible(hwnd):
                if window_title(hwnd).startswith(title):
                    matches.append(hwnd)
            return True

        user32.EnumWindows(callback_type(visit_prefix), 0)
    if not matches:
        return 0
    return max(matches, key=lambda hwnd: _area(hwnd))


def _area(hwnd) -> int:
    left, top, right, bottom = window_rect(hwnd)
    return max(0, right - left) * max(0, bottom - top)


def _bitmap_info(width: int, height: int) -> BITMAPINFO:
    info = BITMAPINFO()
    info.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    info.bmiHeader.biWidth = width
    info.bmiHeader.biHeight = -height      # lignes du haut vers le bas
    info.bmiHeader.biPlanes = 1
    info.bmiHeader.biBitCount = 32
    info.bmiHeader.biCompression = 0       # BI_RGB
    return info


def _to_image(data, width: int, height: int):
    from PIL import Image

    return Image.frombuffer("RGB", (width, height), data, "raw", "BGRX", 0, 1)


def _print_window(hwnd, width: int, height: int):
    screen_dc = user32.GetDC(None)
    memory_dc = gdi32.CreateCompatibleDC(screen_dc)
    info = _bitmap_info(width, height)
    bits = ctypes.c_void_p()
    bitmap = gdi32.CreateDIBSection(screen_dc, ctypes.byref(info), DIB_RGB_COLORS,
                                    ctypes.byref(bits), None, 0)
    previous = gdi32.SelectObject(memory_dc, bitmap)
    try:
        if not user32.PrintWindow(hwnd, memory_dc, PW_RENDERFULLCONTENT):
            user32.PrintWindow(hwnd, memory_dc, 0)
        data = ctypes.string_at(bits, width * height * 4)
        return _to_image(data, width, height)
    finally:
        gdi32.SelectObject(memory_dc, previous)
        gdi32.DeleteObject(bitmap)
        gdi32.DeleteDC(memory_dc)
        user32.ReleaseDC(None, screen_dc)


def _desktop_region(left: int, top: int, width: int, height: int):
    screen_dc = user32.GetDC(None)
    memory_dc = gdi32.CreateCompatibleDC(screen_dc)
    bitmap = gdi32.CreateCompatibleBitmap(screen_dc, width, height)
    previous = gdi32.SelectObject(memory_dc, bitmap)
    info = _bitmap_info(width, height)
    buffer = ctypes.create_string_buffer(width * height * 4)
    try:
        gdi32.BitBlt(memory_dc, 0, 0, width, height, screen_dc, left, top,
                     SRCCOPY | CAPTUREBLT)
        gdi32.GetDIBits(memory_dc, bitmap, 0, height, buffer,
                        ctypes.byref(info), DIB_RGB_COLORS)
        return _to_image(bytes(buffer), width, height)
    finally:
        gdi32.SelectObject(memory_dc, previous)
        gdi32.DeleteObject(bitmap)
        gdi32.DeleteDC(memory_dc)
        user32.ReleaseDC(None, screen_dc)


def _is_blank(image) -> bool:
    low, high = image.convert("L").getextrema()
    return high < 8 or high - low < 4


def capture_window(hwnd):
    """Image RGB de la fenêtre du jeu (PrintWindow, repli sur l'écran)."""
    if user32.IsIconic(hwnd):
        raise RuntimeError("Fenêtre du jeu réduite : restaurez-la.")
    left, top, right, bottom = window_rect(hwnd)
    width, height = right - left, bottom - top
    if width <= 0 or height <= 0:
        raise RuntimeError("Fenêtre du jeu introuvable à l'écran.")
    try:
        image = _print_window(hwnd, width, height)
    except Exception:
        image = None
    if image is None or _is_blank(image):
        # Direct3D ne se laisse pas toujours copier par PrintWindow : on prend
        # la même zone à l'écran (le jeu est au premier plan quand on joue).
        image = _desktop_region(left, top, width, height)
    return image


def capture_desktop():
    width = user32.GetSystemMetrics(0)
    height = user32.GetSystemMetrics(1)
    return _desktop_region(0, 0, width, height)


def focus_window(hwnd) -> bool:
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    user32.AllowSetForegroundWindow(-1)      # ASFW_ANY : le jeu peut passer devant
    user32.SetForegroundWindow(hwnd)
    return user32.GetForegroundWindow() == hwnd


def key_pressed(name: str) -> bool:
    code = VK.get(name)
    if not code:
        return False
    return bool(user32.GetAsyncKeyState(code) & 0x8000)


def send_key(name: str, hold: float = 0.0) -> None:
    code = VK.get(name)
    if not code:
        time.sleep(hold or 0.1)
        return
    # Le code scan est celui du clavier courant : les jeux DirectInput le lisent.
    scan = user32.MapVirtualKeyW(code, 0) & 0xFF
    user32.keybd_event(code, scan, 0, 0)
    time.sleep(hold or 0.03)
    user32.keybd_event(code, scan, KEYEVENTF_KEYUP, 0)


def click(x: int, y: int) -> None:
    user32.SetCursorPos(int(x), int(y))
    time.sleep(0.02)
    user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
    time.sleep(0.03)
    user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)


enable_dpi_awareness()
