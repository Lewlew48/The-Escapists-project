"""Commandes envoyées au jeu (xdotool sous X11, Win32 sous Windows)."""

import os
import subprocess
import time

from . import config

WINDOWS = os.name == "nt"


def _env(display: str = None) -> dict:
    return {
        "DISPLAY": display or config.DISPLAY,
        "PATH": "/usr/local/bin:/usr/bin:/bin",
    }


def game_window(display: str = None) -> str:
    """Identifiant de la fenêtre du jeu, ou chaîne vide."""
    if WINDOWS:
        from . import win32

        hwnd = win32.find_window(config.GAME_TITLE)
        return str(hwnd) if hwnd else ""
    out = subprocess.run(
        ["xdotool", "search", "--name", f"^{config.GAME_TITLE}$"],
        capture_output=True,
        text=True,
        env=_env(display),
    ).stdout
    ids = out.split()
    return ids[0] if ids else ""


def focus_game(display: str = None) -> bool:
    wid = game_window(display)
    if not wid:
        return False
    if WINDOWS:
        from . import win32

        return win32.focus_window(int(wid))
    subprocess.run(["xdotool", "windowactivate", "--sync", wid],
                   capture_output=True, env=_env(display))
    return True


def press(action: int, display: str = None) -> None:
    """Envoie une action de config.ACTIONS au jeu."""
    spec = config.ACTIONS[action]
    if WINDOWS:
        from . import win32

        win32.send_key(spec["key"], spec["hold"])
        return
    if not spec["key"]:
        time.sleep(spec["hold"] or 0.1)
        return
    subprocess.run(
        ["xdotool", "key", "--clearmodifiers", "--delay", "20", spec["key"]],
        capture_output=True,
        env=_env(display),
    )
    if spec["hold"]:
        time.sleep(spec["hold"])


def click(x: int, y: int, display: str = None) -> None:
    if WINDOWS:
        from . import win32

        win32.click(x, y)
        return
    subprocess.run(["xdotool", "mousemove", str(x), str(y), "click", "1"],
                   capture_output=True, env=_env(display))
