#!/usr/bin/env python3
"""Lance The Escapists nativement sous Windows, avec la fenêtre annexe à côté.

Pas de Docker, pas de Wine : le jeu tourne directement sous Windows et
launcher/companion.py (Python + Tkinter) s'ouvre juste à sa droite.

Usage : double-clic sur local/lancer-le-jeu.bat, ou `py local/launch.py`.
"""

import ctypes
import os
import pathlib
import subprocess
import sys
import time
from ctypes import wintypes

ROOT = pathlib.Path(__file__).resolve().parent.parent
GAME = ROOT / "TheEscapists.exe"
COMPANION = ROOT / "launcher" / "companion.py"

GAME_TITLE = "The Escapists"
COMPANION_TITLE = "Annexe"
COMPANION_WIDTH = 320
# Le jeu replace sa fenêtre après son démarrage : on la replace quelques
# secondes, puis on la laisse tranquille.
PARK_SECONDS = 10


def main() -> int:
    if os.name != "nt":
        print("Ce lanceur natif est pour Windows (le jeu est un exécutable Windows).")
        return 1
    # Coordonnées en pixels physiques : l'annexe se place comme le jeu.
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass
    if not GAME.is_file():
        print(f"Jeu introuvable : {GAME}")
        return 1
    if not COMPANION.is_file():
        print(f"Fenêtre annexe introuvable : {COMPANION}")
        return 1

    user32 = ctypes.windll.user32

    def title_of(hwnd: int) -> str:
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return ""
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        return buffer.value

    def find(prefix: str) -> list:
        matches = []
        callback = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

        def visit(hwnd, _lparam):
            if user32.IsWindowVisible(hwnd) and title_of(hwnd).startswith(prefix):
                matches.append(hwnd)
            return True

        user32.EnumWindows(callback(visit), 0)
        return matches

    def size_of(hwnd: int):
        rect = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        return rect.right - rect.left, rect.bottom - rect.top

    def move_to(hwnd: int, x: int, y: int) -> None:
        width, height = size_of(hwnd)
        user32.MoveWindow(hwnd, x, y, width, height, True)

    def game_window():
        windows = find(GAME_TITLE)
        # La fenêtre du jeu elle-même (et non son lanceur) si elle est ouverte.
        for hwnd in windows:
            if title_of(hwnd) == GAME_TITLE:
                return hwnd
        return windows[0] if windows else None

    def park() -> bool:
        game = game_window()
        companions = find(COMPANION_TITLE)
        if not game or not companions:
            return False
        move_to(game, 0, 0)
        game_width, _ = size_of(game)
        move_to(companions[0], game_width, 0)
        return True

    # Écran de départ : l'annexe attend à droite, jamais par-dessus le jeu.
    screen_width = user32.GetSystemMetrics(0)
    companion_env = {
        **os.environ,
        "COMPANION_X": str(max(0, screen_width - COMPANION_WIDTH)),
        "COMPANION_Y": "0",
    }
    # pythonw évite une console noire derrière la fenêtre Tk.
    pythonw = pathlib.Path(sys.executable).with_name("pythonw.exe")
    companion_python = str(pythonw) if pythonw.is_file() else sys.executable

    deps = subprocess.run(
        [sys.executable, "-c", "import numpy, PIL"], capture_output=True
    )
    if deps.returncode != 0:
        print("[lanceur] numpy et Pillow manquent : la vision de l'IA restera vide.")
        print("[lanceur] installez-les une fois avec :  py -m pip install numpy pillow")

    print(f"[lanceur] démarrage du jeu : {GAME}")
    try:
        game_process = subprocess.Popen([str(GAME)], cwd=str(ROOT))
    except OSError as err:
        print(f"[lanceur] impossible de démarrer le jeu : {err}")
        return 1
    subprocess.Popen(
        [companion_python, str(COMPANION)], cwd=str(ROOT), env=companion_env
    )

    try:
        deadline = None
        while game_process.poll() is None:
            if deadline is None or time.time() < deadline:
                if park() and deadline is None:
                    deadline = time.time() + PARK_SECONDS
                time.sleep(0.5)
            else:
                time.sleep(1)
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
