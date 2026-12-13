"""Chef d'orchestre : entrainement en fond, demonstration en direct, selection.

Deux boucles tournent en parallele :

* l'entrainement enchaine les iterations PPO et, **toutes les 100 iterations**,
  evalue la politique, garde la meilleure (evasion la plus rapide, sinon la plus
  proche de s'evader) et repart de ses poids ;
* la demonstration fait jouer la meilleure IA dans le simulateur a la vitesse
  choisie (x10 par defaut) et alimente le journal des actions.
"""

import threading
import time
from collections import deque

import numpy as np

from . import bc, config, ppo
from .model import PolicyValueNet
from .sim import Sim


class Director:
    def __init__(self):
        config.DATA_DIR.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.rng = np.random.default_rng(config.SEED)
        self.ready = False
        self.init_message = "Preparation de l'IA..."

        self.train_net = PolicyValueNet(seed=config.SEED)
        self.ref_net = None
        self.best_net = None
        self.play_net = PolicyValueNet(seed=config.SEED + 1)
        self.train_sim = Sim(seed=config.SEED + 2)
        self.eval_sim = Sim(seed=config.SEED + 3)
        self.demo_sim = Sim(seed=config.SEED + 4)

        self.training = False
        self.playing = True
        self.speed = config.DEFAULT_TIME_SCALE
        self.iteration = 0
        self.episodes = 0
        self.episode_results = deque(maxlen=200)
        self.metrics = deque(maxlen=240)
        self.selections = deque(maxlen=40)
        self.logs = deque(maxlen=600)
        self.best_score = None
        self.best_eval = None
        self.bc_history = []
        self._log_id = 0
        self._stop = threading.Event()
        self._threads = []

    def start(self):
        """Prepare l'IA en fond pour que la page s'affiche tout de suite."""
        thread = threading.Thread(target=self._prepare_then_run, daemon=True)
        thread.start()
        self._threads.append(thread)

    def _prepare_then_run(self):
        try:
            self._prepare()
        except Exception as error:  # pragma: no cover - garde-fou
            with self.lock:
                self.init_message = "Erreur de preparation : %s" % error

    # -- initialisation ----------------------------------------------------
    def _prepare(self):
        path = config.DATA_DIR / "bc.npz"
        if path.is_file():
            try:
                self.train_net.load(path)
                self.init_message = "Politique d'imitation chargee."
            except Exception:
                path.unlink(missing_ok=True)
        if not path.is_file():
            self.init_message = "Imitation du tutoriel en cours..."
            self.train_net, history = bc.train(
                episodes=10, epochs=6, rounds=2, net=self.train_net,
                progress=self._bc_progress)
            self.bc_history = history
            self.init_message = "Imitation du tutoriel terminee."
        self.ref_net = self.train_net.clone()
        self.best_net = self.train_net.clone()
        self.play_net.copy_from(self.best_net)
        initial = ppo.evaluate(self.best_net, Sim(seed=99), episodes=2)
        self.best_eval = initial
        self.best_score = self._score(initial)
        self.best_net.save(config.DATA_DIR / "best.npz", {"iteration": 0})
        self.selections.append({
            "iteration": 0,
            "kind": "initial",
            "message": "IA d'imitation : %d/%d evasions, meilleur temps %s pas."
                       % (round(initial["escape_rate"] * 2), 2,
                          initial["best_steps"]),
            "eval": initial,
        })
        self.ready = True
        self._start_threads()

    def _bc_progress(self, entry):
        with self.lock:
            self.init_message = ("Imitation du tutoriel : epoque %d, justesse %.0f%%"
                                 % (entry["epoch"], entry["accuracy"] * 100))

    def _start_threads(self):
        for target in (self._train_loop, self._play_loop):
            thread = threading.Thread(target=target, daemon=True)
            thread.start()
            self._threads.append(thread)

    # -- boucle d'entrainement --------------------------------------------
    def _train_loop(self):
        while not self._stop.is_set():
            if not self.training:
                time.sleep(0.05)
                continue
            try:
                stats = ppo.train_iteration(
                    self.train_net, self.train_sim, steps=config.BATCH_STEPS,
                    rng=self.rng, ref_net=self.ref_net)
            except Exception as error:  # pragma: no cover - garde-fou
                with self.lock:
                    self.metrics.append({"error": str(error), "iteration": self.iteration})
                time.sleep(0.5)
                continue
            with self.lock:
                self.iteration += 1
                for episode in stats["episodes"]:
                    self.episodes += 1
                    self.episode_results.append(episode)
                self.metrics.append({
                    "iteration": self.iteration,
                    "reward": stats["mean_reward"],
                    "policy_loss": stats["policy_loss"],
                    "value_loss": stats["value_loss"],
                    "entropy": stats["entropy"],
                    "kl": stats["kl"],
                    "episodes": len(stats["episodes"]),
                })
            if self.iteration % config.EVAL_EVERY == 0:
                self._select()
            time.sleep(0.001)

    def _score(self, evaluation):
        return (
            round(evaluation["escape_rate"], 3),
            -(evaluation["best_steps"] if evaluation["best_steps"] else 10_000),
            evaluation["best_objective"],
            evaluation["mean_reward"],
        )

    def _select(self):
        evaluation = ppo.evaluate(self.train_net, self.eval_sim,
                                  episodes=config.EVAL_EPISODES,
                                  seed=self.iteration)
        score = self._score(evaluation)
        with self.lock:
            improved = self.best_score is None or score > self.best_score
            if improved:
                self.best_score = score
                self.best_eval = evaluation
                self.best_net.copy_from(self.train_net)
                self.best_net.save(config.DATA_DIR / "best.npz",
                                   {"iteration": self.iteration})
                self.play_net.copy_from(self.best_net)
                message = ("Iteration %d : nouvelle meilleure IA conservee "
                           "(evasion %d/%d, meilleur temps %s pas)."
                           % (self.iteration,
                              round(evaluation["escape_rate"] * config.EVAL_EPISODES),
                              config.EVAL_EPISODES, evaluation["best_steps"]))
            else:
                message = ("Iteration %d : le meilleur modele reste en tete, "
                           "on repart de ses poids." % self.iteration)
            # On itere toujours a partir du meilleur (elitisme).
            self.train_net.copy_from(self.best_net)
            self.selections.append({
                "iteration": self.iteration,
                "kind": "improved" if improved else "kept",
                "message": message,
                "eval": evaluation,
            })

    # -- boucle de demonstration ------------------------------------------
    def _play_loop(self):
        while not self._stop.is_set():
            if not self.playing or not self.ready:
                time.sleep(0.05)
                continue
            interval = config.STEP_GAME_SECONDS / max(1.0, float(self.speed))
            started = time.time()
            with self.lock:
                net = self.play_net
                sim = self.demo_sim
                before = len(sim.logs)
                grid, scal = sim.observe()
                action, _, _ = net.act(grid, scal, deterministic=True)
                sim.step(action)
                new_logs = sim.logs[before:]
                self._ingest(new_logs)
                if sim.done:
                    self.episode_results.append({
                        "escaped": sim.escaped,
                        "steps": sim.steps,
                        "reward": round(sim.reward_total, 2),
                        "objective": sim.objective_index,
                        "caught": sim.caught,
                        "source": "demo",
                    })
                    self.episodes += 1
                    sim.reset()
                    self._ingest(sim.logs[:1])
            elapsed = time.time() - started
            time.sleep(max(0.0, interval - elapsed))

    def _ingest(self, entries):
        for entry in entries:
            self._log_id += 1
            item = dict(entry)
            item["id"] = self._log_id
            self.logs.append(item)

    # -- commandes ---------------------------------------------------------
    def command(self, action, value=None):
        with self.lock:
            if action == "train_on":
                self.training = True
            elif action == "train_off":
                self.training = False
            elif action == "play_on":
                self.playing = True
            elif action == "play_off":
                self.playing = False
            elif action == "speed":
                self.speed = max(1.0, min(config.MAX_TIME_SCALE, float(value or 10)))
            elif action == "reset_demo":
                self.demo_sim.reset()
                self._ingest(self.demo_sim.logs[:1])
            elif action == "expert_demo":
                from .expert import Expert

                self.demo_sim.reset()
                expert = Expert()
                for _ in range(400):
                    if self.demo_sim.done:
                        break
                    self.demo_sim.step(expert.act(self.demo_sim))
                self._ingest(self.demo_sim.logs[-40:])
            elif action == "clear_logs":
                self.logs.clear()
        return self.status()

    def status(self):
        with self.lock:
            grid, scalars = self.demo_sim.observe()
            vision = np.round(grid * 2).astype(int)
            snapshot = self.demo_sim.snapshot()
            snapshot.pop("logs", None)
            return {
                "ready": self.ready,
                "init_message": self.init_message,
                "training": self.training,
                "playing": self.playing,
                "speed": self.speed,
                "iteration": self.iteration,
                "episodes": self.episodes,
                "metrics": list(self.metrics)[-160:],
                "selections": list(self.selections)[-12:],
                "best_eval": self.best_eval,
                "state": snapshot,
                "logs": list(self.logs)[-220:],
                "vision": vision.tolist(),
                "bc_history": self.bc_history[-6:],
                "eval_every": config.EVAL_EVERY,
            }

    def shutdown(self):
        self._stop.set()
