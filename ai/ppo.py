"""Apprentissage par renforcement (PPO) sur le jeu réel."""

import json
import time

import numpy as np
import torch
import torch.nn.functional as F

from . import config, dataset, env as game_env, model

CHUNK = 32


def _state_dict(task: str, **extra) -> dict:
    payload = {"task": task, "updated": time.time(), **extra}
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    config.STATE_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


class PPO:
    def __init__(self, lr: float = 3e-4, gamma: float = 0.99, lam: float = 0.95,
                 clip: float = 0.2, epochs: int = 4, entropy: float = 0.01):
        self.gamma, self.lam, self.clip = gamma, lam, clip
        self.epochs, self.entropy = epochs, entropy
        self.net = model.PolicyNet()
        self.optimizer = torch.optim.Adam(self.net.parameters(), lr=lr)

    # -- reprise d'un entraînement précédent ------------------------------
    def resume(self) -> bool:
        """Reprend le dernier checkpoint, ou démarre depuis l'imitation."""
        checkpoint = config.CKPT_DIR / "ppo.pt"
        if checkpoint.is_file():
            try:
                extra = model.load(checkpoint, self.net)
            except RuntimeError:
                print("[ppo] checkpoint d'une ancienne taille d'image ignoré", flush=True)
            else:
                if extra.get("optimizer"):
                    self.optimizer.load_state_dict(extra["optimizer"])
                return True
        imitation = config.CKPT_DIR / "bc.pt"
        if imitation.is_file():
            try:
                model.load(imitation, self.net)
            except RuntimeError:
                print("[ppo] bc.pt d'une ancienne taille d'image ignoré", flush=True)
            else:
                print("[ppo] départ depuis l'imitation (bc.pt)", flush=True)
        return False

    # -- collecte ---------------------------------------------------------
    def collect(self, environment: game_env.GameEnv, steps: int):
        observations, huds, actions, logps, values, rewards, dones = [], [], [], [], [], [], []
        observation = environment.reset()
        state = None
        for _ in range(steps):
            obs = torch.from_numpy(observation["frame"]).unsqueeze(0)
            hud = torch.from_numpy(observation["hud"]).unsqueeze(0)
            action, logp, value, state = self.net.act(obs, hud, state)
            observation, reward, done, _ = environment.step(action)
            observations.append(obs.squeeze(0))
            huds.append(hud.squeeze(0))
            actions.append(action)
            logps.append(logp)
            values.append(value)
            rewards.append(reward)
            dones.append(done)
            if done:
                break
        return {
            "obs": torch.stack(observations),
            "hud": torch.stack(huds),
            "actions": torch.tensor(actions, dtype=torch.long),
            "logp": torch.tensor(logps, dtype=torch.float32),
            "values": torch.tensor(values, dtype=torch.float32),
            "rewards": rewards,
            "dones": dones,
        }

    # -- mise à jour ------------------------------------------------------
    def update(self, batch: dict) -> dict:
        rewards = batch["rewards"]
        dones = batch["dones"]
        values = batch["values"].tolist()

        advantages, last = [], 0.0
        for index in reversed(range(len(rewards))):
            next_value = 0.0 if index == len(rewards) - 1 else values[index + 1]
            mask = 0.0 if dones[index] else 1.0
            delta = rewards[index] + self.gamma * next_value * mask - values[index]
            last = delta + self.gamma * self.lam * mask * last
            advantages.append(last)
        advantages.reverse()
        returns = torch.tensor([a + v for a, v in zip(advantages, values)], dtype=torch.float32)
        advantages = torch.tensor(advantages, dtype=torch.float32)
        advantages = (advantages - advantages.mean()) / (advantages.std() + 1e-6)

        total_loss = 0.0
        for _ in range(self.epochs):
            for start in range(0, len(rewards), CHUNK):
                stop = min(start + CHUNK, len(rewards))
                logits, value, _, _ = self.net(
                    batch["obs"][start:stop], batch["hud"][start:stop])
                distribution = torch.distributions.Categorical(logits=logits)
                new_logp = distribution.log_prob(batch["actions"][start:stop])
                ratio = torch.exp(new_logp - batch["logp"][start:stop])
                adv = advantages[start:stop]
                policy_loss = -torch.min(
                    ratio * adv,
                    torch.clamp(ratio, 1 - self.clip, 1 + self.clip) * adv).mean()
                value_loss = F.mse_loss(value, returns[start:stop])
                entropy = distribution.entropy().mean()
                loss = policy_loss + 0.5 * value_loss - self.entropy * entropy
                self.optimizer.zero_grad()
                loss.backward()
                torch.nn.utils.clip_grad_norm_(self.net.parameters(), 1.0)
                self.optimizer.step()
                total_loss += float(loss.item())
        return {"loss": round(total_loss, 4),
                "reward": round(float(np.sum(rewards)), 3)}


def train(updates: int = 10, steps: int = 128, bc_epochs: int = 4,
          fresh: bool = False) -> dict:
    demonstrations = dataset.summary()
    if bc_epochs and demonstrations["labelled"] > 0:
        from . import bc
        _state_dict("imitation", episodes=demonstrations["episodes"])
        bc.train_bc(epochs=bc_epochs)

    agent = PPO()
    if not fresh:
        agent.resume()
    environment = game_env.GameEnv()
    history = []
    best = -1e9
    for update in range(1, updates + 1):
        batch = agent.collect(environment, steps)
        metrics = agent.update(batch)
        history.append({"update": update, **metrics})
        checkpoint = config.CKPT_DIR / "ppo.pt"
        model.save(checkpoint, agent.net, {
            "optimizer": agent.optimizer.state_dict(),
            "history": history,
        })
        if metrics["reward"] > best:
            best = metrics["reward"]
            model.save(config.CKPT_DIR / "best.pt", agent.net, {"update": update})
        config.LOG_DIR.mkdir(parents=True, exist_ok=True)
        with (config.LOG_DIR / "ppo.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"update": update, **metrics}) + "\n")
        _state_dict("entrainement", update=update, updates=updates,
                    reward=metrics["reward"], loss=metrics["loss"],
                    episodes=demonstrations["episodes"])
        print(f"[ppo] mise à jour {update}/{updates} récompense={metrics['reward']} "
              f"perte={metrics['loss']}", flush=True)
    _state_dict("termine", updates=updates, best_reward=best)
    return {"updates": updates, "best_reward": best, "history": history}
