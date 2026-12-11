"""Capture de l'écran du jeu (X11) → tenseurs pour le réseau."""

import io
import subprocess

import numpy as np
from PIL import Image

from . import config


def grab_screen(display: str = None) -> Image.Image:
    """Image en niveaux de gris de l'écran virtuel complet."""
    display = display or config.DISPLAY
    raw = subprocess.run(
        ["import", "-display", display, "-window", "root", "png:-"],
        capture_output=True,
        check=True,
    ).stdout
    return Image.open(io.BytesIO(raw)).convert("L")


def grab_game_window(display: str = None) -> Image.Image:
    """Image de la fenêtre du jeu seule (sans la fenêtre annexe)."""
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
