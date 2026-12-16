"""Tests de l'outillage de reverse engineering.

Ils s'executent sur les fichiers du depot (cartographies, `.dat`,
executables) et verifient les invariants documentes dans ``re/docs`` :

    python -m unittest discover -s re/tests -v

Aucune dependance : Pillow n'est requis que pour les tests de rendu, qui sont
ignores quand il est absent.
"""

import json
import struct
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from io import BytesIO, StringIO
from pathlib import Path

try:                                    # uniquement pour le controle des atlas
    from PIL import Image
except ImportError:                     # pragma: no cover
    Image = None

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "re" / "tools"))

from escapists import (anaconda, cli, crypto, exe, gamedata, inifile,  # noqa: E402
                       logic, maps, mmf2, objects, png)

GAME = str(REPO)
GAME_EXE = REPO / "TheEscapists_eur.exe"

_cache = {}


def game_exe():
    if "game" not in _cache:
        _cache["game"] = exe.Executable.load(GAME_EXE)
    return _cache["game"]


def images():
    if "images" not in _cache:
        _cache["images"] = mmf2.image_bank(game_exe())
    return _cache["images"]


def object_bank():
    if "objects" not in _cache:
        _cache["objects"] = mmf2.object_bank(game_exe())
    return _cache["objects"]


def frames():
    if "frames" not in _cache:
        _cache["frames"] = mmf2.frame_list(game_exe())
    return _cache["frames"]


def extensions():
    if "extensions" not in _cache:
        _cache["extensions"] = {ext["handle"]: ext["name"]
                                for ext in mmf2.extension_list(game_exe())}
    return _cache["extensions"]


# --- chiffrement ----------------------------------------------------------

class CryptoTest(unittest.TestCase):

    def test_roundtrip(self):
        data = bytes(range(64))
        self.assertEqual(crypto.decrypt(crypto.encrypt(data)), data)

    def test_padding(self):
        self.assertEqual(len(crypto.encrypt(b"abc")) % crypto.BLOCK_SIZE, 0)
        self.assertEqual(crypto.decrypt(crypto.encrypt(b"abc")), b"abc")

    def test_bad_length(self):
        with self.assertRaises(ValueError):
            crypto.decrypt(b"\0" * 7)

    def test_map_roundtrip_byte_identical(self):
        path = REPO / "Data" / "Maps" / "tutorial.map"
        raw = path.read_bytes()
        self.assertEqual(crypto.encrypt(crypto.decrypt(raw)), raw)

    def test_tileset_is_encrypted_gif(self):
        path = REPO / "Data" / "images" / "tiles_TOL.gif"
        self.assertTrue(crypto.is_encrypted_gif(path))
        self.assertTrue(crypto.decrypt_file(path).startswith(b"GIF8"))


# --- fichiers INI ---------------------------------------------------------

class IniTest(unittest.TestCase):

    def test_data_file_roundtrip(self):
        path = REPO / "Data" / "data_eng.dat"
        ini = inifile.IniFile.load(path)
        self.assertEqual(ini.to_bytes(ini.encoding), path.read_bytes())

    def test_utf16_detection(self):
        ini = gamedata.load_ini(REPO / "Data" / "data_pol.dat")
        self.assertEqual(ini.encoding, "utf-16-le")
        self.assertTrue(any("ł" in value or "ą" in value
                            for section in ini.sections.values()
                            for value in section.values()))

    def test_dirty_file_is_regenerated(self):
        ini = inifile.IniFile.parse("[A]\nx=1\n")
        ini.set("A", "y", 2)
        self.assertEqual(ini.to_text("\n"), "[A]\nx=1\ny=2\n")


# --- cartes ---------------------------------------------------------------

class MapTest(unittest.TestCase):

    def test_every_map_loads(self):
        paths = sorted((REPO / "Data" / "Maps").glob("*.map"))
        self.assertEqual(len(paths), 18)
        for path in paths:
            game_map = maps.GameMap.load(path)
            with self.subTest(map=path.name):
                self.assertGreater(game_map.width, 0)
                self.assertGreater(game_map.height, 0)
                self.assertEqual(len(game_map.layers["Tiles"]), game_map.height)
                self.assertGreater(len(game_map.objects), 0)

    def test_tutorial_structure(self):
        game_map = maps.GameMap.load(REPO / "Data" / "Maps" / "tutorial.map")
        self.assertEqual(game_map.info["MapName"], "Tutorial")
        # La carte annonce « perks », mais la frame « tutorial » de l'exe
        # charge tiles_tutorial.gif / ground_tutorial.gif.
        self.assertEqual(game_map.info["Tileset"], "perks")
        self.assertEqual((game_map.tileset, game_map.floor), ("tutorial", "tutorial"))
        self.assertEqual((game_map.width, game_map.height), (96, 93))
        # 22 zones declarees, dont 7 vides (« Cells4= » ...).
        self.assertEqual(len(game_map.zones), 22)
        rects = [rect for rect in game_map.zones.values() if rect]
        self.assertEqual(len(rects), 15)
        self.assertTrue(all(len(rect) == 4 for rect in rects))
        # Les cartes d'origine n'ont pas de section [Perim], les DLC si.
        self.assertEqual(game_map.perim, {})

    def test_dlc_map_perimeter(self):
        game_map = maps.GameMap.load(REPO / "Data" / "Maps" / "BC.map")
        self.assertEqual(game_map.perim,
                         {"Top": "16", "Bottom": "1696",
                          "Left": "16", "Right": "1696"})

    def test_objects_have_names(self):
        game_map = maps.GameMap.load(REPO / "Data" / "Maps" / "EA.map")
        self.assertTrue(all(obj.name != "UNKNOWN_%d" % obj.id
                            for obj in game_map.objects))

    def test_save_roundtrip(self):
        path = REPO / "Data" / "Maps" / "tutorial.map"
        game_map = maps.GameMap.load(path)
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "copy.map"
            game_map.save(out)
            self.assertEqual(out.read_bytes(), path.read_bytes())


# --- donnees texte --------------------------------------------------------

class GamedataTest(unittest.TestCase):

    def test_languages(self):
        for lang in gamedata.LANGS:
            with self.subTest(lang=lang):
                data = gamedata.load_data(GAME, lang)
                # 38 sections partout, 39 en espagnol ; 75 repliques, 74 en
                # francais et polonais, 76 en espagnol.
                self.assertGreaterEqual(len(data.sections), 38)
                self.assertEqual(len(gamedata.load_items(GAME, lang)), 279)
                self.assertGreaterEqual(
                    len(gamedata.load_speech(GAME, lang).sections), 74)

    def test_items_fields(self):
        items = gamedata.load_items(GAME, "eng")
        self.assertEqual(items[0]["Name"], "Cell Key")
        self.assertEqual([item["id"] for item in items], list(range(279)))

    def test_val_hashes(self):
        val = gamedata.load_val(GAME)
        self.assertEqual(sorted(val), ["e", "f", "g", "i", "p", "r", "s"])
        for key, value in val.items():
            hashes = value.split("_")
            self.assertEqual(len(hashes), 3, key)
            for digest in hashes:
                self.assertEqual(len(digest), 32, key)
                int(digest, 16)

    def test_val_entries(self):
        entries = gamedata.load_val_entries(GAME)
        self.assertEqual(sorted(entries), list(gamedata.LANGS))
        self.assertEqual(entries["eng"]["data"],
                         "5c918ec63319e0eb47293658c0e510d3")
        self.assertEqual(entries["spa"]["speech"],
                         "b7783a0b607899ee5512b3e4bca210eb")
        for entry in entries.values():
            self.assertEqual(sorted(entry), list(gamedata.VAL_KINDS))


# --- registre des objets --------------------------------------------------

class ObjectsTest(unittest.TestCase):

    def test_registry(self):
        registry = objects.registry()
        self.assertEqual(len(registry), 103)
        self.assertEqual(len({entry["name"] for entry in registry.values()}), 103)

    def test_lookup_both_ways(self):
        name = objects.object_name(1)
        self.assertNotEqual(name, "UNKNOWN_1")
        self.assertEqual(objects.object_id(name), 1)
        self.assertEqual(objects.object_name(9999), "UNKNOWN_9999")
        self.assertIsNone(objects.object_id("PAS_UN_OBJET"))


# --- executable -----------------------------------------------------------

class ExeTest(unittest.TestCase):

    def test_metadata(self):
        executable = game_exe()
        self.assertEqual(executable.build, 286)
        self.assertEqual(executable.version, 770)
        self.assertEqual(executable.name, "The Escapists")
        self.assertEqual(executable.author, "Chris Davis")
        self.assertIn("Mouldy Toof", executable.copyright)
        self.assertTrue(executable.editor_filename.endswith(".mfa"))

    def test_chunks(self):
        chunks = game_exe().chunks
        self.assertEqual(len(chunks), 43)
        self.assertEqual(chunks[0].id, 0x2223)
        self.assertEqual(chunks[-1].id, 0x7F7F)
        self.assertEqual({chunk.flags for chunk in chunks}, {0, 1, 2, 3})
        lzx = [chunk for chunk in chunks if chunk.flags == 2]
        self.assertEqual([chunk.name for chunk in lzx], ["Protection"])

    def test_lzx_not_decoded(self):
        protection = game_exe().chunk(0x2242)
        with self.assertRaisesRegex(ValueError, "LZX"):
            game_exe().decode(protection)

    def test_other_executables(self):
        editor = exe.Executable.load(REPO / "Editor" / "editor_eur.exe")
        self.assertEqual(editor.build, 284)
        self.assertEqual(len(mmf2.image_bank(editor)), 254)
        launcher = exe.Executable.load(REPO / "TheEscapists.exe")
        self.assertEqual(launcher.build, 284)
        self.assertEqual(len(mmf2.image_bank(launcher)), 17)

    def test_unknown_container(self):
        with self.assertRaises(ValueError):
            exe.Executable.load(REPO / "settings.cfg")


class ImageTest(unittest.TestCase):

    def test_bank(self):
        bank = images()
        self.assertEqual(len(bank), 3962)
        self.assertEqual({image.mode for image in bank}, {4})
        self.assertEqual(sum(1 for image in bank if image.has_alpha), 1067)
        self.assertEqual([image.index for image in bank], list(range(3962)))

    def test_rgba(self):
        for image in images()[:200]:
            with self.subTest(image=image.index):
                self.assertEqual(len(image.rgba()),
                                 image.width * image.height * 4)

    def test_transparent_key_masks_pixels(self):
        masked = 0
        for image in images():
            if image.has_alpha:
                continue
            data = image.rgba()
            if 0 in data[3::4]:
                masked += 1
        self.assertGreater(masked, 0)

    @unittest.skipUnless(Image, "Pillow requis pour relire les atlas GIF")
    def test_colour_order_matches_tile_atlas(self):
        """Les images 16x16 de la banque sont des tuiles des atlas (BGR)."""
        raw = crypto.decrypt_file(REPO / "Data" / "images" / "tiles_TOL.gif")
        atlas = Image.open(BytesIO(raw)).convert("RGBA")
        tiles = {}
        for n in range(100):
            col, line = n // 25, n % 25
            box = (col * 16, line * 16, col * 16 + 16, line * 16 + 16)
            tiles.setdefault(atlas.crop(box).tobytes(), n)

        direct = swapped = 0
        for image in images():
            if (image.width, image.height) != (16, 16):
                continue
            data = image.rgba()
            if data in tiles:
                direct += 1
            flip = bytearray(data)
            flip[0::4], flip[2::4] = data[2::4], data[0::4]
            if bytes(flip) in tiles:
                swapped += 1
        self.assertGreater(direct, 0)
        self.assertEqual(swapped, 0)

    def test_alpha_plane(self):
        image = next(image for image in images() if image.has_alpha)
        alpha = image.rgba()[3::4]
        self.assertEqual(len(alpha), image.width * image.height)
        self.assertIn(255, alpha)
        self.assertIn(0, alpha)


class SoundTest(unittest.TestCase):

    def test_bank(self):
        bank = mmf2.sound_bank(game_exe())
        self.assertEqual(len(bank), 26)
        self.assertEqual({sound.extension for sound in bank}, {".wav", ".ogg"})
        for sound in bank:
            with self.subTest(sound=sound.name):
                self.assertIn(sound.extension, (".wav", ".ogg"))
                self.assertTrue(sound.data[:4] in (b"RIFF", b"OggS"))


class ExtensionTest(unittest.TestCase):

    def test_list(self):
        extensions = mmf2.extension_list(game_exe())
        self.assertEqual(len(extensions), 35)
        self.assertEqual([ext["handle"] for ext in extensions], list(range(35)))
        self.assertEqual(extensions[1]["name"], "AdvDir.mfx")
        self.assertTrue(all(ext["name"].endswith(".mfx") for ext in extensions))

    def test_object_types(self):
        bank = object_bank()
        self.assertEqual(len(bank), 774)
        by_name = {info.name: info for info in bank.values()}
        advanced = by_name["Advanced Direction Object"]
        self.assertEqual(advanced.type, 33)
        self.assertEqual(advanced.type_name, "AdvDir.mfx")
        self.assertEqual(by_name["Mouse"].type, 2)
        self.assertEqual(by_name["Mouse"].type_name, "Active")

    def test_unknown_extension_index(self):
        info = mmf2.ObjectInfo(1, 99, "test")
        self.assertEqual(info.type_name, "Extension 67")


class FrameTest(unittest.TestCase):

    def test_frames(self):
        bank = frames()
        self.assertEqual(len(bank), 12)
        self.assertEqual(bank[6].name, "game")
        self.assertEqual((bank[6].width, bank[6].height), (1500, 1500))
        self.assertEqual(len(bank[6].instances), 607)
        self.assertEqual(sum(len(frame.layers) for frame in bank), 35)

    def test_events_terminator(self):
        for frame in frames():
            with self.subTest(frame=frame.name):
                self.assertIsNotNone(frame.events)
                self.assertTrue(frame.events.endswith(b"<<ER"))

    def test_event_groups(self):
        bank = object_bank()
        total = 0
        names = set()
        for frame in frames():
            data = mmf2.parse_events(frame.events, bank, extensions())
            self.assertGreater(data["header"]["max_objects"], 0)
            self.assertGreater(len(data["groups"]), 0)
            self.assertEqual(sum(group["length"] for group in data["groups"])
                             + data["groups"][0]["offset"],
                             len(frame.events) - 4)
            for group in data["groups"]:
                for item in group["conditions"] + group["actions"]:
                    names.add(item["object_type_name"])
            total += len(data["groups"])
        self.assertEqual(total, 8278)
        self.assertIn("nvar.mfx", names)
        self.assertIn("Active", names)

    def test_first_group(self):
        frame = frames()[2]
        group = mmf2.parse_events(frame.events, object_bank(),
                                  extensions())["groups"][0]
        self.assertGreater(len(group["conditions"]), 0)
        self.assertEqual(group["conditions"][0]["object_type_name"], "System")


# --- Anaconda -------------------------------------------------------------

class AnacondaTest(unittest.TestCase):

    def test_transform_part(self):
        self.assertEqual(
            anaconda.transform_part("The Escapists".encode("utf-16-le")),
            b"The Escapists")

    def test_key(self):
        executable = game_exe()
        self.assertEqual(len(executable.key), 256)
        self.assertEqual(executable.key, executable.key)
        other = anaconda.make_key(executable.editor_filename, executable.name,
                                  executable.copyright, 284)
        self.assertNotEqual(other, executable.key)


# --- PNG ------------------------------------------------------------------

class PngTest(unittest.TestCase):

    def test_header(self):
        data = png.to_png(2, 1, b"\xff\x00\x00\xff\x00\x00\xff\xff")
        self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
        width, height = struct.unpack(">II", data[16:24])
        self.assertEqual((width, height), (2, 1))

    def test_size_check(self):
        with self.assertRaises(ValueError):
            png.to_png(2, 2, b"\0" * 4)


# --- ligne de commande ----------------------------------------------------

class CliTest(unittest.TestCase):

    def run_cli(self, *argv):
        buffer = StringIO()
        with redirect_stdout(buffer):
            cli.main(list(argv))
        return buffer.getvalue()

    def test_maps(self):
        rows = json.loads(self.run_cli("maps", "--json"))
        self.assertEqual(len(rows), 18)
        self.assertEqual(rows[0]["file"], "BC.map")

    def test_exe_info(self):
        info = json.loads(self.run_cli("exe", "info", "--json"))
        self.assertEqual(info["build"], 286)
        self.assertEqual(info["chunks"], 43)

    def test_exe_extensions(self):
        rows = json.loads(self.run_cli("exe", "extensions", "--json"))
        self.assertEqual(len(rows), 35)

    def test_val(self):
        entries = json.loads(self.run_cli("val", "--json"))
        self.assertEqual(sorted(entries), list(gamedata.LANGS))


class GameModeTest(unittest.TestCase):
    """Donnees du mode jeu : animations, icones, recettes."""

    def test_object_animations(self):
        animations = mmf2.object_animations(game_exe())
        walk = animations["Player_0"][0]
        self.assertEqual(sorted(walk), [0, 8, 16, 24])
        self.assertTrue(all(len(frames) == 2 for frames in walk.values()))
        # Icônes : animations 3 et 4 absentes, 281 images pour 279 objets.
        icons = animations["Items_HUD"]
        self.assertNotIn(3, icons)
        self.assertNotIn(4, icons)
        self.assertEqual(sum(len(dirs) for dirs in icons.values()), 281)
        for name in ("Inmate", "Guard", "Outfit - Inmate", "Outfit - Guard"):
            self.assertIn(0, animations[name])

    def test_recipes_resolve(self):
        from escapists import crafting

        for lang in ("fre", "eng"):
            data = crafting.load(GAME, lang)
            self.assertEqual(len(data["items"]), 279)
            self.assertEqual(len(data["recipes"]), 63)
        recipes = {r["result"]: r for r in crafting.load(GAME, "fre")["recipes"]}
        cutters = recipes[120]                     # Cutters fragiles
        self.assertEqual(cutters["intellect"], 40)
        self.assertEqual([(i["any"], i["count"]) for i in cutters["ingredients"]],
                         [([62], 2), ([13], 1)])
        self.assertEqual(recipes[72]["ingredients"][0]["any"], [12])  # Timber x2

    @unittest.skipIf(Image is None, "Pillow absent")
    def test_sprite_atlas(self):
        from escapists import sprites

        png_bytes, description = sprites.build(GAME)
        atlas = Image.open(BytesIO(png_bytes))
        self.assertEqual(atlas.width, 512)
        self.assertEqual(len(description["items"]), 281)
        for handle in description["items"].values():
            x, y, width, height = description["frames"][handle][:4]
            self.assertLessEqual(x + width, atlas.width)
            self.assertLessEqual(y + height, atlas.height)


class TutorialTest(unittest.TestCase):
    """Didacticiel : frame « tutorial » de l'exe et monde de tutorial.map."""

    def test_tutorial_frame_script(self):
        frame = [f for f in frames() if f.name == "tutorial"][0]
        groups = mmf2.parse_events(frame.events, object_bank(), extensions())
        dump = json.dumps(groups, default=str)
        for marker in ("Data\\\\Maps\\\\tutorial.map", "popup_num", "Durden", "48,0,0,0", "808x264"):
            self.assertIn(marker, dump)
        texts = gamedata.load_data(GAME, "fre").sections["Tut"]
        self.assertEqual(len(texts), 18)
        self.assertTrue(texts["4"].startswith("1@"))

    def test_vent_route_to_durden(self):
        from collections import deque
        from escapists import world

        data = world.build_world(maps.GameMap.load(REPO / "Data" / "Maps" / "tutorial.map"), GAME)
        self.assertTrue(data["tutorial"])
        grid = data["vents"]
        start, goal = (64, 37), (46, 27)           # grille de ta cellule -> celle de Durden
        self.assertIn({"x": 64, "y": 37, "name": "VENT"}, data["vent_objects"])
        seen, queue = {start}, deque([start])
        while queue:
            x, y = queue.popleft()
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if (nx, ny) not in seen and grid[ny][nx] == "1":
                    seen.add((nx, ny))
                    queue.append((nx, ny))
        self.assertIn(goal, seen)
        # Trou de sortie (808,264) praticable, case de destination du bureau aussi.
        self.assertEqual(data["solid"][16][50], "0")
        self.assertEqual(data["solid"][38][64], "0")

    def test_npcs_reach_the_player_through_stairs(self):
        from collections import deque
        from escapists import world

        game_map = maps.GameMap.load(REPO / "Data" / "Maps" / "perks.map")
        data = world.build_world(game_map, GAME)
        solid = data["solid"]
        tiles = data["tiles"]
        # Les marches (96, 97) sont praticables, les murs de cellule (7) non.
        self.assertEqual(solid[35][43], "0")
        self.assertEqual(tiles[35][43], 97)
        self.assertEqual(solid[39][38], "0")
        self.assertEqual(tiles[39][38], 96)
        doors = {(obj.x, obj.y) for obj in game_map.objects
                 if obj.level == 1 and obj.name.startswith("DOOR")}
        start = (data["spawn"]["x"] // 16, (data["spawn"]["y"] - 2) // 16)
        seen, queue = {start}, deque([start])
        while queue:
            x, y = queue.popleft()
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                inside = 0 <= ny < len(solid) and 0 <= nx < len(solid[0])
                if inside and (nx, ny) not in seen and (solid[ny][nx] == "0" or (nx, ny) in doors):
                    seen.add((nx, ny))
                    queue.append((nx, ny))
        stuck = [npc for npc in data["npcs"]
                 if (npc["x"] // 16, (npc["y"] - 2) // 16) not in seen]
        self.assertEqual(stuck, [])


class LogicTest(unittest.TestCase):
    """Interpretation des groupes de la frame « game » (module ``logic``)."""

    @classmethod
    def setUpClass(cls):
        cls.jeu = logic.GameLogic.load(GAME, "fre")

    @staticmethod
    def condition(number, comparison, left, right, name="System"):
        return {"object_type_name": name, "number": number, "parameters": [
            {"type": "expression", "items": left},
            {"type": "expression", "comparison": comparison, "items": right},
        ]}

    @staticmethod
    def variable(name):
        return [{"type": "object", "object_type": 36, "number": 80,
                 "object_info": 180, "object_name": "Named variable object"},
                {"type": "string", "value": name},
                {"type": "raw", "object_type": -1, "number": -2, "data": ""}]

    def test_compare_and_variable(self):
        world = logic.World()
        world.set_number("T_hour", 8)
        interpreter = logic.Interpreter({}, world)
        condition = self.condition(-3, ">=", self.variable("T_hour"),
                                   [{"type": "long", "value": 8}])
        self.assertTrue(interpreter.condition(condition))
        condition["parameters"][1]["comparison"] = "<"
        self.assertFalse(interpreter.condition(condition))

    def test_ini_lookup(self):
        data = {"Routines": {"2": "Appel matinal"}}
        interpreter = logic.Interpreter(data)
        value = interpreter.value([
            {"type": "object", "object_type": 63, "number": 85, "object_info": 69,
             "object_name": "INI_DATA"},
            {"type": "string", "value": "Routines"},
            {"type": "raw", "object_type": -1, "number": -3, "data": ""},
            {"type": "string", "value": "2"},
            {"type": "raw", "object_type": -1, "number": -2, "data": ""},
        ])
        self.assertEqual(value, "Appel matinal")

    def test_or_blocks(self):
        """« T_hour >= 23 OU T_hour < 8 » : la condition System -24 separe les blocs."""
        world = logic.World()
        interpreter = logic.Interpreter({}, world)
        conditions = [
            self.condition(-3, ">=", self.variable("T_hour"), [{"type": "long", "value": 23}]),
            {"object_type_name": "System", "number": -24, "parameters": []},
            self.condition(-3, "<", self.variable("T_hour"), [{"type": "long", "value": 8}]),
        ]
        for hour, expected in ((3, True), (23, True), (12, False)):
            world.set_number("T_hour", hour)
            self.assertEqual(interpreter.conditions_hold(conditions), expected, hour)

    def test_unknown_condition_is_reported(self):
        interpreter = logic.Interpreter({})
        interpreter.condition({"object_type_name": "Active", "number": -28,
                               "parameters": []})
        self.assertIn(("Active", -28), interpreter.unknown_conditions)

    def test_group_activation(self):
        """``System -12`` lit l'etat du conteneur ; 6 / 7 l'activent / desactivent."""
        world = logic.World()
        interpreter = logic.Interpreter({}, world)
        pointer = [{"type": "group_pointer", "id": 5}]
        condition = {"object_type_name": "System", "number": -12,
                     "parameters": pointer, "other_flags": 0}
        self.assertTrue(interpreter.condition(condition))   # actif par defaut
        interpreter.action({"object_type_name": "System", "number": 7,
                            "parameters": pointer})
        self.assertFalse(interpreter.condition(condition))
        condition["other_flags"] = 1                        # « Not »
        self.assertTrue(interpreter.condition(condition))
        interpreter.action({"object_type_name": "System", "number": 6,
                            "parameters": pointer})
        self.assertIn(5, world.activated)

    def test_containers(self):
        """433 conteneurs equilibres, dont les jeux de routines inactifs au depart."""
        parents, initial = self.jeu.parents, self.jeu.initial
        self.assertEqual(len(parents), 5473)
        self.assertEqual(len(initial), 433)
        for name in ("MinSec", "MedSec", "MaxSec", "Camp"):
            self.assertFalse(initial[self.jeu._container_id(name)], name)
        self.assertTrue(initial[self.jeu._container_id("Schedules")])

    def test_real_schedule(self):
        """Les horaires sortent de l'execution des vrais groupes de la frame."""
        periods = self.jeu.schedule("MinSec")
        self.assertGreaterEqual(len(periods), 10)
        # Journee complete, sans trou.
        self.assertEqual(periods[0]["from"], 0)
        self.assertEqual(periods[-1]["to"], 1440)
        for before, after in zip(periods, periods[1:]):
            self.assertEqual(before["to"], after["from"])
        def at(hour):
            return next(row for row in periods if row["from"] <= hour * 60 < row["to"])

        self.assertEqual(at(8)["key"], 2)                 # 08:00, appel matinal
        self.assertEqual(at(8)["zone"], "Rollcall")
        # 09:00, petit dejeuner : la « Fermeture » qui sortait avant venait d'un
        # conteneur de confinement active sur une condition non decodee.
        self.assertEqual(at(9)["key"], 4)
        self.assertEqual(at(9)["zone"], "Canteen")
        # Extinction des feux de 23:00 a 08:00 (groupe 1845, T_hour >= 23 OU < 8),
        # la nuit garde la routine ecrite la veille au soir.
        self.assertEqual(at(23)["key"], 1)
        self.assertEqual(at(3)["key"], 1)
        self.assertEqual(at(3)["zone"], "YourCell")
        self.assertEqual(at(12)["key"], 6)                # 12:00, dejeuner
        self.assertEqual(at(16)["cr"], "Workout")         # 16:00, sport (MinSec)
        self.assertEqual(at(22)["key"], 12)               # 22:00, appel du soir
        self.assertEqual(at(22)["zone"], "Rollcall")
        # Les quatre jeux de routines ne s'executent pas pareil.
        self.assertNotEqual(self.jeu.schedule("Camp"), periods)
        self.assertNotEqual(self.jeu.schedule("MaxSec"), periods)

    def test_coverage(self):
        coverage = self.jeu.coverage()
        self.assertEqual(coverage["groups"], 5473)
        self.assertGreater(coverage["routine_groups"], 50)
        self.assertGreater(coverage["runnable"], 1000)
        self.assertLess(coverage["runnable"], 5473)       # le reste est signale

    def test_payload(self):
        payload = self.jeu.payload("MinSec")
        self.assertEqual(payload["frame"], "game")
        self.assertEqual(payload["routine_set"], "MinSec")
        self.assertTrue(payload["periods"])
        self.assertTrue(payload["ignored"])


if __name__ == "__main__":
    unittest.main()
