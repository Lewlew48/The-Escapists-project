"""Constantes partagées : espace d'actions, dimensions, chemins, récompenses."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Conteneur : /game/ai (volume persistant). Windows local : ai-data/ à côté du jeu.
_DEFAULT_DATA_DIR = ROOT / "ai-data" if os.name == "nt" else Path("/game/ai")
DATA_DIR = Path(os.environ.get("AI_DATA_DIR", str(_DEFAULT_DATA_DIR)))
DEMO_DIR = DATA_DIR / "demonstrations"
CKPT_DIR = DATA_DIR / "checkpoints"
LOG_DIR = DATA_DIR / "logs"
STATE_FILE = DATA_DIR / "state.json"

DISPLAY = os.environ.get("DISPLAY", ":99")
GAME_TITLE = os.environ.get("GAME_WINDOW_TITLE", "The Escapists")

# Image d'entrée du réseau : 192 × 144 en couleur (le jeu est en 960 × 720),
# soit un pixel réseau pour 5 × 5 pixels du jeu — tout reste lisible.
FRAME_WIDTH = 192
FRAME_HEIGHT = 144
FRAME_CHANNELS = 3
FRAME_STACK = 4
FPS = 6
HUD_DIM = 12

FONT_PATH = ROOT / "Data" / "fonts" / "Escapists.ttf"

# Chaque action = une touche du jeu (Readme.md) ; None = ne rien faire.
ACTIONS = [
    {"name": "attendre", "key": None, "hold": 0.0},
    {"name": "haut", "key": "z", "hold": 0.12},
    {"name": "bas", "key": "s", "hold": 0.12},
    {"name": "gauche", "key": "q", "hold": 0.12},
    {"name": "droite", "key": "d", "hold": 0.12},
    {"name": "action", "key": "a", "hold": 0.08},
    {"name": "interagir", "key": "e", "hold": 0.08},
    {"name": "combat", "key": "space", "hold": 0.08},
    {"name": "menu_haut", "key": "Up", "hold": 0.08},
    {"name": "menu_bas", "key": "Down", "hold": 0.08},
    {"name": "menu_gauche", "key": "Left", "hold": 0.08},
    {"name": "menu_droite", "key": "Right", "hold": 0.08},
    {"name": "valider", "key": "Return", "hold": 0.08},
    {"name": "annuler", "key": "Escape", "hold": 0.08},
    {"name": "inventaire", "key": "i", "hold": 0.08},
    {"name": "artisanat", "key": "c", "hold": 0.08},
    {"name": "utiliser", "key": "f", "hold": 0.08},
    {"name": "pause", "key": None, "hold": 0.6},
]
N_ACTIONS = len(ACTIONS)

# Récompenses (heuristiques, tirées de ce que le jeu affiche).
REWARD_CLOCK_STEP = 0.02      # le temps du jeu avance = on progresse
REWARD_MONEY_STEP = 0.5       # l'argent gagné (craft/vente)
REWARD_NEW_SCREEN = 0.05      # écran jamais vu = exploration
REWARD_ESCAPE = 10.0          # évasion détectée
REWARD_CAUGHT = -2.0          # détection / retour en cellule
PENALTY_STEP = -0.001         # coût par pas (évite le sur-place)
