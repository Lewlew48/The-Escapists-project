"""Réseau de politique : CNN (écran) + LSTM (mémoire) + têtes π/valeur/HUD."""

import torch
import torch.nn as nn

from . import config


class PolicyNet(nn.Module):
    def __init__(self, n_actions: int = None, hud_dim: int = None, hidden: int = 256):
        super().__init__()
        n_actions = n_actions or config.N_ACTIONS
        hud_dim = hud_dim or config.HUD_DIM
        channels = config.FRAME_STACK * config.FRAME_CHANNELS
        self.conv = nn.Sequential(
            nn.Conv2d(channels, 32, 8, stride=4), nn.ReLU(),
            nn.Conv2d(32, 64, 4, stride=2), nn.ReLU(),
            nn.Conv2d(64, 64, 3, stride=1), nn.ReLU(),
            nn.Flatten(),
        )
        with torch.no_grad():
            sample = torch.zeros(1, channels, config.FRAME_HEIGHT, config.FRAME_WIDTH)
            flat = self.conv(sample).shape[1]
        self.encoder = nn.Sequential(nn.Linear(flat + hud_dim, hidden), nn.ReLU())
        self.lstm = nn.LSTM(hidden, hidden)
        self.pi = nn.Linear(hidden, n_actions)
        self.value = nn.Linear(hidden, 1)
        # Tête auxiliaire : prédit le HUD, ce qui force l'encodeur à lire l'écran.
        self.aux = nn.Linear(hidden, hud_dim)

    def forward(self, obs, hud, state=None):
        features = torch.cat([self.conv(obs), hud], dim=-1)
        encoded = self.encoder(features)
        output, state = self.lstm(encoded.unsqueeze(0), state)
        hidden = output.squeeze(0)
        return self.pi(hidden), self.value(hidden).squeeze(-1), self.aux(hidden), state

    @torch.no_grad()
    def act(self, obs, hud, state=None, greedy: bool = False):
        logits, value, _, state = self.forward(obs, hud, state)
        distribution = torch.distributions.Categorical(logits=logits)
        action = torch.argmax(logits, dim=-1) if greedy else distribution.sample()
        return int(action.item()), float(distribution.log_prob(action).item()), \
            float(value.item()), state


def save(path, model, extra: dict = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"model": model.state_dict(), "extra": extra or {}}, path)


def load(path, model) -> dict:
    payload = torch.load(path, map_location="cpu", weights_only=False)
    model.load_state_dict(payload["model"])
    return payload.get("extra", {})
