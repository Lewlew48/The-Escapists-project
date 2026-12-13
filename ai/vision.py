"""Construction de ce que voit l'IA : une image de tuiles + des scalaires.

L'image est une fenetre de 25 x 19 tuiles centree sur le prisonnier. Six
canaux la composent :

0. sol praticable ;
1. mur / obstacle ;
2. objet interactif (bureau, gaine, grille, cloture, PNJ, cache) ;
3. gardien ;
4. prisonnier ;
5. objectif courant ;
6. gradient de distance vers l'objectif (aide a naviguer dans les gaines).

Les scalaires decrivent l'inventaire, la couche, le temps et la progression.
"""

import numpy as np

from . import config
from .course import CELL_DOOR_TILES, DESK_TARGET, ESCAPE_X
from .gamemap import BLOCKING_OBJECTS, WALKABLE_TILES

H, W = config.VIEW_H, config.VIEW_W


def _surface_cell(sim, x, y):
    """(praticable, objet) pour une case de surface."""
    if not sim.map.in_bounds(x, y):
        return False, None
    if sim.map.fence(x, y):
        return sim.fence_cut, "cloture"
    if sim.map.tile(x, y) not in WALKABLE_TILES:
        return False, None
    if (x, y) in CELL_DOOR_TILES:
        return False, "porte"
    obj = sim.map.object_at(1, x, y)
    name = obj.name if obj else None
    if name == "FORCED_PRISONER_DESK":
        walkable = sim.desk_state in ("carried", "placed")
        return walkable, "bureau"
    if name is not None and name.startswith("DOOR"):
        return name in ("DOOR_GENERAL_OUTSIDE",), "porte"
    if name in BLOCKING_OBJECTS:
        return False, name
    return True, name


def observe(sim):
    grid = np.zeros((config.OBS_CHANNELS, H, W), dtype=np.float32)
    cx, cy = sim.player[0], sim.player[1]
    ox, oy = cx - W // 2, cy - H // 2
    objective = sim.current_objective()
    field = {}
    field_max = 1
    if objective is not None:
        field = sim.map.distance_field(objective.layer, objective.stand[0], objective.stand[1])
        field_max = max(field.values()) if field else 1

    for wy in range(H):
        for wx in range(W):
            x, y = ox + wx, oy + wy
            if sim.layer == "surface":
                walkable, obj = _surface_cell(sim, x, y)
                above = sim.map.object_at(2, x, y)
                if above is not None and above.name in ("VENT", "VENT_SLATS"):
                    obj = above.name
                grid[0, wy, wx] = 1.0 if walkable else 0.0
                grid[1, wy, wx] = 0.0 if walkable else 1.0
                if obj:
                    if obj == "bureau":
                        grid[2, wy, wx] = 0.55 if sim.desk_state == "closed" else 1.0
                    elif obj == "cloture":
                        grid[2, wy, wx] = 0.35 if sim.fence_cut else 1.0
                    elif obj == "VENT":
                        grid[2, wy, wx] = 1.0 if sim.vent_open else 0.55
                    else:
                        grid[2, wy, wx] = 1.0
                if sim.desk_state == "placed" and sim.desk_pos == (x, y):
                    grid[2, wy, wx] = 1.0
            elif sim.layer == "vent":
                walkable = sim.map.vent_walkable(x, y)
                grid[0, wy, wx] = 1.0 if walkable else 0.0
                grid[1, wy, wx] = 0.0 if walkable else 1.0
                above = sim.map.object_at(2, x, y)
                if above is not None and above.name in ("VENT", "VENT_SLATS", "PRISONER_STASH"):
                    grid[2, wy, wx] = 1.0
                if (x, y) == sim.mission.stash and not sim.shovel:
                    grid[2, wy, wx] = 1.0
            else:  # under
                dug = (x, y) in sim.dug
                grid[0, wy, wx] = 1.0 if dug else 0.0
                grid[1, wy, wx] = 0.0 if dug else 1.0

            if (x, y) == sim.mission.trader and sim.layer == "surface":
                grid[2, wy, wx] = 1.0
            if sim.layer == "surface" and not sim.escaped:
                for guard in sim.guards:
                    if (guard.x, guard.y) == (x, y) and not guard.unconscious:
                        grid[3, wy, wx] = 1.0

            if (x, y) == (cx, cy):
                grid[4, wy, wx] = 1.0
            if objective is not None and (x, y) == objective.stand:
                grid[5, wy, wx] = 1.0
            if objective is not None:
                dist = field.get((sim.layer, x, y))
                if dist is not None:
                    grid[6, wy, wx] = 1.0 - min(dist, field_max) / field_max

    scalars = np.zeros(config.OBS_SCALARS, dtype=np.float32)
    total = max(1, len(sim.mission.objectives))
    scalars[0] = sim.objective_index / total
    remaining = max(0, config.GAME_LIMIT_SECONDS - (sim.time - config.DAY_START_SECONDS))
    scalars[1] = remaining / config.GAME_LIMIT_SECONDS
    scalars[2] = 1.0 if sim._has("Tournevis") else 0.0
    scalars[3] = 1.0 if sim._has("Pince") else 0.0
    scalars[4] = 1.0 if sim.shovel else 0.0
    scalars[5] = 1.0 if sim.carrying == "bureau" else 0.0
    scalars[6] = 1.0 if sim.desk_pos == DESK_TARGET else 0.0
    scalars[7] = 1.0 if sim.vent_open else 0.0
    scalars[8] = {"surface": 0.0, "vent": 0.5, "under": 1.0}[sim.layer]
    scalars[9] = 1.0 if sim.disguised else 0.0
    scalars[10] = 1.0 if sim.combat else 0.0
    nearest = min((max(abs(g.x - cx), abs(g.y - cy)) for g in sim.guards), default=10)
    scalars[11] = max(0.0, 1.0 - nearest / 10.0)
    scalars[12] = sim.vent_progress / 3.0
    scalars[13] = sim.fence_progress / 3.0
    if objective is not None:
        dist = field.get((sim.layer, cx, cy), field_max)
        scalars[14] = 1.0 - min(dist, field_max) / field_max
    scalars[15] = 0.0 if sim.desk_state == "closed" else 1.0
    return grid, scalars
