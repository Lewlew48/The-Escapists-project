"""Environnement : le jeu lui-même, piloté par clavier, observé par l'écran."""

import hashlib
import time

import numpy as np

from . import config, control, hud, screen


class GameEnv:
    """Environnement minimal (API type Gym) autour de la fenêtre du jeu."""

    def __init__(self, step_delay: float = None):
        self.step_delay = step_delay or 1.0 / config.FPS
        self.reader = hud.HudReader()
        self.seen = set()
        self.history = []
        self.prev_hud = np.zeros(config.HUD_DIM, dtype=np.float32)
        self.prev_clock = None
        self.steps = 0

    # -- observation ------------------------------------------------------
    def _observe(self):
        # Fenêtre du jeu seule : c'est l'image montrée par la fenêtre de l'IA.
        image = screen.grab_game_window()
        frame = screen.to_frame(image)
        self.history.append(frame)
        if len(self.history) > config.FRAME_STACK:
            self.history.pop(0)
        hud_vector = self.reader.read(image)
        clock = self.reader.last.get("clock")
        observation = {
            "frame": screen.stack_frames(self.history),
            "hud": hud_vector,
            "clock": clock,
        }
        return observation

    def _novelty(self, frame: np.ndarray) -> bool:
        digest = hashlib.md5((frame[::4, ::4] // 32).tobytes()).hexdigest()
        if digest in self.seen:
            return False
        self.seen.add(digest)
        return True

    # -- boucle -----------------------------------------------------------
    def reset(self):
        self.history = []
        self.seen = set()
        self.steps = 0
        if not control.game_window():
            raise RuntimeError(
                "La fenêtre du jeu n'est pas ouverte : lancez le jeu avant d'entraîner."
            )
        control.focus_game()
        time.sleep(0.5)
        observation = self._observe()
        self.prev_hud = observation["hud"]
        self.prev_clock = observation["clock"]
        return observation

    def step(self, action: int):
        control.press(action)
        time.sleep(self.step_delay)
        observation = self._observe()
        self.steps += 1

        reward = config.PENALTY_STEP
        if observation["clock"] is not None and self.prev_clock is not None:
            advance = observation["clock"] - self.prev_clock
            if advance > 0:
                reward += config.REWARD_CLOCK_STEP * min(10, advance)
            elif advance < -600:      # retour au début d'une journée
                reward += config.REWARD_CLOCK_STEP
        if self._novelty(observation["frame"]):
            reward += config.REWARD_NEW_SCREEN

        done = not control.game_window()
        if done:
            # Le jeu s'est fermé : fin de l'épisode (évasion ou abandon).
            reward += config.REWARD_ESCAPE

        self.prev_hud = observation["hud"]
        self.prev_clock = observation["clock"]
        return observation, float(reward), done, {"clock": observation["clock"]}
