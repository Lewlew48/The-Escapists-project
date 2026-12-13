"""Ligne de commande du banc d'entrainement.

    python -m ai.cli serve                 # la fenetre web (jeu + cerveau IA)
    python -m ai.cli expert --episodes 3   # verifie que le parcours est gagnable
    python -m ai.cli train --iterations 100
    python -m ai.cli play --episodes 3     # fait jouer la meilleure IA
    python -m ai.cli bench --episodes 10   # mesure le taux d'evasion
    python -m ai.cli status
    python -m ai.cli live --help           # branchement sur le vrai jeu
"""

import argparse
import json
import sys
import time

from . import config


def cmd_serve(args):
    from .server import main

    main(host=args.host, port=args.port)
    return 0


def cmd_expert(args):
    from .expert import run_episode
    from .sim import Sim

    sim = Sim(seed=args.seed)
    for _ in range(args.episodes):
        result = run_episode(sim)
        print(json.dumps(result, ensure_ascii=False))
    return 0


def _load_or_imitate(seed=config.SEED):
    from . import bc
    from .model import PolicyValueNet

    net = PolicyValueNet(seed=seed)
    path = config.DATA_DIR / "bc.npz"
    if path.is_file():
        net.load(path)
        print("[ia] politique d'imitation chargee :", path, file=sys.stderr)
        return net
    print("[ia] imitation du tutoriel (quelques secondes)...", file=sys.stderr)
    net, _ = bc.train(episodes=10, epochs=6, rounds=2, net=net,
                      progress=lambda h: print("  ", h, file=sys.stderr))
    return net


def cmd_train(args):
    import numpy as np

    from . import ppo
    from .sim import Sim

    net = _load_or_imitate()
    reference = net.clone()
    sim = Sim(seed=args.seed)
    rng = np.random.default_rng(args.seed)
    best = net.clone()
    best_score = None
    started = time.time()
    for iteration in range(1, args.iterations + 1):
        stats = ppo.train_iteration(net, sim, steps=config.BATCH_STEPS, rng=rng,
                                    ref_net=reference)
        print(json.dumps({"iteration": iteration, "reward": stats["mean_reward"],
                          "value_loss": stats["value_loss"], "kl": stats["kl"]}),
              flush=True)
        if iteration % config.EVAL_EVERY == 0:
            evaluation = ppo.evaluate(net, Sim(seed=args.seed + iteration),
                                      episodes=config.EVAL_EPISODES)
            score = (evaluation["escape_rate"],
                     -(evaluation["best_steps"] or 10_000),
                     evaluation["best_objective"], evaluation["mean_reward"])
            improved = best_score is None or score > best_score
            if improved:
                best_score = score
                best.copy_from(net)
                best.save(config.DATA_DIR / "best.npz", {"iteration": iteration})
            net.copy_from(best)
            print("[selection] iteration %d -> %s : %s"
                  % (iteration, "meilleur conserve" if improved else "meilleur precedent",
                     json.dumps(evaluation)), file=sys.stderr)
    best.save(config.DATA_DIR / "best.npz")
    print(json.dumps({"iterations": args.iterations,
                      "seconds": round(time.time() - started, 1),
                      "best": str(config.DATA_DIR / "best.npz")}))
    return 0


def cmd_play(args):
    from . import ppo
    from .sim import Sim

    net = _load_or_imitate()
    path = config.DATA_DIR / "best.npz"
    if path.is_file():
        net.load(path)
    sim = Sim(seed=args.seed)
    result = ppo.evaluate(net, sim, episodes=args.episodes)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def cmd_bench(args):
    return cmd_play(args)


def cmd_status(args):
    payload = {"data_dir": str(config.DATA_DIR), "map": config.MAP_NAME,
               "actions": config.N_ACTIONS, "steps_per_episode": config.MAX_STEPS}
    if config.DATA_DIR.is_dir():
        payload["files"] = sorted(p.name for p in config.DATA_DIR.glob("*"))
        best = config.DATA_DIR / "best.npz"
        if best.is_file():
            payload["best_bytes"] = best.stat().st_size
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


def cmd_live(args):
    from .live import main as live_main

    return live_main(args)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="ai", description="IA d'evasion The Escapists")
    sub = parser.add_subparsers(dest="command", required=True)

    serve = sub.add_parser("serve", help="lance la fenetre web (port 3000)")
    serve.add_argument("--host", default="0.0.0.0")
    serve.add_argument("--port", type=int, default=3000)
    serve.set_defaults(func=cmd_serve)

    expert = sub.add_parser("expert", help="joue le parcours avec l'expert")
    expert.add_argument("--episodes", type=int, default=1)
    expert.add_argument("--seed", type=int, default=1)
    expert.set_defaults(func=cmd_expert)

    train = sub.add_parser("train", help="imitation puis renforcement")
    train.add_argument("--iterations", type=int, default=100)
    train.add_argument("--seed", type=int, default=config.SEED)
    train.set_defaults(func=cmd_train)

    play = sub.add_parser("play", help="fait jouer la meilleure IA")
    play.add_argument("--episodes", type=int, default=3)
    play.add_argument("--seed", type=int, default=5)
    play.set_defaults(func=cmd_play)

    bench = sub.add_parser("bench", help="mesure le taux d'evasion")
    bench.add_argument("--episodes", type=int, default=10)
    bench.add_argument("--seed", type=int, default=5)
    bench.set_defaults(func=cmd_bench)

    status = sub.add_parser("status", help="etat des fichiers")
    status.set_defaults(func=cmd_status)

    live = sub.add_parser("live", help="pilote le vrai jeu (Windows/Wine)")
    live.add_argument("--launch", action="store_true", help="lance le jeu en anglais")
    live.add_argument("--calibrate", action="store_true", help="capture et localise la grille")
    live.add_argument("--play", action="store_true", help="joue la meilleure IA dans le jeu")
    live.add_argument("--steps", type=int, default=300)
    live.add_argument("--keys", default="azerty", choices=("azerty", "qwerty"))
    live.add_argument("--save", default="")
    live.set_defaults(func=cmd_live)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
