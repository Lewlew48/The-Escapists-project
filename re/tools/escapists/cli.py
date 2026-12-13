"""Ligne de commande du reverse engineering de The Escapists.

Exemples :

    python -m escapists maps
    python -m escapists map tutorial --json
    python -m escapists render tutorial --out tutorial.png --zones
    python -m escapists decrypt Data/Maps/tutorial.map --out tutorial.txt
    python -m escapists items fre --json
    python -m escapists objects

``--game-root`` pointe vers la racine du jeu (par defaut, le depot courant).
"""

import argparse
import json
import sys
from pathlib import Path

from . import crypto, gamedata, maps, objects, render

DEFAULT_ROOT = Path(__file__).resolve().parents[3]


def _map_paths(game_root):
    return sorted(Path(game_root, "Data", "Maps").glob("*.map"))


def _find_map(game_root, name):
    wanted = name[:-4] if name.endswith(".map") else name
    for path in _map_paths(game_root):
        if path.stem.lower() == wanted.lower():
            return path
    raise SystemExit("carte introuvable : %s" % name)


def _print(data, as_json):
    if as_json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
    else:
        print(data)


def cmd_maps(args):
    rows = []
    for path in _map_paths(args.game_root):
        game_map = maps.GameMap.load(path)
        rows.append({
            "file": path.name,
            "name": game_map.info.get("MapName", ""),
            "size": "%dx%d" % (game_map.width, game_map.height),
            "tileset": game_map.tileset,
            "music": game_map.info.get("Music", ""),
            "objects": len(game_map.objects),
        })
    if args.json:
        print(json.dumps(rows, indent=2, ensure_ascii=False))
        return
    print("%-24s %-32s %8s %-14s %8s" % ("fichier", "nom", "taille", "tileset", "objets"))
    for row in rows:
        print("%-24s %-32s %8s %-14s %8d" % (row["file"], row["name"][:32],
                                             row["size"], row["tileset"],
                                             row["objects"]))


def cmd_map(args):
    game_map = maps.GameMap.load(_find_map(args.game_root, args.name))
    data = game_map.to_dict()
    if args.out:
        Path(args.out).write_text(json.dumps(data, indent=2, ensure_ascii=False),
                                  encoding="utf-8")
        print("ecrit %s" % args.out)
        return
    _print(data, args.json)


def cmd_render(args):
    game_map = maps.GameMap.load(_find_map(args.game_root, args.name))
    image = render.render_map(game_map, args.game_root,
                              layer=args.layer, zones=args.zones)
    out = args.out or "%s.png" % game_map.info.get("MapName", args.name)
    render.save_png(image, out)
    print("%s (%dx%d)" % (out, image.width, image.height))


def cmd_decrypt(args):
    data = crypto.decrypt_file(args.file, args.out)
    if not args.out:
        sys.stdout.buffer.write(data)
    else:
        print("ecrit %s (%d octets)" % (args.out, len(data)))


def cmd_encrypt(args):
    if not args.out:
        raise SystemExit("--out est obligatoire")
    crypto.encrypt_file(args.file, args.out)
    print("ecrit %s" % args.out)


def cmd_items(args):
    _print(gamedata.load_items(args.game_root, args.lang), args.json)


def cmd_texts(args):
    ini = gamedata.load_data(args.game_root, args.lang)
    _print({name: dict(section) for name, section in ini.sections.items()},
           args.json)


def cmd_speech(args):
    ini = gamedata.load_speech(args.game_root, args.lang)
    _print({name: dict(section) for name, section in ini.sections.items()},
           args.json)


def cmd_objects(args):
    registry = objects.registry()
    if args.json:
        print(json.dumps(registry, indent=2, ensure_ascii=False))
        return
    for object_id in sorted(registry):
        print("%4d  %s" % (object_id, registry[object_id]["name"]))


def build_parser():
    parser = argparse.ArgumentParser(prog="escapists", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--game-root", default=str(DEFAULT_ROOT),
                        help="racine du jeu (defaut : le depot)")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("maps", help="liste les cartes")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_maps)

    p = sub.add_parser("map", help="detail d'une carte")
    p.add_argument("name")
    p.add_argument("--json", action="store_true")
    p.add_argument("--out")
    p.set_defaults(func=cmd_map)

    p = sub.add_parser("render", help="rend une carte en PNG")
    p.add_argument("name")
    p.add_argument("--out")
    p.add_argument("--layer", default="Tiles", choices=list(maps.LAYERS))
    p.add_argument("--zones", action="store_true")
    p.set_defaults(func=cmd_render)

    p = sub.add_parser("decrypt", help="dechiffre un fichier Blowfish")
    p.add_argument("file")
    p.add_argument("--out")
    p.set_defaults(func=cmd_decrypt)

    p = sub.add_parser("encrypt", help="chiffre un fichier Blowfish")
    p.add_argument("file")
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_encrypt)

    for name, func, help_text in (
            ("items", cmd_items, "base d'objets items_<lang>.dat"),
            ("texts", cmd_texts, "textes data_<lang>.dat"),
            ("speech", cmd_speech, "repliques speech_<lang>.dat")):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("lang", nargs="?", default="eng", choices=list(gamedata.LANGS))
        p.add_argument("--json", action="store_true")
        p.set_defaults(func=func)

    p = sub.add_parser("objects", help="registre des objets plaçables")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_objects)

    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    args.game_root = str(args.game_root)
    args.func(args)


if __name__ == "__main__":
    main()
