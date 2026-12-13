"""Lecture des ressources decompilees : carte du tutoriel, tuiles, objets.

Le module s'appuie sur l'outillage de ``re/tools`` (deja verifie dans ce
depot) : il dechiffre ``Data/Maps/tutorial.map`` et expose une grille
utilisable par le simulateur et par l'IA.

Trois couches sont utilisees :

* ``surface`` : le sol et les murs de la carte (tuiles 1..100) ;
* ``vent``    : le reseau de gaines (section ``[Vents]``, 964 cases reliees) ;
* ``under``   : le sol creuse par le joueur (vide au depart).
"""

import sys
from collections import deque
from pathlib import Path

from . import config

if str(config.TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(config.TOOLS_DIR))

from escapists.maps import GameMap  # noqa: E402  (apres ajustement du chemin)

# Tuiles sur lesquelles on peut marcher : sols, pave, herbe.
WALKABLE_TILES = {0, 1, 2, 3, 19, 51, 56} | set(range(66, 74)) | {81}

# Objets qui bloquent le passage (mobilier). Les portes et les objets muraux
# (lumiere, camera, affiche) ne bloquent pas.
BLOCKING_OBJECTS = {
    "BED", "FORCED_PRISONER_BED", "SOLITARY_BED", "GUARD_BED", "MEDICAL_BED",
    "TOILET", "PERSONAL_DESK", "FORCED_PRISONER_DESK", "DINING_TABLE",
    "CHAIR", "CABINET", "SERVING_TABLE", "CUTLERY_TABLE", "OVEN", "FREEZER",
    "WASHING_MACHINE", "TRAINING_TREADMILL", "TRAINING_WEIGHT",
    "TRAINING_INTERNET", "SUN_LOUNGER", "VISITATION_PLAYER_SEAT",
    "VISITATION_GUEST_SEAT", "PAYPHONE", "PRISONER_STASH",
}

# La cloture du tutoriel : deux tuiles 96 dans le passage est du couloir.
FENCE_TILES = {(80, 50), (80, 51)}
# Passages surface <-> gaine du parcours (objets VENT / VENT_SLATS).
VENT_LINKS = {(64, 37), (75, 41)}


class PrisonMap:
    """Vue pratique de la carte du tutoriel pour le simulateur."""

    def __init__(self, map_name: str = config.MAP_NAME, game_root=None):
        root = Path(game_root or config.GAME_ROOT)
        self.path = root / "Data" / "Maps" / (map_name + ".map")
        self.map = GameMap.load(self.path)
        self.width = self.map.width
        self.height = self.map.height
        self.tiles = self.map.layers["Tiles"]
        self.vents = self.map.layers["Vents"]
        self.objects = {}
        for obj in self.map.objects:
            self.objects.setdefault((obj.level, obj.x, obj.y), obj)
        self._distance_cache = {}
        self._graph = None

    # -- tuiles ------------------------------------------------------------
    def tile(self, x: int, y: int) -> int:
        if 0 <= x < self.width and 0 <= y < self.height:
            return self.tiles[y][x]
        return -1

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def object_at(self, layer: int, x: int, y: int):
        return self.objects.get((layer, x, y))

    def object_name(self, layer: int, x: int, y: int):
        obj = self.object_at(layer, x, y)
        return obj.name if obj else None

    def blocks(self, x: int, y: int) -> bool:
        obj = self.object_at(1, x, y)
        return bool(obj and obj.name in BLOCKING_OBJECTS)

    def surface_walkable(self, x: int, y: int) -> bool:
        if not self.in_bounds(x, y):
            return False
        if self.tiles[y][x] not in WALKABLE_TILES:
            return False
        return not self.blocks(x, y)

    def vent_walkable(self, x: int, y: int) -> bool:
        return self.in_bounds(x, y) and self.vents[y][x] != 0

    def fence(self, x: int, y: int) -> bool:
        return (x, y) in FENCE_TILES

    # -- graphe multi-couches (surface + gaines) --------------------------
    def graph(self):
        """Graphe ``(layer, x, y)`` surface+gaines servant aux distances.

        Les portes de cellule sont fermees : la seule sortie de la cellule est
        la gaine. La cloture est consideree franchissable pour la planification
        (elle le devient apres decoupage).
        """
        if self._graph is not None:
            return self._graph
        nodes = {}
        for y in range(self.height):
            for x in range(self.width):
                if self.surface_walkable(x, y) or self.fence(x, y):
                    nodes[("surface", x, y)] = []
                if self.vent_walkable(x, y):
                    nodes[("vent", x, y)] = []
        for (layer, x, y), edges in nodes.items():
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                other = (layer, x + dx, y + dy)
                if other in nodes:
                    edges.append(other)
        for x, y in VENT_LINKS:
            surface = ("surface", x, y)
            vent = ("vent", x, y)
            if surface in nodes and vent in nodes:
                nodes[surface].append(vent)
                nodes[vent].append(surface)
        self._graph = nodes
        return nodes

    def distance_field(self, layer: str, x: int, y: int):
        """Distances BFS depuis ``(layer, x, y)`` vers tout le graphe."""
        key = (layer, x, y)
        if key in self._distance_cache:
            return self._distance_cache[key]
        graph = self.graph()
        start = (layer, x, y)
        distances = {start: 0}
        if start not in graph:
            # Cible non marchable (objet) : on part des voisins.
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                node = (layer, x + dx, y + dy)
                if node in graph:
                    distances[node] = 0
        queue = deque(distances)
        while queue:
            node = queue.popleft()
            for other in graph.get(node, ()):
                if other not in distances:
                    distances[other] = distances[node] + 1
                    queue.append(other)
        self._distance_cache[key] = distances
        return distances

    def distance(self, layer, x, y, target_layer, tx, ty) -> int:
        field = self.distance_field(target_layer, tx, ty)
        return field.get((layer, x, y), 10_000)

    # -- zones et textes ---------------------------------------------------
    def zone(self, name: str):
        return self.map.zones.get(name)

    def zone_of(self, x: int, y: int):
        px, py = x * config.TILE + config.TILE // 2, y * config.TILE + config.TILE // 2
        for name, rect in self.map.zones.items():
            if rect and rect[0] <= px <= rect[2] and rect[1] <= py <= rect[3]:
                return name
        return None

    def info(self) -> dict:
        return dict(self.map.info)
