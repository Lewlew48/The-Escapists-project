"""Chargement des cartes ``Data/Maps/*.map``.

Une carte est un fichier INI chiffre (Blowfish ECB, cle ``mothking``) dont les
sections decrivent une prison :

``[Info]``
    metadonnees : nom, gardiens, detenus, tileset, musique, type de carte...
``[Jobs]``
    quels ateliers sont ouverts (1/0).
``[Zones]``
    rectangles nommes (``x1_y1_x2_y2`` en pixels) : ronde, cellule du joueur,
    cantine, douches, ateliers, coffres...
``[Perim]``
    limites de la carte en pixels (``Top``/``Bottom``/``Left``/``Right``).
``[Objects]``
    objets places : ``index=xXyXidXcouche`` (id du registre ``objects.json``,
    couche 0 = sous-sol, 1 = monde, 2 = gaines, 3 = toit).
``[Tiles]`` / ``[Vents]`` / ``[Roof]`` / ``[Underground]``
    une ligne par rangee (``0=12_12_0_..._``), une valeur par colonne.

Les grilles font 93 rangees x 96 colonnes sur les cartes standards.
"""

from collections import Counter

from . import crypto
from .inifile import IniFile
from .objects import object_name

TILE_SIZE = 16
LAYERS = ("Tiles", "Vents", "Roof", "Underground")


class WorldObject:
    """Un objet place sur une carte."""

    __slots__ = ("x", "y", "id", "level")

    def __init__(self, x: int, y: int, id: int, level: int):
        self.x, self.y, self.id, self.level = x, y, id, level

    @property
    def name(self) -> str:
        return object_name(self.id)

    def to_dict(self) -> dict:
        return {"x": self.x, "y": self.y, "id": self.id,
                "level": self.level, "name": self.name}

    def __repr__(self):
        return "<%s %s @%d,%d>" % (self.name, self.id, self.x, self.y)


class GameMap:
    """Une carte de prison dechiffree."""

    def __init__(self, ini: IniFile, filename: str = ""):
        self.ini = ini
        self.filename = filename
        self.info = dict(ini.section("Info") or {})
        self.jobs = dict(ini.section("Jobs") or {})
        self.zones = {key: self._parse_rect(value)
                      for key, value in (ini.section("Zones") or {}).items()}
        self.perim = dict(ini.section("Perim") or {})
        self.objects = [self._parse_object(value)
                        for _, value in (ini.section("Objects") or {}).items()]
        self.objects = [obj for obj in self.objects if obj.id]
        self.layers = {name: self._parse_grid(ini.section(name))
                       for name in LAYERS}

    # -- chargement --------------------------------------------------------
    @classmethod
    def load(cls, path) -> "GameMap":
        with open(path, "rb") as handle:
            text = crypto.decrypt(handle.read())
        ini = IniFile.parse(text.decode("cp1252", errors="replace"))
        return cls(ini, str(path))

    # -- analyse -----------------------------------------------------------
    @staticmethod
    def _parse_rect(value: str):
        parts = [int(p) for p in value.split("_") if p.strip()]
        return tuple(parts) if len(parts) == 4 else None

    @staticmethod
    def _parse_object(value: str) -> WorldObject:
        x, y, id_, level = (int(p) for p in value.strip().split("x"))
        return WorldObject(x, y, id_, level)

    @staticmethod
    def _parse_grid(section):
        if not section:
            return []
        rows = []
        for key in sorted(section, key=int):
            rows.append([int(v) for v in section[key].split("_") if v != ""])
        return rows

    # -- acces -------------------------------------------------------------
    @property
    def width(self) -> int:
        return len(self.layers["Tiles"][0]) if self.layers["Tiles"] else 0

    @property
    def height(self) -> int:
        return len(self.layers["Tiles"])

    @property
    def is_tutorial(self) -> bool:
        return self.filename.replace("\\", "/").rsplit("/", 1)[-1].lower() == "tutorial.map"

    @property
    def tileset(self) -> str:
        # La frame « tutorial » de l'exe charge Data\images\tiles_tutorial.gif
        # et ground_tutorial.gif en dur, quel que soit le Tileset de la carte.
        if self.is_tutorial:
            return "tutorial"
        return self.info.get("Tileset", "perks")

    @property
    def floor(self) -> str:
        return self.info.get("Floor", self.tileset)

    def tile_at(self, layer: str, x: int, y: int) -> int:
        return self.layers[layer][y][x]

    def object_counts(self) -> Counter:
        return Counter(obj.name for obj in self.objects)

    def to_dict(self) -> dict:
        return {
            "file": self.filename,
            "info": self.info,
            "jobs": self.jobs,
            "zones": self.zones,
            "perim": self.perim,
            "size": {"width": self.width, "height": self.height},
            "objects": [obj.to_dict() for obj in self.objects],
            "object_counts": dict(self.object_counts().most_common()),
            "tiles_used": sorted({tile for row in self.layers["Tiles"]
                                  for tile in row if tile}),
        }

    # -- ecriture ----------------------------------------------------------
    def save(self, path) -> None:
        """Rechiffre la carte telle qu'elle a ete chargee."""
        data = self.ini.to_bytes("cp1252")
        with open(path, "wb") as handle:
            handle.write(crypto.encrypt(data))
