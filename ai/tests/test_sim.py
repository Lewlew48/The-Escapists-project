import unittest

import numpy as np

from ai import config
from ai.expert import run_episode
from ai.gamemap import PrisonMap
from ai.sim import Sim


class MapTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prison = PrisonMap()

    def test_dimensions(self):
        self.assertEqual((self.prison.width, self.prison.height), (96, 93))
        self.assertEqual(self.prison.map.tileset, "perks")

    def test_vent_network_connects_cell_to_corridor(self):
        from collections import deque

        start, goal = (64, 37), (75, 41)
        seen = {start}
        queue = deque([start])
        while queue:
            x, y = queue.popleft()
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                node = (x + dx, y + dy)
                if node not in seen and self.prison.vent_walkable(*node):
                    seen.add(node)
                    queue.append(node)
        self.assertIn(goal, seen)

    def test_cell_door_is_locked(self):
        sim = Sim()
        self.assertFalse(sim._passable("surface", 64, 40))
        self.assertFalse(sim._passable("surface", 63, 40))

    def test_fence_blocks_until_cut(self):
        sim = Sim()
        self.assertFalse(sim._passable("surface", 80, 50))
        sim.fence_cut = True
        self.assertTrue(sim._passable("surface", 80, 50))


class SimTest(unittest.TestCase):
    def test_observation_shapes(self):
        sim = Sim()
        grid, scalars = sim.observe()
        self.assertEqual(grid.shape, (config.OBS_CHANNELS, config.VIEW_H, config.VIEW_W))
        self.assertEqual(scalars.shape, (config.OBS_SCALARS,))
        self.assertTrue(np.isfinite(grid).all())
        self.assertTrue(np.isfinite(scalars).all())

    def test_expert_escapes(self):
        sim = Sim(seed=1)
        result = run_episode(sim)
        self.assertTrue(result["escaped"])
        self.assertLess(result["steps"], 220)
        self.assertGreater(result["reward"], 0)
        self.assertEqual(result["objective"], len(sim.mission.objectives))

    def test_time_limit(self):
        sim = Sim()
        sim.time = config.DAY_START_SECONDS + config.GAME_LIMIT_SECONDS
        sim.step(0)
        self.assertTrue(sim.done)
        self.assertFalse(sim.escaped)


if __name__ == "__main__":
    unittest.main()
