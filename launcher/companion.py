#!/usr/bin/env python3
"""Fenêtre annexe : la vision de l'IA, ouverte à côté du jeu.

Affiche en direct ce que le réseau perçoit du jeu (l'image 192 × 144 en couleur
qu'il reçoit), l'heure lue dans le HUD par `ai.hud` et l'état de la tâche
d'apprentissage (enregistrement, entraînement, jeu). Ses boutons « Lancer
l'IA » / « Arrêter l'IA » pilotent la tâche par l'API du lanceur. Le lanceur
ouvre cette fenêtre avec le jeu ; elle reste ouverte après sa fermeture.

Sous Windows (lanceur natif), la capture et les touches passent par Win32
(`ai/win32.py`). Si numpy ou Pillow manquent, la fenêtre s'ouvre quand même et
indique comment les installer.
"""

import ctypes
import io
import json
import os
import sys
import threading
import time
import tkinter as tk
import urllib.request

WIDTH = int(os.environ.get("COMPANION_WIDTH", "320"))
HEIGHT = int(os.environ.get("COMPANION_HEIGHT", "750"))
X = int(os.environ.get("COMPANION_X", "960"))
Y = int(os.environ.get("COMPANION_Y", "0"))

LAUNCHER_PORT = os.environ.get("LAUNCHER_PORT", "3000")
STATUS_URL = f"http://127.0.0.1:{LAUNCHER_PORT}/api/ai/status"

CAPTURE_INTERVAL = 0.5     # secondes entre deux images
REFRESH_MS = 400           # rafraîchissement de la fenêtre

BACKGROUND = "#16181b"
SURFACE = "#1f2226"
INK = "#e8eaed"
MUTED = "#8b929c"
ACCENT = "#4ade80"
DANGER = "#ff8b8b"
DANGER_BG = "#3a2226"

TASK_LABELS = {"record": "enregistrement", "train": "entraînement", "play": "l'IA joue"}
STATE_LABELS = {"imitation": "imitation", "entrainement": "entraînement", "termine": "terminé"}

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

try:
    from PIL import Image

    from ai import config, screen
    from ai.control import game_window
    from ai.hud import HudReader
except ModuleNotFoundError as err:   # Python sans numpy / Pillow
    Image = config = screen = game_window = HudReader = None
    VISION_ERROR = (f"Vision indisponible : {err.name} manque.\n"
                    "py -m pip install numpy pillow")
except Exception as err:          # hors conteneur : modules ai indisponibles
    Image = config = screen = game_window = HudReader = None
    VISION_ERROR = f"Vision indisponible ({type(err).__name__})"
else:
    VISION_ERROR = None

# Aperçu agrandi à la largeur de la fenêtre (1,5 × l'image du réseau).
CANVAS_WIDTH = WIDTH - 32
CANVAS_HEIGHT = round(
    CANVAS_WIDTH * getattr(config, "FRAME_HEIGHT", 144) / getattr(config, "FRAME_WIDTH", 192))


def clock_text(minutes) -> str:
    if minutes is None:
        return "—"
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


class VisionFeed(threading.Thread):
    """Capture l'écran du jeu et interroge le lanceur, en tâche de fond."""

    def __init__(self):
        super().__init__(daemon=True)
        self.lock = threading.Lock()
        self.frame = None
        self.clock = None
        self.error = VISION_ERROR
        self.status = {}
        self.reader = HudReader() if HudReader else None
        self.stopping = threading.Event()

    def run(self):
        tick = 0
        while not self.stopping.is_set():
            started = time.time()
            if self.reader is not None:
                self._capture(tick)
            self._poll_status()
            tick += 1
            self.stopping.wait(max(0.05, CAPTURE_INTERVAL - (time.time() - started)))

    def _capture(self, tick):
        try:
            if not game_window():
                with self.lock:
                    self.frame, self.clock = None, None
                return
            image = screen.grab_game_window()       # la fenêtre du jeu seule
            frame = screen.to_frame(image)          # image d'entrée du réseau
            if tick % 2 == 0:
                self.reader.read(image)             # lecture du HUD (heure)
            with self.lock:
                self.frame = frame
                self.clock = self.reader.last.get("clock")
                self.error = None
        except Exception as err:
            with self.lock:
                self.frame, self.clock = None, None
                self.error = str(err)[:90]

    def _poll_status(self):
        try:
            with urllib.request.urlopen(STATUS_URL, timeout=1.5) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception:
            payload = self._local_status()
        with self.lock:
            self.status = payload

    @staticmethod
    def _local_status():
        """Sans lanceur web : état laissé par `ai train` / `ai play`."""
        if screen is None:
            return {}
        try:
            from ai import config

            state = json.loads(config.STATE_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
        return {"state": state}


class Companion:
    def __init__(self, root: tk.Tk, feed: VisionFeed):
        self.root = root
        self.feed = feed
        self.photo = None
        self._build()

    # -- construction -----------------------------------------------------
    def _build(self):
        header = tk.Frame(self.root, bg=SURFACE, height=52)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(
            header,
            text="Vision de l'IA",
            bg=SURFACE,
            fg=INK,
            font=("DejaVu Sans", 12, "bold"),
            anchor="w",
            padx=16,
        ).pack(side="left", fill="y")
        self.state = tk.Label(
            header,
            text="inactif",
            bg=SURFACE,
            fg=MUTED,
            font=("DejaVu Sans", 9),
            anchor="e",
            padx=16,
        )
        self.state.pack(side="right", fill="y")

        body = tk.Frame(self.root, bg=BACKGROUND)
        body.pack(fill="both", expand=True, padx=16, pady=12)

        self.canvas = tk.Canvas(
            body,
            width=CANVAS_WIDTH,
            height=CANVAS_HEIGHT,
            bg="#0d0f12",
            highlightthickness=1,
            highlightbackground="#2a2f36",
        )
        self.canvas.pack()
        self.image_item = self.canvas.create_image(
            CANVAS_WIDTH // 2, CANVAS_HEIGHT // 2, anchor="center")
        self.text_item = self.canvas.create_text(
            CANVAS_WIDTH // 2,
            CANVAS_HEIGHT // 2,
            text="En attente du jeu…",
            fill=MUTED,
            width=CANVAS_WIDTH - 24,
            justify="center",
            font=("DejaVu Sans", 9),
        )

        frame_width = getattr(config, "FRAME_WIDTH", 192)
        frame_height = getattr(config, "FRAME_HEIGHT", 144)
        tk.Label(
            body,
            text=f"Image donnée au réseau · {frame_width} × {frame_height} · couleur",
            bg=BACKGROUND,
            fg=MUTED,
            font=("DejaVu Sans", 8),
        ).pack(pady=(6, 10))

        controls = tk.Frame(body, bg=BACKGROUND)
        controls.pack(fill="x", pady=(0, 12))
        self.start_button = tk.Button(
            controls,
            text="Lancer l'IA",
            command=self.start_ai,
            font=("DejaVu Sans", 9, "bold"),
            bg=ACCENT,
            fg="#0b1a10",
            activebackground="#3ecf72",
            activeforeground="#0b1a10",
            disabledforeground="#3f4a43",
            relief="flat",
            bd=0,
            padx=10,
            pady=7,
            cursor="hand2",
        )
        self.start_button.pack(side="left", expand=True, fill="x", padx=(0, 5))
        self.stop_button = tk.Button(
            controls,
            text="Arrêter l'IA",
            command=self.stop_ai,
            font=("DejaVu Sans", 9, "bold"),
            bg=DANGER_BG,
            fg=DANGER,
            activebackground="#4a2a2f",
            activeforeground=DANGER,
            disabledforeground=MUTED,
            relief="flat",
            bd=0,
            padx=10,
            pady=7,
            cursor="hand2",
            state="disabled",
        )
        self.stop_button.pack(side="left", expand=True, fill="x", padx=(5, 0))
        self.notice = None

        card = tk.Frame(body, bg=SURFACE)
        card.pack(fill="x")
        card.grid_columnconfigure(1, weight=1)
        self.values = {}
        rows = (
            ("clock", "Heure du jeu"),
            ("task", "Tâche"),
            ("progress", "Progrès"),
            ("reward", "Récompense"),
        )
        for index, (key, label) in enumerate(rows):
            tk.Label(
                card,
                text=label,
                bg=SURFACE,
                fg=MUTED,
                font=("DejaVu Sans", 9),
                anchor="w",
            ).grid(row=index, column=0, sticky="w", padx=12, pady=5)
            value = tk.Label(
                card,
                text="—",
                bg=SURFACE,
                fg=INK,
                font=("DejaVu Sans", 9, "bold"),
                anchor="e",
            )
            value.grid(row=index, column=1, sticky="e", padx=12, pady=5)
            self.values[key] = value

        tk.Label(
            body,
            text="Journal",
            bg=BACKGROUND,
            fg=MUTED,
            font=("DejaVu Sans", 8, "bold"),
            anchor="w",
        ).pack(fill="x", pady=(14, 4))
        self.log = tk.Label(
            body,
            text="Aucune tâche.",
            bg=BACKGROUND,
            fg=MUTED,
            font=("DejaVu Sans Mono", 8),
            justify="left",
            anchor="nw",
            wraplength=WIDTH - 40,
        )
        self.log.pack(fill="both", expand=True)

        tk.Label(
            body,
            text="Commandes : boutons ci-dessus, lanceur web ou py -m ai.cli",
            bg=BACKGROUND,
            fg=MUTED,
            font=("DejaVu Sans", 8),
            anchor="w",
        ).pack(fill="x", pady=(8, 0))

    # -- rafraîchissement -------------------------------------------------
    def refresh(self):
        with self.feed.lock:
            frame = self.feed.frame
            clock = self.feed.clock
            status = self.feed.status
            error = self.feed.error
        self._render_frame(frame, error)
        self._render_status(status, clock)
        self.root.after(REFRESH_MS, self.refresh)

    # -- commandes --------------------------------------------------------
    def start_ai(self):
        self._ai_request("/api/ai/play?steps=100000")

    def stop_ai(self):
        self._ai_request("/api/ai/stop")

    def _ai_request(self, path):
        """POST vers le lanceur, hors du fil Tk (l'interface reste fluide)."""
        self.start_button.configure(state="disabled")
        self.stop_button.configure(state="disabled")

        def run():
            message = None
            try:
                request = urllib.request.Request(
                    f"http://127.0.0.1:{LAUNCHER_PORT}{path}", data=b"", method="POST")
                with urllib.request.urlopen(request, timeout=3) as response:
                    payload = json.loads(response.read().decode("utf-8"))
                message = payload.get("error")
            except Exception:
                message = ("Lanceur injoignable : utilisez le panneau « IA du jeu » "
                           "de la page.")
            if message:
                self.root.after(0, lambda: self._show_notice(message))

        threading.Thread(target=run, daemon=True).start()

    def _show_notice(self, text):
        self.notice = (text, time.time() + 6)

    def _render_frame(self, frame, error):
        if frame is None:
            self.photo = None
            self.canvas.itemconfigure(self.image_item, image="")
            self.canvas.itemconfigure(
                self.text_item, state="normal", text=error or "En attente du jeu…")
            return
        image = Image.fromarray(frame).resize((CANVAS_WIDTH, CANVAS_HEIGHT), Image.LANCZOS)
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        self.photo = tk.PhotoImage(data=buffer.getvalue())
        self.canvas.itemconfigure(self.text_item, state="hidden")
        self.canvas.itemconfigure(self.image_item, image=self.photo)

    def _render_status(self, status, clock):
        task = status.get("task") or {}
        state = status.get("state") or {}
        running = TASK_LABELS.get(task.get("kind") or "")
        label = running or STATE_LABELS.get(state.get("task") or "") or "inactif"
        self.state.configure(text=label, fg=ACCENT if running else MUTED)

        self.values["clock"].configure(text=clock_text(clock))
        self.values["task"].configure(text=label)

        progress = "—"
        if state.get("update") is not None:
            progress = f"{state['update']}/{state.get('updates', '?')}"
        elif state.get("episodes") is not None:
            progress = f"{state['episodes']} épisodes"
        self.values["progress"].configure(text=progress)

        reward = state.get("reward", state.get("best_reward"))
        self.values["reward"].configure(text="—" if reward is None else str(reward))

        busy = bool(task)
        self.start_button.configure(state="disabled" if busy else "normal")
        self.stop_button.configure(state="normal" if busy else "disabled")

        lines = (status.get("log") or [])[-5:]
        if self.notice and time.time() < self.notice[1]:
            lines = [self.notice[0]]
        self.log.configure(text="\n".join(lines) if lines else "Aucune tâche.")


def main() -> None:
    if os.name == "nt":
        # Avant la création de la fenêtre : mêmes pixels que le jeu.
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            try:
                ctypes.windll.user32.SetProcessDPIAware()
            except Exception:
                pass
    root = tk.Tk()
    root.title("Annexe")
    root.geometry(f"{WIDTH}x{HEIGHT}+{X}+{Y}")
    root.configure(bg=BACKGROUND)
    root.resizable(False, False)

    feed = VisionFeed()
    feed.start()
    ui = Companion(root, feed)
    ui.refresh()
    try:
        root.mainloop()
    finally:
        feed.stopping.set()


if __name__ == "__main__":
    main()
