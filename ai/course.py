"""Le tutoriel transforme en mission d'evasion jouable par l'IA.

Les 18 etapes de ``Data/data_eng.dat`` (section ``Tut``) decrivent la sortie de
prison : ouvrir son bureau, deplacer le bureau sous la gaine, devisser la
gaine, s'y glisser, rejoindre le couloir, sortir dans la cour, couper la
cloture. Ce module fixe les objectifs, le point de depart, les PNJ et le plan
de l'expert (utilise pour l'imitation puis comme reference).
"""

from dataclasses import dataclass, field
from typing import Optional, Tuple

from . import config

Layer = str  # "surface" | "vent" | "under"


@dataclass
class Objective:
    id: str
    title: str
    detail: str
    layer: Layer
    stand: Tuple[int, int]
    tutorial_step: int
    click: Optional[Tuple[Layer, int, int]] = None

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "detail": self.detail,
            "layer": self.layer,
            "stand": list(self.stand),
            "click": list(self.click) if self.click else None,
            "tutorial_step": self.tutorial_step,
        }


# -- coordonnees relevees dans Data/Maps/tutorial.map ----------------------
SPAWN = (65, 38)
DESK = (66, 38)
DESK_TARGET = (64, 38)      # sous la gaine (64,37)
VENT = (64, 37)
SLATS = (75, 41)            # grille au-dessus du couloir
FENCE = (80, 50)            # tuile 96 de la cloture
FENCE_STAND = (79, 50)      # juste devant la porte de la cour
ESCAPE_X = 86
TRADER = (76, 43)           # Durden, dans le couloir
STASH = (69, 41)            # cache dans la gaine (couche 2)

# Portes de cellule verrouillees : la seule sortie est la gaine.
CELL_DOOR_TILES = ({(x, 40) for x in (58, 59, 60, 63, 64, 65, 68, 69, 70)}
                   | {(x, 44) for x in (58, 59, 60, 63, 64, 65, 68, 69, 70)})

OBJECTIVES = [
    Objective("open_desk", "Ouvrir le bureau",
              "Clic gauche sur le bureau pour prendre le tournevis et la pince.",
              "surface", (65, 38), 4, ("surface", *DESK)),
    Objective("move_desk", "Deplacer le bureau sous la gaine",
              "Clic droit sur le bureau, puis clic droit sur la case (64,38).",
              "surface", (65, 38), 5, ("surface", *DESK_TARGET)),
    Objective("climb_desk", "Monter sur le bureau",
              "Avancer sur le bureau pour atteindre la gaine.",
              "surface", DESK_TARGET, 6),
    Objective("unscrew_vent", "Devisser la gaine",
              "Clic gauche sur la gaine avec le tournevis (3 fois).",
              "surface", DESK_TARGET, 7, ("vent", *VENT)),
    Objective("enter_vent", "Entrer dans la gaine",
              "Clic gauche sur la gaine ouverte.",
              "vent", VENT, 8),
    Objective("crawl_vent", "Ramper jusqu'au couloir",
              "Suivre la gaine jusqu'a la grille au-dessus du couloir.",
              "vent", SLATS, 8),
    Objective("drop_corridor", "Descendre dans le couloir",
              "Action sur sa propre case pour passer par la grille.",
              "vent", SLATS, 8),
    Objective("reach_fence", "Rejoindre la cloture",
              "Sortir par la porte de la cour, a l'est du couloir.",
              "surface", FENCE_STAND, 15),
    Objective("cut_fence", "Couper la cloture",
              "Clic gauche sur la cloture avec la pince (3 fois).",
              "surface", FENCE_STAND, 15, ("surface", *FENCE)),
    Objective("escape", "S'evader",
              "Franchir la cloture et courir vers l'est.",
              "surface", (ESCAPE_X, 50), 18),
]

# Etapes du tutoriel non obligatoires, recompensees en bonus.
BONUS_STEPS = {
    "trade_disguise": "Acheter la tenue de garde a Durden (clic droit).",
    "find_shovel": "Fouiller la cache de la gaine pour trouver la pelle.",
    "dig_tunnel": "Creuser un tunnel avec la pelle et ressortir dehors.",
}


@dataclass
class Mission:
    objectives: list = field(default_factory=lambda: list(OBJECTIVES))
    spawn: Tuple[int, int] = SPAWN
    trader: Tuple[int, int] = TRADER
    stash: Tuple[int, int] = STASH
    guard_patrol: list = field(default_factory=lambda: [(58, 42), (70, 42)])
    guard_start: Tuple[int, int] = (58, 42)

    def to_dict(self) -> dict:
        return {
            "spawn": list(self.spawn),
            "objectives": [o.to_dict() for o in self.objectives],
            "bonus": BONUS_STEPS,
            "guard_patrol": [list(p) for p in self.guard_patrol],
            "trader": list(self.trader),
            "fence": list(FENCE),
        }


def tutorial_texts(game_root=None) -> dict:
    """Les 18 etapes du tutoriel anglais, lues dans ``data_eng.dat``."""
    try:
        from escapists import gamedata

        ini = gamedata.load_data(str(game_root or config.GAME_ROOT), "eng")
        section = dict(ini.section("Tut") or {})
        hints = dict(ini.section("Hovers") or {})
        return {"steps": section, "hovers": hints}
    except Exception:
        return {"steps": {}, "hovers": {}}


def intro_text(game_root=None) -> dict:
    """Intro et indices de la carte (``[Info]``), en anglais."""
    from .gamemap import PrisonMap

    info = PrisonMap(game_root=game_root).info()
    return {
        "map_name": info.get("MapName", "Tutorial"),
        "warden": info.get("Warden", "McMoth"),
        "hint1": info.get("Hint1", ""),
        "hint2": info.get("Hint2", ""),
        "hint3": info.get("Hint3", ""),
        "intro": info.get("Intro", ""),
    }
