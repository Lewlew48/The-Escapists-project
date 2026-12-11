#!/usr/bin/env python3
"""Fenêtre annexe affichée à côté du jeu.

Emplacement réservé : c'est ici que viendra l'outil qui accompagne le jeu
(carte, notes, statistiques...). Elle est ouverte par /api/launch en même temps
que le jeu et fermée par /api/stop, sur le même écran virtuel que le jeu
(à droite de la fenêtre Wine, voir COMPANION_X / COMPANION_Y).
"""

import os
import tkinter as tk

WIDTH = int(os.environ.get("COMPANION_WIDTH", "320"))
HEIGHT = int(os.environ.get("COMPANION_HEIGHT", "750"))
X = int(os.environ.get("COMPANION_X", "960"))
Y = int(os.environ.get("COMPANION_Y", "0"))

BACKGROUND = "#16181b"
SURFACE = "#1f2226"
INK = "#e8eaed"
MUTED = "#8b929c"
ACCENT = "#4ade80"


def main() -> None:
    root = tk.Tk()
    root.title("Annexe")
    root.geometry(f"{WIDTH}x{HEIGHT}+{X}+{Y}")
    root.configure(bg=BACKGROUND)
    root.resizable(False, False)

    header = tk.Frame(root, bg=SURFACE, height=52)
    header.pack(fill="x")
    header.pack_propagate(False)
    tk.Label(
        header,
        text="Fenêtre annexe",
        bg=SURFACE,
        fg=INK,
        font=("DejaVu Sans", 12, "bold"),
        anchor="w",
        padx=16,
    ).pack(fill="both", expand=True)

    body = tk.Frame(root, bg=BACKGROUND)
    body.pack(fill="both", expand=True, padx=16, pady=16)

    tk.Label(
        body,
        text="Emplacement réservé",
        bg=BACKGROUND,
        fg=ACCENT,
        font=("DejaVu Sans", 10, "bold"),
        anchor="w",
    ).pack(fill="x")

    tk.Label(
        body,
        text=(
            "Cette fenêtre s'ouvre avec le jeu.\n\n"
            "C'est ici que viendra l'outil qui\n"
            "l'accompagne : éditez\n"
            "launcher/companion.py puis relancez\n"
            "le jeu (« Relancer »)."
        ),
        bg=BACKGROUND,
        fg=MUTED,
        font=("DejaVu Sans", 9),
        justify="left",
        anchor="nw",
        wraplength=WIDTH - 48,
    ).pack(fill="x", pady=(10, 0))

    root.mainloop()


if __name__ == "__main__":
    main()
