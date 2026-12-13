"""Renforcement par PPO (Proximal Policy Optimization).

L'agent part des poids d'imitation (``bc.py``) puis ameliore sa politique avec
les recompenses du simulateur. Aucun LLM : uniquement un CNN acteur-critique
et des gradients calcules a la main.
"""

import numpy as np

from . import config, nn
from .sim import Sim


def collect(net, sim, steps, rng, deterministic=False, on_step=None):
    grids, scalars, actions, logps, values = [], [], [], [], []
    rewards, dones = [], []
    episodes = []
    ep_reward, ep_steps = 0.0, 0
    if sim.done:
        sim.reset()
    for _ in range(steps):
        grid, scal = sim.observe()
        action, logp, value = net.act(grid, scal, deterministic=deterministic, rng=rng)
        _, reward, done, info = sim.step(action)
        grids.append(grid)
        scalars.append(scal)
        actions.append(action)
        logps.append(logp)
        values.append(value)
        rewards.append(reward)
        dones.append(1.0 if done else 0.0)
        ep_reward += reward
        ep_steps += 1
        if on_step is not None:
            on_step(action, reward, info, sim)
        if sim.done:
            episodes.append({"escaped": sim.escaped, "steps": ep_steps,
                             "reward": round(ep_reward, 2),
                             "objective": sim.objective_index,
                             "caught": sim.caught})
            sim.reset()
            ep_reward, ep_steps = 0.0, 0
    grid, scal = sim.observe()
    _, _, last_value = net.act(grid, scal, deterministic=True)
    batch = {
        "grids": np.stack(grids),
        "scalars": np.stack(scalars),
        "actions": np.array(actions, dtype=np.int64),
        "logps": np.array(logps, dtype=np.float32),
        "values": np.array(values, dtype=np.float32),
        "rewards": np.array(rewards, dtype=np.float32),
        "dones": np.array(dones, dtype=np.float32),
        "last_value": float(last_value),
    }
    return batch, episodes


def gae(batch):
    rewards = batch["rewards"] * config.REWARD_SCALE
    values, dones = batch["values"], batch["dones"]
    adv = np.zeros_like(rewards)
    last = 0.0
    for t in range(len(rewards) - 1, -1, -1):
        next_value = batch["last_value"] if t == len(rewards) - 1 else values[t + 1]
        nonterminal = 1.0 - dones[t]
        delta = rewards[t] + config.GAMMA * next_value * nonterminal - values[t]
        last = delta + config.GAMMA * config.LAMBDA * nonterminal * last
        adv[t] = last
    returns = adv + values
    adv = (adv - adv.mean()) / (adv.std() + 1e-6)
    batch["advantages"] = adv.astype(np.float32)
    batch["returns"] = returns.astype(np.float32)
    return batch


def update(net, batch, rng, epochs=config.EPOCHS, minibatch=64, ref_net=None):
    n = len(batch["actions"])
    stats = {"policy_loss": 0.0, "value_loss": 0.0, "entropy": 0.0, "kl": 0.0,
             "anchor": 0.0}
    batches = 0
    stop = False
    for _ in range(epochs):
        if stop:
            break
        order = rng.permutation(n)
        for start in range(0, n, minibatch):
            idx = order[start:start + minibatch]
            x, s = batch["grids"][idx], batch["scalars"][idx]
            actions = batch["actions"][idx]
            old_logp = batch["logps"][idx]
            adv = batch["advantages"][idx]
            ret = batch["returns"][idx]
            logits, value, cache = net.forward(x, s)
            logp = nn.log_softmax(logits)
            logp_a = logp[np.arange(len(idx)), actions]
            kl = float((old_logp - logp_a).mean())
            ratio = np.exp(logp_a - old_logp)
            surr1 = ratio * adv
            surr2 = np.clip(ratio, 1 - config.CLIP, 1 + config.CLIP) * adv
            policy_loss = -float(np.minimum(surr1, surr2).mean())
            active = (surr1 <= surr2).astype(np.float32)
            dlogp_a = -adv * ratio * active / len(idx)

            probs = np.exp(logp)
            entropy = -float((probs * logp).sum(axis=1).mean())
            dlogits = -dlogp_a[:, None] * probs
            dlogits[np.arange(len(idx)), actions] += dlogp_a
            dlogits += (config.ENTROPY * probs
                        * (logp + (-(probs * logp).sum(axis=1))[:, None])) / len(idx)

            anchor = 0.0
            if ref_net is not None:
                ref_logits, _, _ = ref_net.forward(x, s)
                ref_logp = nn.log_softmax(ref_logits)
                ref_probs = np.exp(ref_logp)
                anchor = float((probs * (logp - ref_logp)).sum(axis=1).mean())
                # KL(policy || reference) : garde-fou autour de l'imitation.
                dlogits += config.ANCHOR * (probs - ref_probs) / len(idx)

            value_loss = 0.5 * float(((value - ret) ** 2).mean())
            dvalue = np.clip(config.VALUE_COEF * (value - ret) / len(idx), -0.5, 0.5)

            grads = net.backward(cache, dlogits.astype(np.float32),
                                 dvalue.astype(np.float32))
            net.apply(grads)
            stats["policy_loss"] += policy_loss
            stats["value_loss"] += value_loss
            stats["entropy"] += entropy
            stats["kl"] += kl
            stats["anchor"] += anchor
            batches += 1
            if kl > 0.08:
                stop = True
                break
    for key in stats:
        stats[key] = round(stats[key] / max(1, batches), 4)
    return stats


def evaluate(net, sim, episodes=3, seed=0):
    rng = np.random.default_rng(seed)
    results = []
    for _ in range(episodes):
        sim.reset(seed=int(rng.integers(1 << 30)))
        while not sim.done:
            grid, scal = sim.observe()
            action, _, _ = net.act(grid, scal, deterministic=True)
            sim.step(action)
        results.append({"escaped": sim.escaped, "steps": sim.steps,
                        "objective": sim.objective_index,
                        "reward": round(sim.reward_total, 2),
                        "caught": sim.caught})
    escaped = [r for r in results if r["escaped"]]
    return {
        "results": results,
        "escape_rate": len(escaped) / len(results),
        "best_steps": min((r["steps"] for r in escaped), default=None),
        "best_objective": max(r["objective"] for r in results),
        "mean_reward": round(sum(r["reward"] for r in results) / len(results), 2),
    }


def train_iteration(net, sim, steps=config.BATCH_STEPS, rng=None,
                    deterministic=False, on_step=None, ref_net=None):
    rng = rng or np.random.default_rng()
    net.optimizer.lr = config.LR
    reference = ref_net or net.clone()
    batch, episodes = collect(net, sim, steps, rng, deterministic=deterministic,
                              on_step=on_step)
    gae(batch)
    stats = update(net, batch, rng, ref_net=reference)
    stats["episodes"] = episodes
    stats["steps"] = steps
    stats["mean_reward"] = round(float(batch["rewards"].sum()), 2)
    return stats
