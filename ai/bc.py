"""Apprentissage par imitation des démonstrations (tutoriel enregistré)."""

import json

import numpy as np
import torch
import torch.nn.functional as F

from . import config, dataset, model

CHUNK = 32


def train_bc(epochs: int = 4, lr: float = 3e-4, limit: int = 0) -> dict:
    episodes = dataset.load_episodes(limit)
    if not episodes:
        raise RuntimeError("Aucune démonstration : enregistrez le tutoriel d'abord.")

    net = model.PolicyNet()
    optimizer = torch.optim.Adam(net.parameters(), lr=lr)

    prepared = []
    for episode in episodes:
        prepared.append({
            "obs": torch.from_numpy(dataset.observations(episode["frames"])),
            "hud": torch.from_numpy(episode["hud"]),
            "actions": torch.from_numpy(episode["actions"]),
            "mask": torch.from_numpy(episode["mask"]),
        })

    history = []
    for epoch in range(epochs):
        total_loss, total_correct, total_labelled = 0.0, 0, 0
        for data in prepared:
            state = None
            length = len(data["actions"])
            for start in range(0, length, CHUNK):
                stop = min(start + CHUNK, length)
                # L'état récurrent ne traverse que des morceaux de taille
                # constante : le dernier morceau, plus court, repart de zéro.
                full = (stop - start) == CHUNK
                logits, _, aux, new_state = net(
                    data["obs"][start:stop], data["hud"][start:stop],
                    state if full else None)
                state = (new_state[0].detach(), new_state[1].detach())
                mask = data["mask"][start:stop]
                if mask.sum() < 1:
                    continue
                loss = F.cross_entropy(logits, data["actions"][start:stop], reduction="none")
                loss = (loss * mask).sum() / mask.sum()
                aux_loss = F.mse_loss(aux, data["hud"][start:stop])
                total = loss + 0.2 * aux_loss
                optimizer.zero_grad()
                total.backward()
                torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
                optimizer.step()
                total_loss += float(total.item())
                with torch.no_grad():
                    predicted = logits.argmax(dim=-1)
                    total_correct += int(((predicted == data["actions"][start:stop])
                                          * mask).sum())
                    total_labelled += int(mask.sum())
        accuracy = total_correct / total_labelled if total_labelled else 0.0
        history.append({"epoch": epoch + 1, "loss": round(total_loss, 4),
                        "accuracy": round(accuracy, 3)})
        print(f"[bc] époque {epoch + 1}/{epochs} perte={total_loss:.3f} "
              f"justesse={accuracy:.1%}", flush=True)

    model.save(config.CKPT_DIR / "bc.pt", net, {"history": history})
    info = {"history": history, "episodes": len(prepared),
            "steps": int(sum(len(e["actions"]) for e in prepared))}
    (config.LOG_DIR).mkdir(parents=True, exist_ok=True)
    (config.LOG_DIR / "bc.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    return info
