"""Decompilation des evenements : expressions, groupes et CLI.

Les tests s'executent sur l'executable du depot :

    python -m unittest discover -s re/tests -v
"""

import json
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "re" / "tools"))

from escapists import cli, decompile, exe, expressions, logic, mmf2  # noqa: E402

GAME = str(REPO)
_cache = {}


def game_exe():
    if "exe" not in _cache:
        _cache["exe"] = exe.Executable.load(REPO / "TheEscapists_eur.exe")
    return _cache["exe"]


def objects():
    if "objects" not in _cache:
        _cache["objects"] = mmf2.object_bank(game_exe())
    return _cache["objects"]


def program():
    if "program" not in _cache:
        extensions = {row["handle"]: row["name"]
                      for row in mmf2.extension_list(game_exe())}
        frame = next(frame for frame in mmf2.frame_list(game_exe())
                     if frame.name == "game")
        _cache["program"] = mmf2.parse_events(frame.events, objects(), extensions)
    return _cache["program"]


def rows():
    if "rows" not in _cache:
        _cache["rows"] = decompile.decompile(program(), objects())
    return _cache["rows"]


def operator(number):
    return {"type": "raw", "object_type": 0, "number": number, "data": ""}


def named_variable(name, kind=80):
    return [{"type": "object", "object_type": 36, "number": kind,
             "object_info": 180, "object_name": "Named variable object",
             "data": ""},
            {"type": "string", "value": name},
            {"type": "raw", "object_type": -1, "number": -2, "data": ""}]


class ExpressionTest(unittest.TestCase):
    """Operateurs, fonctions et arguments d'une expression MMF2."""

    def renderer(self):
        return decompile.Renderer(objects(), {})

    def test_operator_table(self):
        self.assertEqual(expressions.operator(2), "Plus")
        self.assertEqual(expressions.operator(4), "Minus")
        self.assertEqual(expressions.SYSTEM_EXPRESSIONS[-2], "EndParenthesis")
        self.assertEqual(expressions.object_expression(16), "AlterableValue")

    def test_precedence(self):
        """``2 * 3 + 1`` : Multiply passe avant Plus."""
        items = [{"type": "long", "value": 2}, operator(6),
                 {"type": "long", "value": 3}, operator(2),
                 {"type": "long", "value": 1}]
        self.assertEqual(self.renderer().expression(items), "2 * 3 + 1")

    def test_parenthesis(self):
        items = [{"type": "raw", "object_type": -1, "number": -1, "data": ""},
                 {"type": "long", "value": 2}, operator(2),
                 {"type": "long", "value": 3},
                 {"type": "raw", "object_type": -1, "number": -2, "data": ""},
                 operator(6), {"type": "long", "value": 4}]
        self.assertEqual(self.renderer().expression(items), "(2 + 3) * 4")

    def test_named_variable(self):
        self.assertEqual(self.renderer().expression(named_variable("T_hour")),
                         'Var("T_hour")')
        self.assertEqual(self.renderer().expression(named_variable("CR", 81)),
                         'VarStr("CR")')

    def test_ini_arguments(self):
        items = [{"type": "object", "object_type": 63, "number": 85,
                  "object_info": 69, "object_name": "INI_DATA", "data": ""},
                 {"type": "string", "value": "Routines"},
                 {"type": "raw", "object_type": -1, "number": -3, "data": ""},
                 {"type": "string", "value": "2"},
                 {"type": "raw", "object_type": -1, "number": -2, "data": ""}]
        self.assertEqual(self.renderer().expression(items),
                         'INI_DATA("Routines", "2")')

    def test_nested_arguments(self):
        """``Find(a, b, c)`` : chaque argument garde ses propres termes."""
        find = {"type": "raw", "object_type": -1, "number": 53, "data": ""}
        comma = {"type": "raw", "object_type": -1, "number": -3, "data": ""}
        close = {"type": "raw", "object_type": -1, "number": -2, "data": ""}
        items = ([find] + named_variable("Overlapper", 81) + [comma]
                 + [{"type": "string", "value": "_"}, operator(2),
                    {"type": "long", "value": 2}, comma,
                    {"type": "long", "value": 0}, close])
        self.assertEqual(self.renderer().expression(items),
                         'Find(VarStr("Overlapper"), "_" + 2, 0)')

    def test_unknown_term_is_marked(self):
        items = [{"type": "raw", "object_type": -1, "number": 999, "data": ""}]
        self.assertIn("?", self.renderer().expression(items))


class EvaluationTest(unittest.TestCase):
    """L'interpreteur applique les operateurs au lieu de tout additionner."""

    def test_operators(self):
        interpreter = logic.Interpreter({})
        self.assertEqual(interpreter.value(
            [{"type": "long", "value": 7}, operator(4),
             {"type": "long", "value": 2}]), 5)
        self.assertEqual(interpreter.value(
            [{"type": "long", "value": 2}, operator(6),
             {"type": "long", "value": 3}, operator(2),
             {"type": "long", "value": 1}]), 7)

    def test_text_concatenation(self):
        interpreter = logic.Interpreter({})
        self.assertEqual(interpreter.value(
            [{"type": "string", "value": "a"}, operator(2),
             {"type": "long", "value": 2}]), "a2")

    def test_global_string(self):
        world = logic.World()
        world.global_strings[4] = "Center Perks"
        interpreter = logic.Interpreter({}, world)
        payload = {"type": "raw", "object_type": -1, "number": 50,
                   "data": "000000000400"}
        self.assertEqual(interpreter.value([payload]), "Center Perks")


class DecompileTest(unittest.TestCase):
    """Groupes de la frame « game » rendus en texte."""

    def test_every_group_is_rendered(self):
        rows_ = rows()
        self.assertEqual(len(rows_), 5473)
        self.assertTrue(all(row["conditions"] or row["actions"] for row in rows_))

    def test_containers_are_named(self):
        containers = {row["container"] for row in rows()}
        self.assertIn("Code > Schedules > Hour tickover", containers)
        self.assertTrue(any(name.startswith("Load Map From File") for name in containers))

    def test_create_object(self):
        """``Create 0`` : l'objet cree est nomme, pas un numero."""
        created = [action for row in rows() for action in row["actions"]
                   if action.startswith("créer ")]
        self.assertGreater(len(created), 100)
        self.assertTrue(all('"' in action for action in created))

    def test_named_variables_and_schedules(self):
        text = "\n".join(row["text"] for row in rows())
        self.assertIn('Var("T_hour")', text)
        self.assertIn("activer groupe", text)
        self.assertIn("désactiver groupe", text)

    def test_unknown_is_signalled(self):
        """Ce qui n'est pas decode est marque ``?``, jamais invente."""
        unknown = [row for row in rows() if "?" in row["text"]]
        self.assertGreater(len(unknown), 0)
        self.assertLess(len(unknown), 200)

    def test_search(self):
        found = decompile.search(rows(), "Guard")
        self.assertGreater(len(found), 100)
        self.assertTrue(all("guard" in row["text"].lower()
                            or "guard" in row["container"].lower()
                            for row in found))

    def test_frame_loader(self):
        loaded = decompile.load(GAME, "game")
        self.assertEqual(len(loaded), len(rows()))


class DecompileCliTest(unittest.TestCase):

    def run_cli(self, *argv):
        buffer = StringIO()
        with redirect_stdout(buffer):
            cli.main(list(argv))
        return buffer.getvalue()

    def test_json(self):
        found = json.loads(self.run_cli("decompile", "--grep", "Hour tickover",
                                        "--json"))
        self.assertGreater(len(found), 3)
        self.assertTrue(all("conditions" in row and "actions" in row
                            for row in found))

    def test_text(self):
        output = self.run_cli("decompile", "--grep", "créer", "--limit", "1")
        self.assertIn("ALORS créer", output)


if __name__ == "__main__":
    unittest.main()
