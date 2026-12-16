"""Monde jouable construit a partir d'une carte decompilee.

Les fichiers du jeu ne contiennent pas de grille de collision : le moteur
decide de la solidite d'une case d'apres son image. On retrouve donc la
collision en mesurant la luminance du rendu ``Tiles`` : les murs et les
mobilieres sont sombres, les sols et les couloirs sont clairs. Le seuil a ete
cale en verifiant que les zones nommees de la carte restent atteignables.
"""

from . import maps, render

TILE = 16
SOLID_LUMINANCE = 110
WAYPOINT_GUARD = "AI_WP_GUARD_GENERAL"
WAYPOINT_PRISONER = "AI_WP_PRISONER_GENERAL"

# Grillage d'enceinte, commun aux atlas ``tiles_*.gif`` (verifie sur l'atlas
# ``perks`` : 20 a 25 et 91-92 sont le grillage, 18 une grille interieure).
PERIMETER_TILES = {20, 21, 22, 23, 24, 25, 91, 92}
VENT_FLOOR = {26, 27}
VENT_OBJECTS = ("VENT", "VENT_SLATS")


# Les atlas partagent la meme disposition : ces indices ont le meme role sur
# toutes les cartes, quelle que soit leur teinte (un mur clair de ``pcpen`` ou
# une marche sombre de ``perks`` trompaient la luminance). Les autres tuiles
# changent de role selon l'atlas et restent jugees a la luminance.
WALL_TILES = {4, *range(6, 16), 18, 20, 21, 22, 23, 24, 25, 56, 90, 91, 92}
FLOOR_TILES = {0, 1, 2, 3, 51, 66, 67, 68, 69, 96, 97}       # 96/97 : marches
# Atlas qui s'ecartent de la disposition commune : ``pcpen`` a des marches
# droites (57, 58, 70, 71) et diagonales (48, 49), du beton sombre (19), de
# l'asphalte (72-75, 98-100) et des tapis (94, 95) ; ``TOL`` des tapis
# (93-95) ; ``DTAF`` (rochers) est entierement juge a la luminance.
TILESET_FLOORS = {"pcpen": {19, 48, 49, 57, 58, 70, 71, 72, 73, 74, 75, 94, 95,
                            98, 99, 100},
                  "TOL": {93, 94, 95}}
LUMINANCE_ONLY = {"DTAF"}


def _tile_solidity(tileset, tile):
    """1 mur, 0 sol, None quand seule l'image peut trancher."""
    if tileset in LUMINANCE_ONLY:
        return None
    if tile in FLOOR_TILES or tile in TILESET_FLOORS.get(tileset, ()):
        return 0
    if tile in WALL_TILES:
        return 1
    return None


def _solid_grid(game_map, game_root):
    image = render.render_map(game_map, game_root, layer="Tiles").convert("L")
    pixels = image.load()
    tiles = game_map.layers["Tiles"]
    grid = []
    for y in range(game_map.height):
        row = []
        for x in range(game_map.width):
            known = _tile_solidity(game_map.tileset, tiles[y][x])
            if known is not None:
                row.append(known)
                continue
            total = 0
            for yy in range(y * TILE, y * TILE + TILE):
                for xx in range(x * TILE, x * TILE + TILE):
                    total += pixels[xx, yy]
            row.append(1 if total / (TILE * TILE) < SOLID_LUMINANCE else 0)
        grid.append(row)
    return grid


def _walkable(grid, x, y) -> bool:
    return (0 <= y < len(grid) and 0 <= x < len(grid[0]) and not grid[y][x])


def _spawn(game_map, grid):
    """Case libre a cote du lit du joueur, sinon premiere case libre."""
    for wanted in ("FORCED_PRISONER_BED", "BED"):
        for obj in game_map.objects:
            if obj.name != wanted or obj.level != 1:
                continue
            for dx, dy in ((0, 1), (1, 0), (-1, 0), (0, -1), (1, 1), (-1, 1)):
                x, y = obj.x + dx, obj.y + dy
                if _walkable(grid, x, y):
                    return {"x": x * TILE + TILE // 2, "y": y * TILE + TILE - 2}
    for y, row in enumerate(grid):
        for x, solid in enumerate(row):
            if not solid:
                return {"x": x * TILE + TILE // 2, "y": y * TILE + TILE - 2}
    return {"x": TILE // 2, "y": TILE - 2}


def _npcs(game_map, grid):
    """PNJ poses sur les waypoints du jeu : gardiens et detenus."""
    npcs = []
    for obj in game_map.objects:
        if obj.level != 1:
            continue
        if obj.name == WAYPOINT_GUARD:
            kind = "guard"
        elif obj.name == WAYPOINT_PRISONER:
            kind = "inmate"
        else:
            continue
        if _walkable(grid, obj.x, obj.y):
            npcs.append({"kind": kind, "x": obj.x * TILE + TILE // 2,
                         "y": obj.y * TILE + TILE - 2})
    return npcs


def _perimeter(game_map):
    """Rectangle englobant les clotures et murs d'enceinte (en tuiles)."""
    cells = [(x, y) for y, row in enumerate(game_map.layers["Tiles"])
             for x, tile in enumerate(row) if tile in PERIMETER_TILES]
    if not cells:
        return [0, 0, game_map.width - 1, game_map.height - 1]
    xs = [x for x, _ in cells]
    ys = [y for _, y in cells]
    return [min(xs), min(ys), max(xs), max(ys)]


def _vents(game_map):
    """Gaines d'aeration praticables (couche ``Vents``).

    Dans les atlas, 26 et 27 sont le sol des gaines ; les autres tuiles de la
    couche en sont les parois. Une grille (objet ``VENT`` ou ``VENT_SLATS`` du
    niveau 2) se trouve sur une case vide entre deux parois : on l'ouvre aussi.
    Une ligne par rangee : ``1`` praticable, ``2`` paroi, ``0`` hors gaine.
    """
    openings = {(obj.x, obj.y) for obj in game_map.objects
                if obj.level == 2 and obj.name in VENT_OBJECTS}

    def cell(x, y, tile):
        if tile in VENT_FLOOR or (x, y) in openings:
            return "1"                            # sol de gaine
        return "2" if tile else "0"               # paroi / hors des gaines

    return ["".join(cell(x, y, tile) for x, tile in enumerate(row))
            for y, row in enumerate(game_map.layers.get("Vents") or [])]


def build_world(game_map, game_root) -> dict:
    """Tout ce dont la page de jeu a besoin pour une carte."""
    grid = _solid_grid(game_map, game_root)
    objects = [{"x": obj.x, "y": obj.y, "name": obj.name}
               for obj in game_map.objects
               if obj.level == 1 and not obj.name.startswith("AI_")]
    return {
        "file": game_map.filename,
        "info": game_map.info,
        "size": {"width": game_map.width, "height": game_map.height},
        "solid": ["".join(str(value) for value in row) for row in grid],
        "tiles": [list(row) for row in game_map.layers["Tiles"]],
        "perimeter": _perimeter(game_map),
        "zones": game_map.zones,
        "jobs": game_map.jobs,
        "objects": objects,
        "vents": _vents(game_map),
        "vent_objects": [{"x": obj.x, "y": obj.y, "name": obj.name}
                         for obj in game_map.objects
                         if obj.level == 2 and obj.name in VENT_OBJECTS],
        "tutorial": game_map.is_tutorial,
        "routine_set": game_map.info.get("RoutineSet") or "MinSec",
        "spawn": _spawn(game_map, grid),
        "npcs": _npcs(game_map, grid),
        "map_png": "/map.png?name=%s&layer=Tiles&zones=0"
                   % game_map.filename.rsplit("/", 1)[-1][:-4],
        "vents_png": "/map.png?name=%s&layer=Vents&zones=0"
                     % game_map.filename.rsplit("/", 1)[-1][:-4],
    }


def world_for(game_root, name: str):
    """Monde d'une carte, ou None si le nom ne correspond a aucun fichier."""
    from . import serve

    game_map = serve._map(game_root, name)
    return None if game_map is None else build_world(game_map, game_root)
