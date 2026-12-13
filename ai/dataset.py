"""Chargement des démonstrations enregistrées."""

import numpy as np

from . import config


def episode_files() -> list:
    return sorted(config.DEMO_DIR.glob("*.npz"))


def _normalize_frames(frames: np.ndarray) -> np.ndarray:
    """Ramène les anciens enregistrements (96×96 gris) au format courant."""
    if frames.ndim == 3:                 # (N, H, W) → (N, H, W, 3)
        frames = np.repeat(frames[..., None], config.FRAME_CHANNELS, axis=-1)
    if frames.shape[1:3] != (config.FRAME_HEIGHT, config.FRAME_WIDTH):
        from PIL import Image

        resized = np.empty((len(frames), config.FRAME_HEIGHT, config.FRAME_WIDTH,
                            frames.shape[3]), dtype=np.uint8)
        for index, frame in enumerate(frames):
            resized[index] = np.asarray(Image.fromarray(frame).resize(
                (config.FRAME_WIDTH, config.FRAME_HEIGHT), Image.BILINEAR))
        frames = resized
    return frames


def load_episodes(limit: int = 0) -> list:
    files = episode_files()
    if limit:
        files = files[-limit:]
    episodes = []
    for path in files:
        data = np.load(path)
        frames = _normalize_frames(data["frames"])
        if len(frames) < config.FRAME_STACK + 1:
            continue
        episodes.append({
            "path": str(path),
            "frames": frames,
            "actions": data["actions"].astype(np.int64),
            "mask": data["mask"].astype(np.float32),
            "hud": data["hud"].astype(np.float32),
        })
    return episodes


def observations(frames: np.ndarray) -> np.ndarray:
    """(N, H, W, 3) uint8 → (N, FRAME_STACK × 3, H, W) float32 dans [0, 1]."""
    count = len(frames)
    stacked = np.zeros((count, config.FRAME_STACK, frames.shape[1], frames.shape[2],
                        config.FRAME_CHANNELS), dtype=np.float32)
    for index in range(count):
        history = frames[max(0, index - config.FRAME_STACK + 1):index + 1]
        padded = np.concatenate([
            np.repeat(frames[0:1], config.FRAME_STACK - len(history), axis=0),
            history,
        ])
        stacked[index] = padded.astype(np.float32) / 255.0
    stacked = stacked.transpose(0, 1, 4, 2, 3)        # (N, pile, 3, H, W)
    return stacked.reshape(count, config.FRAME_STACK * config.FRAME_CHANNELS,
                           frames.shape[1], frames.shape[2])


def summary() -> dict:
    files = episode_files()
    steps = labelled = 0
    for path in files:
        data = np.load(path)
        steps += len(data["frames"])
        labelled += int(data["mask"].sum())
    return {"episodes": len(files), "steps": steps, "labelled": labelled}
