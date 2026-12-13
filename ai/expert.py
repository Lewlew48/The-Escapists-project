"""Politique experte : execute le tutoriel pas a pas.

Elle sert a deux choses : verifier que le parcours est gagnable, et fournir
des demonstrations pour l'imitation (``bc.py``). Ce n'est pas l'IA finale :
c'est le professeur.
"""

from . import config
from .course import DESK, DESK_TARGET, FENCE_STAND, SLATS, VENT
from .sim import action_index


class Expert:
    def act(self, sim) -> int:
        objective = sim.current_objective()
        if objective is None:
            return action_index("wait")
        name = objective.id
        px, py = sim.player[0], sim.player[1]

        if name == "open_desk":
            if sim.adjacent_to(DESK):
                return self._click(sim, DESK, "left")
            return self._go(sim, (65, 38))

        if name == "move_desk":
            if sim.carrying is None:
                if sim.adjacent_to(DESK):
                    return self._click(sim, DESK, "right")
                return self._go(sim, (65, 38))
            if (px, py) != (65, 38):
                return self._go(sim, (65, 38))
            return self._click(sim, DESK_TARGET, "right")

        if name == "climb_desk":
            if (px, py) == DESK_TARGET:
                return action_index("wait")
            return self._go(sim, DESK_TARGET)

        if name in ("unscrew_vent", "enter_vent"):
            if (px, py) != DESK_TARGET:
                return self._go(sim, DESK_TARGET)
            return self._click(sim, VENT, "left")

        if name == "crawl_vent":
            if (px, py) == SLATS:
                return action_index("wait")
            return self._go(sim, SLATS)

        if name == "drop_corridor":
            return action_index("use")

        if name in ("reach_fence", "cut_fence"):
            if (px, py) != FENCE_STAND:
                return self._go(sim, FENCE_STAND)
            if name == "cut_fence":
                return self._click(sim, (FENCE_STAND[0] + 1, FENCE_STAND[1]), "left")
            return action_index("wait")

        if name == "escape":
            step = sim.path_step(86, 50)
            if step is not None:
                return step
            return action_index("move", "east")

        return action_index("wait")

    # -- helpers -----------------------------------------------------------
    def _go(self, sim, target):
        step = sim.path_step(target[0], target[1])
        if step is not None:
            return step
        # Repli : avancer vers la cible, sinon attendre.
        direction = sim.direction_to(target)
        if direction is not None:
            return action_index("move", direction)
        return action_index("wait")

    def _click(self, sim, target, button):
        direction = sim.direction_to(target)
        if direction is None:
            return action_index("wait")
        return action_index(button, direction)


def run_episode(sim, max_steps=None):
    """Joue une partie complete avec l'expert et rend le bilan."""
    sim.reset()
    expert = Expert()
    steps = 0
    limit = max_steps or config.MAX_STEPS
    while not sim.done and steps < limit:
        sim.step(expert.act(sim))
        steps += 1
    return {
        "escaped": sim.escaped,
        "steps": steps,
        "time": sim.time - config.DAY_START_SECONDS,
        "reward": sim.reward_total,
        "objective": sim.objective_index,
        "caught": sim.caught,
    }
