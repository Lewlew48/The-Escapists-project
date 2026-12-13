"""Constantes partagees : carte, actions, temps, recompenses, hyperparametres."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GAME_ROOT = Path(os.environ.get("ESCAPISTS_ROOT", str(ROOT)))
TOOLS_DIR = ROOT / "re" / "tools"
DATA_DIR = Path(os.environ.get("AI_DATA_DIR", str(ROOT / "ai-data")))

MAP_NAME = "tutorial"
TILE = 16

# Fenetre de vision de l'IA (en tuiles) : 25 x 19 = 400 x 304 px.
VIEW_W, VIEW_H = 25, 19

# Temps : 1 pas = 5 secondes de jeu, une partie dure 1 heure de jeu.
STEP_GAME_SECONDS = 5
GAME_LIMIT_SECONDS = 3600
DAY_START_SECONDS = 7 * 3600
DEFAULT_TIME_SCALE = 10
MAX_TIME_SCALE = 60
MAX_STEPS = GAME_LIMIT_SECONDS // STEP_GAME_SECONDS

# Selection du meilleur modele toutes les 100 iterations d'entrainement.
EVAL_EVERY = 100
EVAL_EPISODES = 3

# -- espace d'actions -------------------------------------------------------
# 4 deplacements + 8 clics gauches + 8 clics droits + 1 action sur sa tuile.
DIRS8 = (
    ("north", (0, -1)),
    ("north_east", (1, -1)),
    ("east", (1, 0)),
    ("south_east", (1, 1)),
    ("south", (0, 1)),
    ("south_west", (-1, 1)),
    ("west", (-1, 0)),
    ("north_west", (-1, -1)),
)
MOVE_DIRS = (
    ("north", (0, -1)),
    ("south", (0, 1)),
    ("west", (-1, 0)),
    ("east", (1, 0)),
)

ACTIONS = [{"name": "wait", "kind": "wait"}]
for _label, _delta in MOVE_DIRS:
    ACTIONS.append({"name": "move_" + _label, "kind": "move", "dir": _delta})
for _label, _delta in DIRS8:
    ACTIONS.append({"name": "left_click_" + _label, "kind": "left", "dir": _delta})
for _label, _delta in DIRS8:
    ACTIONS.append({"name": "right_click_" + _label, "kind": "right", "dir": _delta})
ACTIONS.append({"name": "use_tile", "kind": "use"})
N_ACTIONS = len(ACTIONS)

# -- touches du jeu (ecran REMAP KEYS fourni, disposition AZERTY) -----------
KEYS_AZERTY = {
    "up": "z",
    "down": "s",
    "left": "q",
    "right": "d",
    "action1": "a",
    "action2": "e",
    "combat": "space",
}
KEYS_QWERTY = {
    "up": "w",
    "down": "s",
    "left": "a",
    "right": "d",
    "action1": "a",
    "action2": "e",
    "combat": "space",
}

# -- recompenses ------------------------------------------------------------
REWARD_STEP = -0.01
REWARD_POTENTIAL = 0.05      # par tuile gagnee vers l'objectif courant
REWARD_OBJECTIVE = 1.0
REWARD_CAUGHT = -2.0
REWARD_ILLEGAL = -0.02
REWARD_ESCAPE = 10.0
REWARD_TIME_BONUS = 5.0      # bonus * temps restant / limite

# -- reseau -----------------------------------------------------------------
OBS_CHANNELS = 7
OBS_SCALARS = 16
HIDDEN = 128
GAMMA = 0.99
LAMBDA = 0.95
CLIP = 0.2
ENTROPY = 0.005
VALUE_COEF = 0.25
REWARD_SCALE = 0.1
LR = 5e-5
ANCHOR = 1.0
BATCH_STEPS = 192
EPOCHS = 2
BC_EPOCHS = 8
BC_LR = 1e-3
SEED = 7
