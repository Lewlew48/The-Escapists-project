"""Enregistrement d'épisodes : images, commandes, HUD.

Deux sources de commandes :
- `InputWatcher` : les touches réellement pressées sur l'écran virtuel
  (vous jouez le tutoriel dans l'aperçu, l'enregistreur les capte) ;
- le lanceur lui-même quand c'est l'IA qui joue (voir env.py).
"""

import ctypes
import json
import os
import subprocess
import threading
import time

import numpy as np

from . import config, screen

# Touches du jeu (Readme.md) → indice d'action.
KEY_ACTIONS = {
    "z": 1, "s": 2, "q": 3, "d": 4,
    "a": 5, "e": 6, "space": 7,
    "Up": 8, "Down": 9, "Left": 10, "Right": 11,
    "Return": 12, "Escape": 13,
    "i": 14, "c": 15, "f": 16,
}


def _keycodes(display: str) -> dict:
    """Code touche X → nom de touche (pour lire xinput).

    Passe par libX11 (déjà présent) : xinput ne renvoie que des codes, et
    xmodmap n'est pas installé dans l'image.
    """
    mapping = {}
    try:
        x11 = ctypes.CDLL("libX11.so.6")
    except OSError:
        return mapping
    x11.XOpenDisplay.restype = ctypes.c_void_p
    x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
    handle = x11.XOpenDisplay(display.encode())
    if not handle:
        return mapping
    x11.XStringToKeysym.restype = ctypes.c_ulong
    x11.XStringToKeysym.argtypes = [ctypes.c_char_p]
    x11.XKeysymToKeycode.restype = ctypes.c_ubyte
    x11.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
    try:
        for name in KEY_ACTIONS:
            keysym = x11.XStringToKeysym(name.encode())
            if not keysym:
                continue
            code = x11.XKeysymToKeycode(ctypes.c_void_p(handle), keysym)
            if code:
                mapping[str(code)] = name
    finally:
        x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
        x11.XCloseDisplay(ctypes.c_void_p(handle))
    return mapping


class InputWatcher(threading.Thread):
    """Lit les touches pressées (xinput test-xi2 sous X11, Win32 sous Windows)."""

    def __init__(self, display: str = None):
        super().__init__(daemon=True)
        self.display = display or config.DISPLAY
        self.events = []          # (timestamp, action)
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.process = None
        self.available = False
        self.seen = False
        self.codes = {} if os.name == "nt" else _keycodes(self.display)

    def _run_windows(self):
        from . import win32

        self.available = True
        pressed = set()
        while not self.stop_event.is_set():
            for name, action in KEY_ACTIONS.items():
                down = win32.key_pressed(name)
                if down and name not in pressed:
                    pressed.add(name)
                    with self.lock:
                        self.events.append((time.time(), action))
                        self.seen = True
                elif not down:
                    pressed.discard(name)
            self.stop_event.wait(1.0 / 60)
        self.available = False

    def run(self):
        if os.name == "nt":
            self._run_windows()
            return
        try:
            self.process = subprocess.Popen(
                ["xinput", "test-xi2", "--root"],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                text=True, bufsize=1,
                env={"DISPLAY": self.display, "PATH": "/usr/local/bin:/usr/bin:/bin"},
            )
        except OSError:
            return
        self.available = True
        detail = None
        for line in self.process.stdout:
            if self.stop_event.is_set():
                break
            line = line.strip()
            if line.startswith("EVENT type 13"):       # RawKeyPress
                detail = "press"
            elif line.startswith("EVENT type 14"):     # RawKeyRelease
                detail = "release"
            elif line.startswith("detail:") and detail == "press":
                code = line.split(":", 1)[1].strip()
                name = self.codes.get(code)
                action = KEY_ACTIONS.get(name)
                if action is not None:
                    with self.lock:
                        self.events.append((time.time(), action))
                        self.seen = True
                detail = None
        self.available = False

    def pop_since(self, since: float):
        """Dernière action observée depuis `since` (ou None)."""
        with self.lock:
            recent = [action for stamp, action in self.events if stamp >= since]
            self.events = [(s, a) for s, a in self.events if s >= since]
        return recent[-1] if recent else None

    def stop(self):
        self.stop_event.set()
        if self.process and self.process.poll() is None:
            self.process.terminate()


class Recorder:
    """Enregistre des épisodes dans AI_DATA_DIR/demonstrations."""

    def __init__(self, label: str = "tuto", fps: int = None):
        self.label = label
        self.fps = fps or config.FPS
        self.frames, self.actions, self.mask, self.hud = [], [], [], []
        self.reader = None
        self.watcher = InputWatcher()

    def capture_once(self, since: float):
        image = screen.grab_game_window()
        self.frames.append(screen.to_frame(image))
        action = self.watcher.pop_since(since)
        if action is None:
            self.actions.append(0)
            self.mask.append(0)
        else:
            self.actions.append(action)
            self.mask.append(1)
        if self.reader is None:
            from .hud import HudReader
            self.reader = HudReader()
        self.hud.append(self.reader.read(image))

    def run(self, duration: float = 0.0, should_stop=None):
        """Enregistre jusqu'à `duration` secondes ou jusqu'à should_stop()."""
        self.watcher.start()
        started = time.time()
        last = started
        while True:
            if should_stop and should_stop():
                break
            if duration and time.time() - started >= duration:
                break
            self.capture_once(last)
            last = time.time()
            time.sleep(max(0.0, 1.0 / self.fps - (time.time() - last)))
        self.watcher.stop()
        return self.save()

    def save(self) -> dict:
        config.DEMO_DIR.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        path = config.DEMO_DIR / f"{self.label}-{stamp}.npz"
        np.savez_compressed(
            path,
            frames=np.asarray(self.frames, dtype=np.uint8),
            actions=np.asarray(self.actions, dtype=np.uint8),
            mask=np.asarray(self.mask, dtype=np.uint8),
            hud=np.asarray(self.hud, dtype=np.float16),
        )
        info = {
            "path": str(path),
            "steps": len(self.frames),
            "labelled": int(np.sum(self.mask)) if self.mask else 0,
            "input_watcher": self.watcher.seen,
        }
        (config.DATA_DIR / "last_recording.json").write_text(
            json.dumps(info, indent=2), encoding="utf-8")
        return info
