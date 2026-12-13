"""Reseau acteur-critique : CNN sur l'image de tuiles + scalaires.

Le reseau produit 22 logits d'action et une valeur d'etat. Il est ecrit a la
main en NumPy pour rester lisible et sans dependance : ``forward`` renvoie les
sorties et un cache, ``backward`` propage les gradients.
"""

import numpy as np

from . import config, nn


class PolicyValueNet:
    def __init__(self, seed=config.SEED):
        rng = np.random.default_rng(seed)
        c = config.OBS_CHANNELS
        flat = 24 * 10 * 13
        self.flat = flat
        self.in_channels = c + config.OBS_SCALARS
        self.params = {
            "w1": nn.he((12, self.in_channels, 3, 3), rng), "b1": nn.zeros((12,)),
            "w2": nn.he((24, 12, 3, 3), rng), "b2": nn.zeros((24,)),
            "w3": nn.he((flat + config.OBS_SCALARS, config.HIDDEN), rng),
            "b3": nn.zeros((config.HIDDEN,)),
            "w4": nn.he((config.HIDDEN, config.N_ACTIONS), rng),
            "b4": nn.zeros((config.N_ACTIONS,)),
            "w5": nn.zeros((config.HIDDEN, 1)), "b5": nn.zeros((1,)),
        }
        self.optimizer = nn.Adam(self.params, lr=config.LR)

    # -- propagation -------------------------------------------------------
    def forward(self, x, s):
        p = self.params
        # Les scalaires sont aussi diffuses comme des plans constants : le
        # reseau convolutif ne peut pas les ignorer.
        n = x.shape[0]
        extra = np.broadcast_to(s[:, :, None, None],
                                (n, config.OBS_SCALARS, x.shape[2], x.shape[3]))
        inp = np.concatenate([x, extra], axis=1).astype(np.float32)
        c1, k1 = nn.conv_forward(inp, p["w1"], p["b1"], stride=2, pad=1)
        r1 = nn.relu(c1)
        c2, k2 = nn.conv_forward(r1, p["w2"], p["b2"], stride=1, pad=1)
        r2 = nn.relu(c2)
        flat = r2.reshape(r2.shape[0], -1)
        h0 = np.concatenate([flat, s], axis=1)
        h1, k3 = nn.dense_forward(h0, p["w3"], p["b3"])
        r3 = nn.relu(h1)
        logits, k4 = nn.dense_forward(r3, p["w4"], p["b4"])
        value, k5 = nn.dense_forward(r3, p["w5"], p["b5"])
        cache = (k1, r1, k2, r2, flat, h0, k3, r3, k4, k5)
        return logits.astype(np.float32), value[:, 0].astype(np.float32), cache

    def backward(self, cache, dlogits, dvalue):
        p = self.params
        k1, r1, k2, r2, flat, h0, k3, r3, k4, k5 = cache
        dr3 = dlogits @ p["w4"].T + dvalue[:, None] @ p["w5"].T
        dw4 = r3.T @ dlogits
        db4 = dlogits.sum(axis=0)
        dw5 = r3.T @ dvalue[:, None]
        db5 = np.array([dvalue.sum()], dtype=np.float32)
        dh1 = dr3 * (r3 > 0)
        dh0, dw3, db3 = nn.dense_backward(dh1, k3)
        dflat = dh0[:, :self.flat].reshape(r2.shape)
        dc2 = dflat * (r2 > 0)
        dr1, dw2, db2 = nn.conv_backward(dc2, k2)
        dc1 = dr1 * (r1 > 0)
        _, dw1, db1 = nn.conv_backward(dc1, k1)
        return {
            "w1": dw1, "b1": db1, "w2": dw2, "b2": db2, "w3": dw3,
            "b3": db3, "w4": dw4, "b4": db4, "w5": dw5, "b5": db5,
        }

    # -- choix d'action ----------------------------------------------------
    def act(self, grid, scalars, deterministic=False, rng=None):
        x = grid[None, ...]
        s = scalars[None, :]
        logits, value, _ = self.forward(x, s)
        logp = nn.log_softmax(logits)[0]
        if deterministic:
            action = int(np.argmax(logp))
        else:
            probs = np.exp(logp).astype(np.float64)
            probs = probs / probs.sum()
            action = int((rng or np.random).choice(len(probs), p=probs))
        return action, float(logp[action]), float(value[0])

    # -- apprentissage -----------------------------------------------------
    def apply(self, grads):
        self.optimizer.step(self.params, grads)

    def save(self, path, meta=None):
        payload = {key: value for key, value in self.params.items()}
        payload["__meta__"] = np.array([str(meta or {})])
        np.savez_compressed(path, **payload)

    def load(self, path):
        data = np.load(path, allow_pickle=False)
        for key in self.params:
            if key in data:
                self.params[key] = data[key].astype(np.float32)
        return self

    def copy_from(self, other):
        for key in self.params:
            self.params[key] = other.params[key].copy()

    def clone(self):
        clone = PolicyValueNet()
        clone.copy_from(self)
        return clone
