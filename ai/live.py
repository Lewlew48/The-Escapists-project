"""Branchement optionnel sur le vrai jeu (Windows natif ou Wine sous X11).

Le simulateur (``ai.sim``) est le banc d'entrainement verifie : c'est la que
l'IA apprend et que les tests tournent. Ce module est le pont vers le jeu
reel :

* il met la langue en anglais (``settings.cfg``) ;
* il lance ``TheEscapists.exe``, attend le launcher, valide **PLAY**, puis
  attend la *seconde* fenetre (celle du jeu) et la met au premier plan ;
* il capture toute la zone cliente de cette fenetre ;
* il localise la grille de tuiles 16 x 16 dans l'image (phase + decalage
  camera) en la comparant a la carte decompilee ;
* il envoie les touches (ZQSD/A/E/Espace) et les clics gauche/droit sur les
  tuiles voisines.

Il faut Pillow pour la capture. Sous Linux/Wine, ``xdotool`` et ImageMagick
(``import``) doivent etre installes. Ce mode n'est pas couvert par les tests
automatises du depot : il demande le vrai jeu Windows.
"""

import ctypes
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from . import config
from .gamemap import PrisonMap

WINDOWS = platform.system() == "Windows"


# -- fenetres ---------------------------------------------------------------
def _windows_windows():
    """Liste (hwnd, titre, largeur, hauteur) des fenetres visibles."""
    import ctypes.wintypes as wt

    user32 = ctypes.windll.user32
    result = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def callback(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if not length:
            return True
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        rect = wt.RECT()
        user32.GetClientRect(hwnd, ctypes.byref(rect))
        result.append((int(hwnd), buffer.value, rect.right, rect.bottom))
        return True

    user32.EnumWindows(callback, 0)
    return result


def list_windows():
    if WINDOWS:
        return _windows_windows()
    try:
        out = subprocess.run(["xdotool", "search", "--name", "."],
                             capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    windows = []
    for wid in out.split():
        title = subprocess.run(["xdotool", "getwindowname", wid],
                               capture_output=True, text=True).stdout.strip()
        geo = subprocess.run(["xdotool", "getwindowgeometry", "--shell", wid],
                             capture_output=True, text=True).stdout
        width = height = 0
        for line in geo.splitlines():
            if line.startswith("WIDTH="):
                width = int(line.split("=")[1])
            elif line.startswith("HEIGHT="):
                height = int(line.split("=")[1])
        if width and height:
            windows.append((wid, title, width, height))
    return windows


def find_windows(keyword="Escapists"):
    return [w for w in list_windows() if keyword.lower() in (w[1] or "").lower()]


def find_game_window():
    """La fenetre du jeu (grande), pas le launcher (petite)."""
    candidates = find_windows()
    big = [w for w in candidates if w[2] >= 800 and w[3] >= 600]
    return big[0] if big else None


def focus_window(window):
    wid = window[0]
    if WINDOWS:
        ctypes.windll.user32.SetForegroundWindow(wid)
    else:
        subprocess.run(["xdotool", "windowactivate", "--sync", str(wid)],
                       capture_output=True)
    time.sleep(0.2)


# -- langue et lancement ----------------------------------------------------
def set_english():
    """Force l'anglais dans settings.cfg (le jeu le relit au demarrage)."""
    changed = []
    path = config.GAME_ROOT / "settings.cfg"
    if path.is_file():
        lines = path.read_text(encoding="latin-1").splitlines()
        out = []
        for line in lines:
            if line.strip().lower().startswith("lang="):
                out.append("Lang=eng")
                changed.append("settings.cfg")
            else:
                out.append(line)
        path.write_text("\n".join(out) + "\n", encoding="latin-1")
    ini = config.GAME_ROOT / "3DMGAME.ini"
    if ini.is_file():
        text = ini.read_text(encoding="latin-1", errors="replace")
        if "Language=french" in text:
            ini.write_text(text.replace("Language=french", "Language=english"),
                           encoding="latin-1", errors="replace")
            changed.append("3DMGAME.ini")
    return changed


def launch_game(wait_seconds=45):
    """Lance le jeu, valide PLAY, attend la fenetre du jeu et la focalise."""
    set_english()
    exe = config.GAME_ROOT / "TheEscapists.exe"
    if not exe.is_file():
        raise FileNotFoundError("TheEscapists.exe introuvable : %s" % exe)
    env = dict(os.environ)
    if WINDOWS:
        process = subprocess.Popen([str(exe)], cwd=str(config.GAME_ROOT), env=env)
    else:
        wine = shutil.which("wine") or "wine"
        process = subprocess.Popen([wine, str(exe)], cwd=str(config.GAME_ROOT), env=env)
    print("[live] jeu lance (pid %d), attente du launcher..." % process.pid,
          file=sys.stderr)

    deadline = time.time() + wait_seconds
    pressed = False
    while time.time() < deadline:
        window = find_game_window()
        if window is not None:
            focus_window(window)
            print("[live] fenetre du jeu : %s (%dx%d)" % (window[1], window[2], window[3]),
                  file=sys.stderr)
            return window
        launcher = find_windows()
        if launcher and not pressed:
            # Le launcher s'ouvre puis laisse place a la fenetre du jeu quand
            # on valide PLAY : Entree suffit dans la version fournie.
            focus_window(launcher[0])
            send_key("Return", 0.1)
            pressed = True
            print("[live] launcher detecte, PLAY valide.", file=sys.stderr)
        time.sleep(0.5)
    raise TimeoutError("la fenetre du jeu n'est pas apparue")


# -- capture ----------------------------------------------------------------
def capture(window):
    """Capture la zone cliente de la fenetre et rend une image Pillow RGB."""
    from PIL import Image

    wid, title, width, height = window
    if WINDOWS:
        import ctypes.wintypes as wt

        user32 = ctypes.windll.user32
        gdi32 = ctypes.windll.gdi32
        hwnd = wid
        src = user32.GetWindowDC(hwnd)
        mem = gdi32.CreateCompatibleDC(src)
        bmp = gdi32.CreateCompatibleBitmap(src, width, height)
        gdi32.SelectObject(mem, bmp)
        gdi32.BitBlt(mem, 0, 0, width, height, src, 0, 0, 0x00CC0020)
        header = struct_bitmapinfo(width, height)
        buffer = ctypes.create_string_buffer(width * height * 4)
        gdi32.GetDIBits(mem, bmp, 0, height, buffer, ctypes.byref(header), 0)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mem)
        user32.ReleaseDC(hwnd, src)
        return Image.frombuffer("RGB", (width, height), buffer, "raw", "BGRX", 0, 1)
    # X11 : ImageMagick lit la fenetre et ecrit un PNG sur la sortie standard.
    png = subprocess.run(["import", "-window", str(wid), "png:-"],
                         capture_output=True, timeout=10).stdout
    from io import BytesIO

    return Image.open(BytesIO(png)).convert("RGB")


def struct_bitmapinfo(width, height):
    import ctypes

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("biSize", ctypes.c_uint32), ("biWidth", ctypes.c_int32),
                    ("biHeight", ctypes.c_int32), ("biPlanes", ctypes.c_uint16),
                    ("biBitCount", ctypes.c_uint16), ("biCompression", ctypes.c_uint32),
                    ("biSizeImage", ctypes.c_uint32), ("biXPelsPerMeter", ctypes.c_int32),
                    ("biYPelsPerMeter", ctypes.c_int32), ("biClrUsed", ctypes.c_uint32),
                    ("biClrImportant", ctypes.c_uint32)]

    class BITMAPINFO(ctypes.Structure):
        _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", ctypes.c_uint32 * 3)]

    info = BITMAPINFO()
    info.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    info.bmiHeader.biWidth = width
    info.bmiHeader.biHeight = -height
    info.bmiHeader.biPlanes = 1
    info.bmiHeader.biBitCount = 32
    return info


# -- clavier et souris ------------------------------------------------------
VK = {"up": 0x5A, "down": 0x53, "left": 0x51, "right": 0x44,
      "action1": 0x41, "action2": 0x45, "combat": 0x20, "Return": 0x0D,
      "Escape": 0x1B, "space": 0x20}


def send_key(name, hold=0.1, keys="azerty"):
    if name in ("up", "down", "left", "right", "action1", "action2", "combat"):
        mapping = config.KEYS_AZERTY if keys == "azerty" else config.KEYS_QWERTY
        name = mapping[name]
    if WINDOWS:
        code = VK.get(name)
        if code is None and len(name) == 1:
            code = ord(name.upper())
        if code is None:
            return
        ctypes.windll.user32.keybd_event(code, 0, 0, 0)
        time.sleep(hold)
        ctypes.windll.user32.keybd_event(code, 0, 2, 0)
    else:
        subprocess.run(["xdotool", "key", "--clearmodifiers", name],
                       capture_output=True)
        time.sleep(hold)


def click(x, y, button=1):
    if WINDOWS:
        user32 = ctypes.windll.user32
        user32.SetCursorPos(int(x), int(y))
        down, up = (0x0002, 0x0004) if button == 1 else (0x0008, 0x0010)
        user32.mouse_event(down, 0, 0, 0, 0)
        time.sleep(0.05)
        user32.mouse_event(up, 0, 0, 0, 0)
    else:
        subprocess.run(["xdotool", "mousemove", str(int(x)), str(int(y)),
                        "click", str(button)], capture_output=True)


# -- localisation de la grille ----------------------------------------------
class TileLocator:
    """Retrouve le decalage camera et la phase de la grille 16 px."""

    def __init__(self, prison_map=None):
        self.map = prison_map or PrisonMap()
        walls = np.array([[0 if self.map.tiles[y][x] in
                           (0, 1, 2, 3, 19, 51, 56) else 1
                           for x in range(self.map.width)]
                          for y in range(self.map.height)], dtype=np.uint8)
        self.walls = walls
        self.camera = None
        self.phase = (0, 0)
        self.confidence = 0.0

    def locate(self, image):
        gray = np.asarray(image.convert("L"), dtype=np.float32)
        phase = self._phase(gray)
        self.phase = phase
        # Masque "mur" echantillonne au centre de chaque tuile.
        ys = np.arange(phase[1] + 8, gray.shape[0] - 8, 16)
        xs = np.arange(phase[0] + 8, gray.shape[1] - 8, 16)
        sample = gray[np.ix_(ys, xs)] < 70
        step = 2
        best = (0.0, None)
        h, w = sample.shape
        for oy in range(0, self.map.height - h, 1):
            for ox in range(0, self.map.width - w, 1):
                window = self.walls[oy:oy + h, ox:ox + w]
                score = float((window[::step, ::step] == sample[::step, ::step]).mean())
                if score > best[0]:
                    best = (score, (ox, oy))
        self.confidence = best[0]
        self.camera = best[1]
        return self.camera, self.phase, self.confidence

    @staticmethod
    def _phase(gray):
        """Choisit la phase 0..15 qui aligne le mieux les bords sur la grille."""
        best = (0.0, (0, 0))
        edges = np.abs(np.diff(gray, axis=1))
        rows = np.abs(np.diff(gray, axis=0))
        for py in range(0, 16, 2):
            for px in range(0, 16, 2):
                cols = edges[py::16, px:].mean(axis=0)
                lines = rows[py:, px::16].mean(axis=1)
                score = float(cols.max() + lines.max())
                if score > best[0]:
                    best = (score, (px, py))
        return best[1]

    def player_tile(self, image):
        width = image.width // 16
        height = image.height // 16
        return (self.camera[0] + width // 2, self.camera[1] + height // 2)

    def tile_to_screen(self, tile):
        return (self.phase[0] + (tile[0] - self.camera[0]) * 16 + 8,
                self.phase[1] + (tile[1] - self.camera[1]) * 16 + 8)


# -- environnement temps reel ----------------------------------------------
class LiveEnv:
    """Enveloppe le vrai jeu derriere la meme interface que le simulateur."""

    def __init__(self, keys="azerty", window=None):
        self.window = window or find_game_window()
        if self.window is None:
            raise RuntimeError("Fenetre du jeu introuvable : lancez le jeu d'abord.")
        self.keys = keys
        self.locator = TileLocator()
        self.player = None
        self.layer = "surface"

    def reset(self):
        focus_window(self.window)
        time.sleep(0.4)
        image = capture(self.window)
        camera, phase, confidence = self.locator.locate(image)
        self.player = self.locator.player_tile(image)
        print("[live] camera=%s phase=%s confiance=%.2f joueur=%s"
              % (camera, phase, confidence, self.player), file=sys.stderr)
        return image

    def observe(self):
        """Image de jeu recentree sur le prisonnier (25 x 19 tuiles)."""
        image = capture(self.window)
        if self.player is None:
            self.reset()
        from PIL import Image

        cx, cy = self.player
        left = (cx - config.VIEW_W // 2 - self.locator.camera[0]) * 16 + self.locator.phase[0]
        top = (cy - config.VIEW_H // 2 - self.locator.camera[1]) * 16 + self.locator.phase[1]
        crop = image.crop((max(0, left), max(0, top),
                           max(0, left) + config.VIEW_W * 16,
                           max(0, top) + config.VIEW_H * 16))
        return crop.resize((config.VIEW_W * 16, config.VIEW_H * 16), Image.NEAREST)

    def step(self, action_index):
        spec = config.ACTIONS[action_index]
        kind = spec.get("kind")
        if kind == "wait":
            time.sleep(0.1)
            return
        if kind == "move":
            dx, dy = spec["dir"]
            name = {(0, -1): "up", (0, 1): "down", (-1, 0): "left",
                    (1, 0): "right"}[(dx, dy)]
            send_key(name, 0.12, self.keys)
            self.player = (self.player[0] + dx, self.player[1] + dy)
            return
        if kind in ("left", "right", "use"):
            dx, dy = spec.get("dir", (0, 0))
            target = (self.player[0] + dx, self.player[1] + dy)
            sx, sy = self.locator.tile_to_screen(target)
            click(sx, sy, 1 if kind in ("left", "use") else 3)
            time.sleep(0.12)


# -- commande ---------------------------------------------------------------
def main(args):
    if args.launch:
        window = launch_game()
        print("fenetre :", window)
    else:
        window = find_game_window()
    if args.calibrate:
        if window is None:
            print("Aucune fenetre de jeu. Lancez le jeu (--launch).", file=sys.stderr)
            return 1
        env = LiveEnv(keys=args.keys, window=window)
        image = env.reset()
        print("joueur detecte :", env.player, "confiance :",
              round(env.locator.confidence, 3))
        if args.save:
            image.save(args.save)
            print("capture enregistree :", args.save)
        return 0
    if args.play:
        if window is None:
            print("Aucune fenetre de jeu. Lancez le jeu (--launch).", file=sys.stderr)
            return 1
        from .model import PolicyValueNet

        net = PolicyValueNet()
        best = config.DATA_DIR / "best.npz"
        if best.is_file():
            net.load(best)
        else:
            bc = config.DATA_DIR / "bc.npz"
            if bc.is_file():
                net.load(bc)
            else:
                print("Aucun modele : lancez d'abord python -m ai.cli train.",
                      file=sys.stderr)
                return 1
        env = LiveEnv(keys=args.keys, window=window)
        env.reset()
        for step in range(args.steps):
            image = env.observe()
            # L'observation du simulateur est une grille de 25 x 19 tuiles :
            # on reduit la capture a cette taille (un point par tuile).
            small = np.asarray(image.resize((config.VIEW_W, config.VIEW_H)),
                               dtype=np.float32) / 255.0
            rgb = np.transpose(small, (2, 0, 1))
            obs = np.zeros((config.OBS_CHANNELS, config.VIEW_H, config.VIEW_W),
                           dtype=np.float32)
            obs[:3] = rgb[:3]
            action, _, _ = net.act(obs, np.zeros(config.OBS_SCALARS, dtype=np.float32),
                                   deterministic=True)
            print("[live] pas %d : %s" % (step + 1, config.ACTIONS[action]["name"]),
                  flush=True)
            env.step(action)
        return 0
    print("Utilisez --launch, --calibrate ou --play (voir README).", file=sys.stderr)
    return 0
