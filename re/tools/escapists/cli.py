"""Ligne de commande du reverse engineering de The Escapists.

Exemples :

    python -m escapists maps
    python -m escapists map tutorial --json
    python -m escapists render tutorial --out tutorial.png --zones
    python -m escapists serve --port 3000
    python -m escapists decompile --frame game --grep Guard
    python -m escapists decrypt Data/Maps/tutorial.map --out tutorial.txt
    python -m escapists items fre --json
    python -m escapists objects

    python -m escapists exe info
    python -m escapists exe images --out images
    python -m escapists exe sounds --out sounds
    python -m escapists exe frames
    python -m escapists exe events game --json
    python -m escapists exe dump --out extrait

``--game-root`` pointe vers la racine du jeu (par defaut, le depot courant).
``--exe`` choisit l'executable analyse (par defaut ``TheEscapists_eur.exe``).
"""

import argparse
import json
import sys
from pathlib import Path

from . import (crypto, decompile, exe, gamedata, maps, mmf2, objects, png,
               render)

DEFAULT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_EXE = "TheEscapists_eur.exe"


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


def _open_exe(args):
    path = Path(args.exe)
    if not path.is_absolute():
        path = Path(args.game_root, args.exe)
    try:
        return exe.Executable.load(path)
    except (OSError, ValueError) as error:
        raise SystemExit(str(error))


def _find_frame(executable, name):
    frames = mmf2.frame_list(executable)
    if name is None:
        raise SystemExit("indiquez une frame (numero ou nom)")
    if name.isdigit():
        index = int(name)
        if 0 <= index < len(frames):
            return frames[index]
    for frame in frames:
        if frame.name.lower() == name.lower():
            return frame
    raise SystemExit("frame introuvable : %s" % name)


def _slug(text):
    cleaned = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in text)
    return cleaned.strip("_") or "sans_nom"


def _events_json(executable, frame):
    objects = mmf2.object_bank(executable)
    extensions = {ext["handle"]: ext["name"]
                  for ext in mmf2.extension_list(executable)}
    data = mmf2.parse_events(frame.events, objects, extensions)
    data["frame"] = {"index": frame.index, "name": frame.name}
    return data


# --- cartes et donnees ----------------------------------------------------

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


def cmd_serve(args):
    from . import serve as web

    web.serve(args.game_root, host=args.host, port=args.port)


def cmd_decompile(args):
    rows = decompile.load(args.game_root, args.frame, args.exe)
    found = decompile.search(rows, args.grep)
    if args.out:
        Path(args.out).write_text(json.dumps(found, indent=2, ensure_ascii=False),
                                  encoding="utf-8")
        print("ecrit %s (%d groupes)" % (args.out, len(found)))
        return
    if args.json:
        print(json.dumps(found, indent=2, ensure_ascii=False))
        return
    print("frame « %s » : %d groupe(s), %d affiche(s)"
          % (args.frame, len(rows), min(args.limit, len(found) - args.offset)))
    for row in found[args.offset:args.offset + args.limit]:
        print("groupe %-5d ligne %-6s %s"
              % (row["index"], row["line"], row["container"]))
        for condition in row["conditions"]:
            print("   SI    %s" % condition)
        for action in row["actions"]:
            print("   ALORS %s" % action)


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


def cmd_val(args):
    entries = gamedata.load_val_entries(args.game_root)
    if args.json:
        print(json.dumps(entries, indent=2, ensure_ascii=False))
        return
    print("%-5s %-34s %-34s %s" % ("langue", "data", "items", "speech"))
    for lang in gamedata.LANGS:
        entry = entries.get(lang, {})
        print("%-5s %-34s %-34s %s"
              % (lang, entry.get("data", "-"), entry.get("items", "-"),
                 entry.get("speech", "-")))


# --- executable MMF2 ------------------------------------------------------

def cmd_exe_info(args):
    executable = _open_exe(args)
    summary = executable.summary()
    summary["images"] = len(mmf2.image_bank(executable))
    summary["sounds"] = len(mmf2.sound_bank(executable))
    summary["objects"] = len(mmf2.object_bank(executable))
    summary["frames"] = len(mmf2.frame_list(executable))
    summary["chunk_list"] = [
        {"id": "0x%04x" % chunk.id, "name": chunk.name,
         "flags": chunk.flags, "size": len(chunk.payload)}
        for chunk in executable.chunks]
    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return
    print("%s — build %d (version %d)" % (summary["file"], summary["build"],
                                          summary["version"]))
    print("nom       : %s" % summary["name"])
    print("auteur    : %s" % summary["author"])
    print("copyright : %s" % summary["copyright"])
    print("projet    : %s" % summary["source"])
    print("banques   : %d images, %d sons, %d objets, %d frames"
          % (summary["images"], summary["sounds"], summary["objects"],
             summary["frames"]))
    print("%-8s %-26s %-6s %10s" % ("chunk", "nom", "flags", "octets"))
    for chunk in summary["chunk_list"]:
        print("%-8s %-26s %-6d %10d" % (chunk["id"], chunk["name"],
                                        chunk["flags"], chunk["size"]))


def cmd_exe_images(args):
    executable = _open_exe(args)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    count = 0
    for image in mmf2.image_bank(executable):
        path = out / ("img_%04d.png" % image.index)
        png.write(path, image.width, image.height, image.rgba())
        count += 1
    print("%d images dans %s" % (count, out))


def cmd_exe_sounds(args):
    executable = _open_exe(args)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    sounds = mmf2.sound_bank(executable)
    for sound in sounds:
        path = out / ("%02d_%s%s" % (sound.index, _slug(sound.name),
                                     sound.extension))
        path.write_bytes(sound.data)
    print("%d sons dans %s" % (len(sounds), out))


def cmd_exe_objects(args):
    executable = _open_exe(args)
    bank = mmf2.object_bank(executable)
    rows = [{"handle": handle, "name": info.name, "type": info.type,
             "type_name": info.type_name}
            for handle, info in sorted(bank.items())]
    if args.json:
        print(json.dumps(rows, indent=2, ensure_ascii=False))
        return
    print("%6s %-14s %s" % ("handle", "type", "nom"))
    for row in rows:
        print("%6d %-14s %s" % (row["handle"], row["type_name"], row["name"]))


def cmd_exe_extensions(args):
    executable = _open_exe(args)
    rows = mmf2.extension_list(executable)
    if args.json:
        print(json.dumps(rows, indent=2, ensure_ascii=False))
        return
    print("%6s %-28s %s" % ("handle", "fichier", "sous-type"))
    for row in rows:
        print("%6d %-28s %s" % (row["handle"], row["name"], row["subtype"]))


def cmd_exe_frames(args):
    executable = _open_exe(args)
    objects = mmf2.object_bank(executable)
    rows = []
    for frame in mmf2.frame_list(executable):
        groups = 0
        if frame.events:
            groups = len(mmf2.parse_events(frame.events, objects)["groups"])
        rows.append({
            "index": frame.index,
            "name": frame.name,
            "size": "%dx%d" % (frame.width, frame.height),
            "instances": len(frame.instances),
            "layers": len(frame.layers),
            "events": groups,
        })
    if args.json:
        print(json.dumps(rows, indent=2, ensure_ascii=False))
        return
    print("%5s %-20s %10s %10s %8s %8s"
          % ("index", "nom", "taille", "instances", "couches", "groupes"))
    for row in rows:
        print("%5d %-20s %10s %10d %8d %8d"
              % (row["index"], row["name"], row["size"], row["instances"],
                 row["layers"], row["events"]))


def cmd_exe_events(args):
    executable = _open_exe(args)
    frame = _find_frame(executable, args.frame)
    if frame.events is None:
        raise SystemExit("la frame %s n'a pas d'evenements" % frame.name)
    data = _events_json(executable, frame)
    if args.out:
        Path(args.out).write_text(json.dumps(data, indent=2, ensure_ascii=False),
                                  encoding="utf-8")
        print("ecrit %s (%d groupes)" % (args.out, len(data["groups"])))
        return
    if args.json:
        print(json.dumps(data, indent=2, ensure_ascii=False))
        return
    print("frame %d « %s » : %d groupes, %d conditions, %d actions"
          % (frame.index, frame.name, len(data["groups"]),
             sum(len(group["conditions"]) for group in data["groups"]),
             sum(len(group["actions"]) for group in data["groups"])))
    for group in data["groups"][:args.limit]:
        print("groupe ligne %-5d %d condition(s), %d action(s)"
              % (group["line"], len(group["conditions"]),
                 len(group["actions"])))
        for condition in group["conditions"]:
            print("   si   %-12s %-5d %s"
                  % (condition["object_type_name"], condition["number"],
                     condition["object_name"] or ""))
        for action in group["actions"]:
            print("   alors %-11s %-5d %s"
                  % (action["object_type_name"], action["number"],
                     action["object_name"] or ""))


def cmd_exe_instances(args):
    executable = _open_exe(args)
    frame = _find_frame(executable, args.frame)
    objects = mmf2.object_bank(executable)
    rows = []
    for instance in frame.instances:
        info = objects.get(instance.object_info)
        rows.append({
            "handle": instance.handle,
            "object_info": instance.object_info,
            "object_name": info.name if info else None,
            "x": instance.x,
            "y": instance.y,
            "layer": instance.layer,
            "parent_type": instance.parent_type,
            "parent_handle": instance.parent_handle,
        })
    if args.json:
        print(json.dumps(rows, indent=2, ensure_ascii=False))
        return
    print("frame %d « %s » : %d instances"
          % (frame.index, frame.name, len(rows)))
    for row in rows[:args.limit]:
        print("%6d %-24s %6d %6d couche %d"
              % (row["handle"], (row["object_name"] or "?")[:24],
                 row["x"], row["y"], row["layer"]))


def cmd_exe_dump(args):
    executable = _open_exe(args)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    images_dir = out / "images"
    sounds_dir = out / "sounds"
    events_dir = out / "events"
    for directory in (images_dir, sounds_dir, events_dir):
        directory.mkdir(exist_ok=True)

    summary = executable.summary()
    objects = mmf2.object_bank(executable)
    frames = mmf2.frame_list(executable)
    summary.update(images=len(mmf2.image_bank(executable)),
                   sounds=len(mmf2.sound_bank(executable)),
                   objects=len(objects), frames=len(frames))
    (out / "info.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False),
                                   encoding="utf-8")

    (out / "objects.json").write_text(
        json.dumps([{"handle": handle, "name": info.name, "type": info.type,
                     "type_name": info.type_name}
                    for handle, info in sorted(objects.items())],
                   indent=2, ensure_ascii=False), encoding="utf-8")

    frames_json = []
    for frame in frames:
        events = _events_json(executable, frame) if frame.events else None
        if events is not None:
            (events_dir / ("%02d_%s.json" % (frame.index, _slug(frame.name)))
             ).write_text(json.dumps(events, indent=2, ensure_ascii=False),
                          encoding="utf-8")
        frames_json.append({
            "index": frame.index,
            "name": frame.name,
            "size": "%dx%d" % (frame.width, frame.height),
            "background": list(frame.background),
            "layers": frame.layers,
            "instances": [instance.to_dict() for instance in frame.instances],
            "events": len(events["groups"]) if events else 0,
        })
    (out / "frames.json").write_text(json.dumps(frames_json, indent=2,
                                                ensure_ascii=False),
                                     encoding="utf-8")

    for image in mmf2.image_bank(executable):
        png.write(images_dir / ("img_%04d.png" % image.index),
                  image.width, image.height, image.rgba())
    for sound in mmf2.sound_bank(executable):
        (sounds_dir / ("%02d_%s%s" % (sound.index, _slug(sound.name),
                                      sound.extension))).write_bytes(sound.data)

    print("extrait dans %s : %d images, %d sons, %d frames, %d objets"
          % (out, summary["images"], summary["sounds"], len(frames),
             len(objects)))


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

    p = sub.add_parser("serve", help="sert le jeu decompile (page web)")
    p.add_argument("--host", default="0.0.0.0")
    p.add_argument("--port", type=int, default=3000)
    p.set_defaults(func=cmd_serve)

    p = sub.add_parser("decompile",
                       help="decompile les groupes d'evenements d'une frame")
    p.add_argument("--frame", default="game",
                   help="numero ou nom de frame (defaut : game)")
    p.add_argument("--exe", default=DEFAULT_EXE,
                   help="executable analyse (defaut : %s)" % DEFAULT_EXE)
    p.add_argument("--grep", help="filtre sur le texte decompile")
    p.add_argument("--limit", type=int, default=20,
                   help="groupes affiches (defaut : 20)")
    p.add_argument("--offset", type=int, default=0)
    p.add_argument("--out")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_decompile)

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

    p = sub.add_parser("val", help="empreintes de Data/val.dat par langue")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_val)

    p = sub.add_parser("exe", help="contenu d'un executable Multimedia Fusion 2")
    p.add_argument("--exe", default=DEFAULT_EXE,
                   help="executable analyse (defaut : %s)" % DEFAULT_EXE)
    exe_sub = p.add_subparsers(dest="exe_action", required=True)

    def add_exe(name, func, help_text, **kwargs):
        q = exe_sub.add_parser(name, help=help_text)
        q.add_argument("--exe", default=argparse.SUPPRESS)
        q.add_argument("--json", action="store_true")
        q.set_defaults(func=func, **kwargs)
        return q

    add_exe("info", cmd_exe_info, "metadonnees et chunks")

    q = add_exe("images", cmd_exe_images, "extrait la banque d'images en PNG")
    q.add_argument("--out", required=True)

    q = add_exe("sounds", cmd_exe_sounds, "extrait la banque de sons")
    q.add_argument("--out", required=True)

    add_exe("objects", cmd_exe_objects, "liste les objets (frame items)")

    add_exe("extensions", cmd_exe_extensions, "liste les extensions utilisees")

    add_exe("frames", cmd_exe_frames, "liste les frames")

    q = add_exe("events", cmd_exe_events, "evenements d'une frame")
    q.add_argument("frame", help="numero ou nom de frame")
    q.add_argument("--out")
    q.add_argument("--limit", type=int, default=20,
                   help="groupes affiches sans --json (defaut : 20)")

    q = add_exe("instances", cmd_exe_instances, "instances placees dans une frame")
    q.add_argument("frame", help="numero ou nom de frame")
    q.add_argument("--limit", type=int, default=40)

    q = add_exe("dump", cmd_exe_dump, "extrait images, sons, frames et evenements")
    q.add_argument("--out", required=True)

    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    args.game_root = str(args.game_root)
    args.func(args)


if __name__ == "__main__":
    main()
