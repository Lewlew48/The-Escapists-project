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


def _solid_grid(game_map, game_root):
    image = render.render_map(game_map, game_root, layer="Tiles").convert("L")
    pixels = image.load()
    grid = []
    for y in range(game_map.height):
        row = []
        for x in range(game_map.width):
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
        "zones": game_map.zones,
        "objects": objects,
        "spawn": _spawn(game_map, grid),
        "npcs": _npcs(game_map, grid),
        "map_png": "/map.png?name=%s&layer=Tiles&zones=0"
                   % game_map.filename.rsplit("/", 1)[-1][:-4],
    }


def world_for(game_root, name: str):
    """Monde d'une carte, ou None si le nom ne correspond a aucun fichier."""
    from . import serve

    game_map = serve._map(game_root, name)
    return None if game_map is None else build_world(game_map, game_root)
