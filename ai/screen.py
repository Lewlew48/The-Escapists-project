"""Capture de l'écran du jeu → tenseurs pour le réseau.

X11 (`import`) dans le conteneur, Win32 quand le jeu tourne nativement sous
Windows (`local/launch.py`).
"""

import io
import os
import subprocess

import numpy as np
from PIL import Image

from . import config

WINDOWS = os.name == "nt"


def grab_screen(display: str = None) -> Image.Image:
    """Image en niveaux de gris de l'écran du jeu (tout l'écran si absent)."""
    if WINDOWS:
        from . import win32

        hwnd = win32.find_window(config.GAME_TITLE)
        image = win32.capture_window(hwnd) if hwnd else win32.capture_desktop()
        return image.convert("L")
    display = display or config.DISPLAY
    raw = subprocess.run(
        ["import", "-display", display, "-window", "root", "png:-"],
        capture_output=True,
        check=True,
    ).stdout
    return Image.open(io.BytesIO(raw)).convert("L")


def grab_game_window(display: str = None) -> Image.Image:
    """Image de la fenêtre du jeu seule (sans la fenêtre annexe)."""
    if WINDOWS:
        from . import win32

        hwnd = win32.find_window(config.GAME_TITLE)
        if not hwnd:
            return grab_screen(display)
        return win32.capture_window(hwnd).convert("L")
    display = display or config.DISPLAY
    ids = subprocess.run(
        ["xdotool", "search", "--name", f"^{config.GAME_TITLE}$"],
        capture_output=True,
        text=True,
        env={"DISPLAY": display, "PATH": "/usr/local/bin:/usr/bin:/bin"},
    ).stdout.split()
    if not ids:
        return grab_screen(display)
    raw = subprocess.run(
        ["import", "-display", display, "-window", ids[0], "png:-"],
        capture_output=True,
        check=True,
    ).stdout
    return Image.open(io.BytesIO(raw)).convert("L")


def to_frame(image: Image.Image) -> np.ndarray:
    """Image → tableau (FRAME_SIZE, FRAME_SIZE) uint8."""
    small = image.resize((config.FRAME_SIZE, config.FRAME_SIZE), Image.BILINEAR)
    return np.asarray(small, dtype=np.uint8)


def grab_frame(display: str = None) -> np.ndarray:
    return to_frame(grab_screen(display))


def stack_frames(frames: list) -> np.ndarray:
    """Pile les FRAME_STACK dernières images en (FRAME_STACK, H, W) float32."""
    frames = list(frames)[-config.FRAME_STACK:]
    while len(frames) < config.FRAME_STACK:
        frames.insert(0, frames[0] if frames else np.zeros(
            (config.FRAME_SIZE, config.FRAME_SIZE), dtype=np.uint8))
    return np.stack(frames).astype(np.float32) / 255.0
