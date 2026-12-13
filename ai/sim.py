"""Le jeu de test : une prison jouable, construite sur la carte du tutoriel.

Le simulateur reprend la geometrie reelle de ``tutorial.map`` (cellule, gaines,
couloir, porte de la cour, cloture) et les objets du jeu (bureau, lit, gaine,
cache, PNJ). L'IA agit avec 22 actions : 4 deplacements, 8 clics gauches,
8 clics droits et une action sur sa propre case.

Le temps avance de 5 secondes de jeu par pas ; une partie dure une heure de
jeu (720 pas), sauf evasion avant.
"""

import math
import random
from collections import deque

from . import config
from .course import (CELL_DOOR_TILES, DESK, DESK_TARGET, ESCAPE_X, FENCE,
                     FENCE_STAND, Mission, OBJECTIVES, SLATS, SPAWN, STASH,
                     TRADER, VENT)
from .gamemap import BLOCKING_OBJECTS, PrisonMap

DIRS = {name: delta for name, delta in config.DIRS8}
MOVE_DIRS = {name: delta for name, delta in config.MOVE_DIRS}

# Objets du decor qui ne bloquent pas le passage.
PASSABLE_OBJECTS = {"LIGHT", "CABLE_TV", "SECURITY_CAMERA", "PAINTING", "POSTER"}
# Portes franchissables sans cle dans le parcours.
OPEN_DOORS = {"DOOR_GENERAL_OUTSIDE"}


def action_index(kind: str, direction: str = None) -> int:
    for index, action in enumerate(config.ACTIONS):
        if action["kind"] != kind:
            continue
        if direction is None or action.get("dir") == DIRS.get(direction):
            return index
    raise KeyError((kind, direction))


class Guard:
    """Gardien qui patrouille le couloir et detecte les prisonniers."""

    def __init__(self, patrol, start, vision=3):
        self.patrol = list(patrol)
        self.index = 0
        self.x, self.y = start
        self.dir = (1, 0)
        self.vision = vision
        self.step_count = 0
        self.unconscious = False
        self.target = self.patrol[(self.index + 1) % len(self.patrol)]

    def advance(self):
        if self.unconscious:
            return
        self.step_count += 1
        if self.step_count % 2:
            return
        tx, ty = self.target
        dx = (tx > self.x) - (tx < self.x)
        dy = (ty > self.y) - (ty < self.y)
        if dx or dy:
            self.dir = (dx, dy)
            self.x += dx
            self.y += dy
        if (self.x, self.y) == self.target:
            self.index = (self.index + 1) % len(self.patrol)
            self.target = self.patrol[(self.index + 1) % len(self.patrol)]

    def sees(self, x, y, blocked) -> bool:
        if self.unconscious:
            return False
        dx, dy = x - self.x, y - self.y
        if max(abs(dx), abs(dy)) > self.vision:
            return False
        if max(abs(dx), abs(dy)) <= 1:
            return True
        # Cone de vision : produit scalaire avec la direction du regard.
        if dx * self.dir[0] + dy * self.dir[1] <= 0:
            return False
        steps = max(abs(dx), abs(dy))
        for i in range(1, steps):
            px = round(self.x + dx * i / steps)
            py = round(self.y + dy * i / steps)
            if blocked(px, py):
                return False
        return True


class Sim:
    """Etat complet d'une partie et application des actions."""

    def __init__(self, mission=None, seed=0, prison_map=None):
        self.map = prison_map or PrisonMap()
        self.mission = mission or Mission()
        self.rng = random.Random(seed)
        self.reset()

    # -- cycle de vie ------------------------------------------------------
    def reset(self, seed=None):
        if seed is not None:
            self.rng = random.Random(seed)
        self.player = list(self.mission.spawn) + ["surface"]
        self.layer = "surface"
        self.carrying = None
        self.desk_state = "closed"        # closed | open | carried | placed
        self.desk_pos = None
        self.vent_progress = 0
        self.vent_open = False
        self.fence_progress = 0
        self.fence_cut = False
        self.inventory = {}
        self.money = 50
        self.combat = False
        self.disguised = False
        self.shovel = False
        self.objective_index = 0
        self.time = config.DAY_START_SECONDS
        self.steps = 0
        self.caught = 0
        self.escaped = False
        self.done = False
        self.reward_total = 0.0
        self.last_reward = 0.0
        self.last_event = "Depart dans la cellule."
        self._objective_reward = 0.0
        self.dug = set()
        self.bonus = set()
        self.logs = []
        self.guards = [Guard(self.mission.guard_patrol, self.mission.guard_start)]
        self._potential = self._potential_now()
        self._log("reset", "Nouvelle partie : cellule 3, 07:00.")
        return self.observe()

    # -- observations ------------------------------------------------------
    def observe(self):
        from . import vision

        return vision.observe(self)

    def _potential_now(self) -> float:
        objective = self.current_objective()
        if objective is None:
            return 0.0
        distance = self.map.distance(self.layer, self.player[0], self.player[1],
                                     objective.layer, objective.stand[0],
                                     objective.stand[1])
        return -float(min(distance, 500))

    def current_objective(self):
        if self.objective_index >= len(self.mission.objectives):
            return None
        return self.mission.objectives[self.objective_index]

    # -- helpers de position ----------------------------------------------
    def _passable(self, layer, x, y) -> bool:
        if not self.map.in_bounds(x, y):
            return False
        if layer == "vent":
            return self.map.vent_walkable(x, y)
        if layer == "under":
            return True
        if self.map.fence(x, y):
            return self.fence_cut
        if (x, y) in CELL_DOOR_TILES:
            return False
        from .gamemap import WALKABLE_TILES

        if self.map.tile(x, y) not in WALKABLE_TILES:
            return False
        obj = self.map.object_at(1, x, y)
        if obj is None:
            return True
        name = obj.name
        if name in PASSABLE_OBJECTS:
            return True
        if name == "FORCED_PRISONER_DESK":
            # Le bureau d'origine libere la case une fois souleve ou pose.
            return self.desk_state in ("carried", "placed")
        if name in BLOCKING_OBJECTS:
            return self.desk_state == "placed" and self.desk_pos == (x, y)
        if name.startswith("DOOR"):
            return name in OPEN_DOORS
        return True

    def _object_at(self, layer, x, y):
        obj = self.map.object_at(1 if layer == "surface" else 2, x, y)
        return obj.name if obj else None

    def _adjacent(self, x, y, target) -> bool:
        return max(abs(x - target[0]), abs(y - target[1])) == 1

    def _has(self, item) -> bool:
        return self.inventory.get(item, 0) > 0

    def _give(self, item, count=1):
        self.inventory[item] = self.inventory.get(item, 0) + count

    # -- boucle principale -------------------------------------------------
    def step(self, action: int):
        if self.done:
            return self.observe(), 0.0, True, self.info()

        before_potential = self._potential
        spec = config.ACTIONS[action]
        self.last_event = ""
        self._apply(spec)
        self.steps += 1
        self.time += config.STEP_GAME_SECONDS

        for guard in self.guards:
            guard.advance()
        self._check_detection()

        # Progression d'objectif atteinte par la position.
        objective = self.current_objective()
        if objective is not None:
            if (objective.id == "climb_desk" and self.layer == "surface"
                    and (self.player[0], self.player[1]) == DESK_TARGET
                    and self.desk_state == "placed"):
                self._complete("climb_desk")
            elif (objective.id == "crawl_vent" and self.layer == "vent"
                  and (self.player[0], self.player[1]) == SLATS):
                self._complete("crawl_vent")
            elif (objective.id == "reach_fence" and self.layer == "surface"
                  and (self.player[0], self.player[1]) == FENCE_STAND):
                self._complete("reach_fence")
            elif (objective.id == "escape" and self.layer == "surface"
                  and self.player[0] >= ESCAPE_X):
                self._complete("escape")

        # Recompense : pas de temps, potentiel, objectif, penalites.
        after_potential = self._potential_now()
        reward = config.REWARD_STEP
        reward += config.REWARD_POTENTIAL * (after_potential - before_potential)
        reward += getattr(self, "_objective_reward", 0.0)
        self._objective_reward = 0.0
        self._potential = after_potential

        if self.time >= config.DAY_START_SECONDS + config.GAME_LIMIT_SECONDS and not self.done:
            self.done = True
            self.last_event = "Temps ecoule (1 h de jeu) : episode termine."
            self._log("timeout", self.last_event)

        self.reward_total += reward
        self.last_reward = reward
        self._log(spec["name"], self.last_event)
        return self.observe(), reward, self.done, self.info()

    def _apply(self, spec):
        kind = spec["kind"]
        if kind == "wait":
            self.last_event = "Attend."
            return
        if kind == "move":
            dx, dy = spec["dir"]
            self._move(self.player[0] + dx, self.player[1] + dy)
            return
        if kind in ("left", "right"):
            dx, dy = spec["dir"]
            self._interact(self.player[0] + dx, self.player[1] + dy, kind)
            return
        if kind == "use":
            self._use_current()

    # -- deplacement -------------------------------------------------------
    def _move(self, x, y):
        layer = self.layer
        if layer == "surface" and self.map.fence(x, y) and not self.fence_cut:
            self.last_event = "La cloture bloque le passage."
            self.reward_total += config.REWARD_ILLEGAL
            return
        if not self._passable(layer, x, y):
            self.last_event = "Obstacle : impossible d'avancer."
            return
        self.player = [x, y, layer]
        if layer == "under":
            self.dug.add((x, y))
            self.last_event = "Creuse vers (%d,%d)." % (x, y)
        elif layer == "vent":
            self.last_event = "Rampe dans la gaine."
        else:
            self.last_event = "Avance."

    # -- interactions ------------------------------------------------------
    def _interact(self, x, y, button):
        layer = self.layer
        if not self.map.in_bounds(x, y):
            self.last_event = "Clic dans le vide."
            return
        obj = self._object_at(layer, x, y)
        tile = self.map.tile(x, y)
        px, py = self.player[0], self.player[1]

        if button == "left":
            # Bureau de la cellule.
            if obj == "FORCED_PRISONER_DESK" and layer == "surface":
                if self.desk_state in ("closed", "open"):
                    self._open_desk()
                return
            # Gaine : objet de la couche 2, vue depuis la cellule.
            above = self.map.object_at(2, x, y)
            vent_here = obj == "VENT" or (above is not None and above.name == "VENT")
            if layer == "surface" and vent_here:
                if not self.vent_open:
                    if (px, py) == DESK_TARGET and self.desk_state == "placed":
                        if self._has("Tournevis"):
                            self.vent_progress += 1
                            self.last_event = "Devissage de la gaine %d/3." % self.vent_progress
                            if self.vent_progress >= 3:
                                self.vent_open = True
                                self._complete("unscrew_vent")
                        else:
                            self.last_event = "Il faut un tournevis."
                    else:
                        self.last_event = "Montez sur le bureau sous la gaine."
                else:
                    if (px, py) == DESK_TARGET and self.desk_state == "placed":
                        self.layer = "vent"
                        self.player = [VENT[0], VENT[1], "vent"]
                        self.last_event = "Entre dans la gaine."
                        self._complete("enter_vent")
                    else:
                        self.last_event = "Montez sur le bureau pour entrer."
                return
            # Cloture.
            if layer == "surface" and self.map.fence(x, y):
                self._cut_fence()
                return
            # PNJ / gardien / cache / porte.
            if obj == "AI_NPC_SPAWN" or (x, y) == self.mission.trader:
                self.last_event = "Durden vous ignore. Clic droit pour commercer."
                return
            guard = self._guard_at(x, y)
            if guard is not None:
                if guard.unconscious:
                    self._give("Tenue de garde")
                    self.disguised = True
                    self.last_event = "Fouille le gardien : tenue de garde recuperee."
                elif self.combat:
                    guard.unconscious = True
                    self.last_event = "Le gardien est assomme."
                else:
                    self.last_event = "Gardien : passez en mode combat (Espace)."
                return
            if obj == "PRISONER_STASH":
                self._find_shovel()
                return
            if obj and obj.startswith("DOOR"):
                self.last_event = "Porte : %s." % ("ouverte" if obj in OPEN_DOORS else "verrouillee")
                return
            self.last_event = "Rien a faire ici."
            return

        # -- clic droit ----------------------------------------------------
        if obj == "FORCED_PRISONER_DESK" and layer == "surface":
            if self.desk_state in ("closed", "open"):
                self.desk_state = "carried"
                self.carrying = "bureau"
                self.desk_pos = None
                self.last_event = "Bureau souleve."
            return
        if self.carrying == "bureau" and layer == "surface":
            if self._place_desk(x, y):
                return
        if layer == "surface" and self.map.fence(x, y):
            self._cut_fence()
            return
        if obj == "PRISONER_STASH":
            self._find_shovel()
            return
        if obj == "STURDY_SHOVEL" or obj == "SHOVEL":
            self.shovel = True
            self._give("Pelle")
            self.last_event = "Pelle recuperee."
            return
        if (x, y) == self.mission.trader:
            if self.money >= 50 and not self.disguised:
                self.money -= 50
                self.disguised = True
                self._give("Tenue de garde")
                self.last_event = "Achat a Durden : tenue de garde (50 $)."
                self._bonus("trade_disguise")
            else:
                self.last_event = "Durden : pas assez d'argent."
            return
        if self.shovel and layer == "surface" and not self.carrying:
            self.layer = "under"
            self.player = [px, py, "under"]
            self.dug = {(px, py)}
            self.last_event = "Creuse vers le sous-sol."
            return
        guard = self._guard_at(x, y)
        if guard is not None:
            self.last_event = "Profil du gardien."
            return
        self.last_event = "Rien a faire ici."

    def _use_current(self):
        px, py = self.player[0], self.player[1]
        if self.layer == "vent":
            if self._object_at("vent", px, py) == "VENT_SLATS":
                self.layer = "surface"
                self.player = [px, py, "surface"]
                self.last_event = "Descend dans le couloir par la grille."
                self._complete("drop_corridor")
            else:
                self.last_event = "Rien a utiliser dans la gaine."
            return
        if self.layer == "under":
            self.layer = "surface"
            self.player = [px, py, "surface"]
            self.last_event = "Ressort a la surface."
            self._bonus("dig_tunnel")
            if px >= ESCAPE_X:
                self._complete("escape")
            return
        self.last_event = "Rien a utiliser ici."

    # -- actions specifiques ----------------------------------------------
    def _open_desk(self):
        self.desk_state = "open"
        for item in ("Tournevis", "Pince", "Ruban adhesif", "Feuille de metal"):
            self._give(item)
        self.last_event = "Bureau ouvert : tournevis, pince, ruban, metal."
        self._complete("open_desk")

    def _place_desk(self, x, y) -> bool:
        if (x, y) == (self.player[0], self.player[1]):
            self.last_event = "Impossible de poser le bureau sur soi."
            return False
        if not self.map.surface_walkable(x, y):
            self.last_event = "Case trop occupee pour le bureau."
            return False
        self.carrying = None
        self.desk_state = "placed"
        self.desk_pos = (x, y)
        self.last_event = "Bureau pose en (%d,%d)." % (x, y)
        if (x, y) == DESK_TARGET:
            self._complete("move_desk")
        return True

    def _cut_fence(self):
        if not self._has("Pince"):
            self.last_event = "Il faut une pince pour couper la cloture."
            return
        self.fence_progress += 1
        self.last_event = "Coupe la cloture %d/3." % self.fence_progress
        if self.fence_progress >= 3:
            self.fence_cut = True
            self.last_event = "Cloture coupee : la voie est libre."
            self._complete("cut_fence")

    def _find_shovel(self):
        if self.shovel:
            self.last_event = "La cache est vide."
            return
        self.shovel = True
        self._give("Pelle")
        self.money += 25
        self.last_event = "Cache fouillee : pelle et 25 $."
        self._bonus("find_shovel")

    def _guard_at(self, x, y):
        for guard in self.guards:
            if (guard.x, guard.y) == (x, y):
                return guard
        return None

    def _check_detection(self):
        if self.layer != "surface" or self.disguised or self.escaped:
            return
        px, py = self.player[0], self.player[1]
        if not (41 <= py <= 43 and 55 <= px <= 81):
            return
        for guard in self.guards:
            if guard.sees(px, py, lambda x, y: not self.map.surface_walkable(x, y)):
                self.caught += 1
                self.time += 120
                self.last_event = "Repere par un gardien : retour en cellule (+2 min)."
                self.reward_total += config.REWARD_CAUGHT
                self._objective_reward = getattr(self, "_objective_reward", 0.0) + config.REWARD_CAUGHT
                self.player = [SPAWN[0], SPAWN[1], "surface"]
                self.layer = "surface"
                if self.carrying:
                    self.carrying = None
                    self.desk_state = "closed"
                    self.desk_pos = None
                return

    # -- objectifs ---------------------------------------------------------
    def _complete(self, objective_id):
        objective = self.current_objective()
        if objective is None or objective.id != objective_id:
            return
        self.objective_index += 1
        self._objective_reward = getattr(self, "_objective_reward", 0.0) + config.REWARD_OBJECTIVE
        self.last_event = (self.last_event + " " if self.last_event else "") \
            + "Objectif reussi : %s." % objective.title
        self._log("objective", self.last_event)
        if self.objective_index >= len(self.mission.objectives):
            self._finish_escape()

    def _bonus(self, key):
        if key in self.bonus:
            return
        self.bonus.add(key)
        self._objective_reward = getattr(self, "_objective_reward", 0.0) + 0.5
        self.last_event += " Bonus : %s." % key

    def _finish_escape(self):
        if self.escaped:
            return
        self.escaped = True
        self.done = True
        remaining = max(0, config.GAME_LIMIT_SECONDS
                        - (self.time - config.DAY_START_SECONDS))
        bonus = config.REWARD_TIME_BONUS * remaining / config.GAME_LIMIT_SECONDS
        self._objective_reward = getattr(self, "_objective_reward", 0.0) + config.REWARD_ESCAPE + bonus
        self.last_event = "EVASION ! Temps restant : %d min." % (remaining // 60)
        self._log("escape", self.last_event)

    # -- journal -----------------------------------------------------------
    def _log(self, action, event=""):
        self.logs.append({
            "n": self.steps,
            "t": int(self.time),
            "clock": clock_text(self.time),
            "action": action,
            "event": event,
            "objective": (self.current_objective().id
                          if self.current_objective() else "fini"),
            "pos": [self.player[0], self.player[1]],
            "layer": self.layer,
            "reward": round(self.last_reward, 3),
        })
        if len(self.logs) > 2000:
            del self.logs[:500]

    # -- export pour l'interface ------------------------------------------
    def info(self) -> dict:
        objective = self.current_objective()
        return {
            "escaped": self.escaped,
            "done": self.done,
            "caught": self.caught,
            "reward": round(self.reward_total, 2),
            "objective": objective.to_dict() if objective else None,
            "objective_index": self.objective_index,
            "objectives_total": len(self.mission.objectives),
            "bonus": sorted(self.bonus),
        }

    def snapshot(self) -> dict:
        objective = self.current_objective()
        return {
            "player": [self.player[0], self.player[1]],
            "layer": self.layer,
            "carrying": self.carrying,
            "desk": {"state": self.desk_state, "pos": list(self.desk_pos) if self.desk_pos else None},
            "vent": {"progress": self.vent_progress, "open": self.vent_open},
            "fence": {"progress": self.fence_progress, "cut": self.fence_cut},
            "inventory": dict(self.inventory),
            "money": self.money,
            "combat": self.combat,
            "disguised": self.disguised,
            "shovel": self.shovel,
            "time": int(self.time),
            "clock": clock_text(self.time),
            "remaining": max(0, config.GAME_LIMIT_SECONDS - (self.time - config.DAY_START_SECONDS)),
            "steps": self.steps,
            "guards": [{"x": g.x, "y": g.y, "dir": list(g.dir),
                        "unconscious": g.unconscious} for g in self.guards],
            "trader": list(self.mission.trader),
            "stash": list(self.mission.stash),
            "objective": objective.to_dict() if objective else None,
            "objective_index": self.objective_index,
            "objectives_total": len(self.mission.objectives),
            "escaped": self.escaped,
            "done": self.done,
            "caught": self.caught,
            "reward": round(self.reward_total, 2),
            "last_event": self.last_event,
            "logs": self.logs[-120:],
            "log_count": len(self.logs),
            "bonus": sorted(self.bonus),
            "dug": [list(cell) for cell in sorted(self.dug)],
        }

    # -- outils pour l'expert ---------------------------------------------
    def path_step(self, tx, ty):
        """Premier deplacement du plus court chemin (meme couche)."""
        start = (self.player[0], self.player[1])
        goal = (tx, ty)
        if start == goal:
            return None
        queue = deque([start])
        parent = {start: None}
        while queue:
            x, y = queue.popleft()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nxt = (x + dx, y + dy)
                if nxt in parent or not self._passable(self.layer, *nxt):
                    continue
                parent[nxt] = (x, y)
                if nxt == goal:
                    queue.clear()
                    break
                queue.append(nxt)
        if goal not in parent:
            return None
        node = goal
        while parent[node] is not None and parent[parent[node]] is not None:
            node = parent[node]
        dx, dy = node[0] - start[0], node[1] - start[1]
        for name, delta in config.MOVE_DIRS:
            if delta == (dx, dy):
                return action_index("move", name)
        return None

    def adjacent_to(self, target) -> bool:
        return self._adjacent(self.player[0], self.player[1], target)

    def direction_to(self, target):
        dx = (target[0] > self.player[0]) - (target[0] < self.player[0])
        dy = (target[1] > self.player[1]) - (target[1] < self.player[1])
        for name, delta in config.DIRS8:
            if delta == (dx, dy):
                return name
        return None


def clock_text(seconds: int) -> str:
    seconds = int(seconds) % (24 * 3600)
    return "%02d:%02d" % (seconds // 3600, (seconds % 3600) // 60)


def distance(a, b) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])
