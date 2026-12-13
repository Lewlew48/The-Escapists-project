"""Point d'entrée en ligne de commande du système d'apprentissage."""

import argparse
import json
import signal
import sys
import time

from . import config, dataset


def cmd_record(args) -> int:
    from .recorder import Recorder

    recorder = Recorder(label=args.label)
    stopping = {"flag": False}
    signal.signal(signal.SIGINT, lambda *_: stopping.update(flag=True))
    print(f"[record] enregistrement « {args.label} » "
          f"({'durée ' + str(args.seconds) + 's' if args.seconds else 'jusqu’à Ctrl-C'})",
          flush=True)
    info = recorder.run(duration=args.seconds, should_stop=lambda: stopping["flag"])
    print(json.dumps(info, ensure_ascii=False), flush=True)
    return 0


def cmd_train(args) -> int:
    from . import ppo

    result = ppo.train(updates=args.updates, steps=args.steps,
                       bc_epochs=args.bc_epochs, fresh=args.fresh)
    print(json.dumps({"updates": result["updates"],
                      "best_reward": result["best_reward"]}, ensure_ascii=False))
    return 0


def cmd_play(args) -> int:
    import torch

    from . import env as game_env, model, screen

    checkpoint = config.CKPT_DIR / "best.pt"
    if not checkpoint.is_file():
        checkpoint = config.CKPT_DIR / "ppo.pt"
    if not checkpoint.is_file():
        checkpoint = config.CKPT_DIR / "bc.pt"
    if not checkpoint.is_file():
        print("Aucun modèle entraîné : lancez d'abord `ai train`.", flush=True)
        return 1

    net = model.PolicyNet()
    try:
        model.load(checkpoint, net)
    except RuntimeError:
        print("Checkpoint d'une ancienne taille d'image : relancez d'abord `ai train`.",
              flush=True)
        return 1
    net.eval()
    environment = game_env.GameEnv()
    observation = environment.reset()
    state = None
    total = 0.0
    for step in range(1, args.steps + 1):
        obs = torch.from_numpy(observation["frame"]).unsqueeze(0)
        hud = torch.from_numpy(observation["hud"]).unsqueeze(0)
        action, _, _, state = net.act(obs, hud, state)
        observation, reward, done, _ = environment.step(action)
        total += reward
        if step % 25 == 0:
            print(f"[play] pas {step}/{args.steps} récompense={total:.2f}", flush=True)
        if done:
            print("[play] fin de partie", flush=True)
            break
    print(json.dumps({"steps": step, "reward": round(total, 3)}))
    return 0


def cmd_status(args) -> int:
    payload = {"data_dir": str(config.DATA_DIR), "dataset": dataset.summary()}
    if config.STATE_FILE.is_file():
        payload["state"] = json.loads(config.STATE_FILE.read_text(encoding="utf-8"))
    checkpoints = sorted(path.name for path in config.CKPT_DIR.glob("*.pt")) \
        if config.CKPT_DIR.is_dir() else []
    payload["checkpoints"] = checkpoints
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


def cmd_hud(args) -> int:
    from . import hud, screen

    image = screen.grab_screen()
    reader = hud.HudReader()
    vector = reader.read(image)
    print(json.dumps({"clock_minutes": reader.last.get("clock"),
                      "vector": [round(float(v), 3) for v in vector]}, indent=2))
    if args.save:
        image.save(args.save)
        print(f"capture enregistrée : {args.save}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="ai", description="IA de The Escapists")
    sub = parser.add_subparsers(dest="command", required=True)

    record = sub.add_parser("record", help="enregistrer une démonstration")
    record.add_argument("--seconds", type=float, default=0)
    record.add_argument("--label", default="tuto")
    record.set_defaults(func=cmd_record)

    train = sub.add_parser("train", help="imitation puis renforcement")
    train.add_argument("--updates", type=int, default=10)
    train.add_argument("--steps", type=int, default=128)
    train.add_argument("--bc-epochs", type=int, default=4)
    train.add_argument("--fresh", action="store_true")
    train.set_defaults(func=cmd_train)

    play = sub.add_parser("play", help="faire jouer le modèle")
    play.add_argument("--steps", type=int, default=300)
    play.set_defaults(func=cmd_play)

    status = sub.add_parser("status", help="état du système")
    status.set_defaults(func=cmd_status)

    hud = sub.add_parser("hud", help="lire le HUD de l'écran courant")
    hud.add_argument("--save", default="")
    hud.set_defaults(func=cmd_hud)

    args = parser.parse_args(argv)
    started = time.time()
    code = args.func(args)
    print(f"[ai] terminé en {time.time() - started:.1f}s", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
