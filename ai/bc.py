"""Imitation du tutoriel (behavior cloning) avec DAgger.

L'expert de ``expert.py`` sert de professeur. On entraine d'abord le CNN sur
ses parties, puis on le laisse jouer et on etiquette ses propres etats avec
l'action de l'expert (DAgger) : cela corrige les petites erreurs qui
s'accumulent quand on imite une trajectoire parfaite.
"""

import json

import numpy as np

from . import config, nn
from .expert import Expert
from .model import PolicyValueNet
from .sim import Sim


def _episode(sim, expert, net=None, rng=None, max_steps=config.MAX_STEPS, mix=0.7,
             cap_per_objective=24):
    grids, scalars, actions = [], [], []
    seen = set()
    sim.reset()
    steps = 0
    while not sim.done and steps < max_steps:
        grid, scal = sim.observe()
        expert_action = expert.act(sim)
        objective = sim.current_objective()
        key = (objective.id if objective else "done", sim.layer,
               sim.player[0], sim.player[1], sim.desk_state, sim.carrying,
               sim.vent_open, sim.vent_progress, sim.fence_progress)
        # On ne garde chaque etat qu'une fois : les boucles de la politique
        # (et les longues rangees de gaine) n'ecrasent plus les etapes rares.
        if key not in seen:
            seen.add(key)
            grids.append(grid)
            scalars.append(scal)
            actions.append(expert_action)
        if net is None:
            action = expert_action
        else:
            policy_action, _, _ = net.act(grid, scal, deterministic=False, rng=rng)
            action = policy_action if rng.random() < mix else expert_action
        sim.step(action)
        steps += 1
    return grids, scalars, actions


def _train_epochs(net, grids, scalars, actions, epochs, rng, progress=None, tag=""):
    order = np.arange(len(actions))
    history = []
    for epoch in range(epochs):
        rng.shuffle(order)
        total_loss, correct = 0.0, 0
        for start in range(0, len(order), 64):
            batch = order[start:start + 64]
            x, s, a = grids[batch], scalars[batch], actions[batch]
            logits, _, cache = net.forward(x, s)
            logp = nn.log_softmax(logits)
            chosen = logp[np.arange(len(a)), a]
            loss = -float(chosen.mean())
            dlogits = np.exp(logp)
            dlogits[np.arange(len(a)), a] -= 1.0
            dlogits /= len(a)
            grads = net.backward(cache, dlogits.astype(np.float32),
                                 np.zeros(len(a), dtype=np.float32))
            net.apply(grads)
            total_loss += loss * len(a)
            correct += int((logits.argmax(axis=1) == a).sum())
        entry = {"epoch": epoch + 1, "loss": round(total_loss / len(actions), 4),
                 "accuracy": round(correct / len(actions), 3), "tag": tag}
        history.append(entry)
        if progress:
            progress(entry)
    return history


def train(episodes=8, epochs=6, rounds=2, net=None, seed=config.SEED,
          progress=None):
    rng = np.random.default_rng(seed)
    sim = Sim(seed=seed)
    expert = Expert()
    net = net or PolicyValueNet(seed=seed)
    net.optimizer.lr = config.BC_LR

    grids, scalars, actions = [], [], []
    for _ in range(episodes):
        g, s, a = _episode(sim, expert)
        grids.extend(g)
        scalars.extend(s)
        actions.extend(a)
    grids = np.stack(grids)
    scalars = np.stack(scalars)
    actions = np.array(actions, dtype=np.int64)
    history = _train_epochs(net, grids, scalars, actions, epochs, rng,
                            progress, "expert")

    for round_index in range(rounds):
        g, s, a = [], [], []
        for _ in range(3):
            eg, es, ea = _episode(sim, expert, net=net, rng=rng,
                                  max_steps=220, mix=0.6)
            g.extend(eg)
            s.extend(es)
            a.extend(ea)
        grids = np.concatenate([grids, np.stack(g)])
        scalars = np.concatenate([scalars, np.stack(s)])
        actions = np.concatenate([actions, np.array(a, dtype=np.int64)])
        history += _train_epochs(net, grids, scalars, actions, 3, rng,
                                 progress, "dagger-%d" % (round_index + 1))

    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    net.save(config.DATA_DIR / "bc.npz", {"kind": "bc", "samples": len(actions)})
    (config.DATA_DIR / "bc.json").write_text(
        json.dumps({"history": history, "samples": len(actions)}, indent=2),
        encoding="utf-8")
    return net, history
