import tempfile
import unittest
from pathlib import Path

import numpy as np

from ai import config, nn
from ai.model import PolicyValueNet


class ModelTest(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(0)
        self.net = PolicyValueNet()
        self.x = self.rng.standard_normal(
            (2, config.OBS_CHANNELS, config.VIEW_H, config.VIEW_W)).astype(np.float32) * 0.1
        self.s = self.rng.standard_normal((2, config.OBS_SCALARS)).astype(np.float32) * 0.1

    def test_forward_shapes(self):
        logits, value, _ = self.net.forward(self.x, self.s)
        self.assertEqual(logits.shape, (2, config.N_ACTIONS))
        self.assertEqual(value.shape, (2,))
        self.assertTrue(np.isfinite(logits).all())
        self.assertTrue(np.isfinite(value).all())

    def test_gradients(self):
        logits, value, cache = self.net.forward(self.x, self.s)
        cot = (self.rng.standard_normal(logits.shape) * 0.1).astype(np.float32)
        cot_v = (self.rng.standard_normal(value.shape) * 0.1).astype(np.float32)
        grads = self.net.backward(cache, cot, cot_v)

        def loss():
            out, val, _ = self.net.forward(self.x, self.s)
            return float((out * cot).sum() + (val * cot_v).sum())

        for key, index in (("w1", (2, 1, 1, 2)), ("w3", (10, 20)), ("w4", (3, 5))):
            param = self.net.params[key]
            old = float(param[index])
            eps = 1e-3
            param[index] = old + eps
            up = loss()
            param[index] = old - eps
            down = loss()
            param[index] = old
            numeric = (up - down) / (2 * eps)
            analytic = float(grads[key][index])
            self.assertLess(abs(numeric - analytic), 2e-3, key)

    def test_save_and_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "model.npz"
            self.net.save(path, {"kind": "test"})
            other = PolicyValueNet(seed=99)
            other.load(path)
            for key in self.net.params:
                self.assertTrue(np.allclose(self.net.params[key], other.params[key]))

    def test_act(self):
        action, logp, value = self.net.act(self.x[0], self.s[0], deterministic=True)
        self.assertIn(action, range(config.N_ACTIONS))
        self.assertTrue(np.isfinite(logp))
        self.assertTrue(np.isfinite(value))


if __name__ == "__main__":
    unittest.main()
