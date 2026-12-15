"""Interpretation des evenements MMF2 de la frame « game » (5 473 groupes).

``mmf2.parse_events`` decode les groupes mais ne leur donne pas de sens : les
identifiants de conditions et d'actions sont ceux du runtime, sans table de
noms dans le binaire. Ce module les **execute** sur un etat de monde minimal.

La table de semantique ci-dessous ne contient que ce que la forme des
parametres prouve (voir ``README`` et ``re/docs/08-moteur-mmf2.md``) :

* ``System -3`` : comparer deux valeurs (deux expressions, la seconde porte la
  comparaison) ;
* ``System -16`` : declencheur nomme, dont le nom est la chaine passee a
  l'action ``System 14`` (les deux listes de noms se recoupent) ;
* ``nvar.mfx 80 / 81 / 88`` : ecrire, ajouter, ecrire du texte dans une
  variable nommee — le nom est le premier parametre, la valeur le second ;
* ``INI_DATA 85`` : lire une cle de ``data_<lang>.dat`` (section, cle).

Les expressions sont evaluees avec la grammaire du runtime (voir
:mod:`escapists.expressions`) : operateurs infixes ``Plus`` / ``Minus`` /
``Multiply`` / ``Divide``..., appels ``NamedVariable("x")`` et
``INI_DATA("section", "cle")``, expressions systeme ``GlobalValue``,
``GlobalString``, ``ToString``, ``LoopIndex``...

Tout identifiant absent de la table est **signale**, jamais invente :
``coverage()`` compte les groupes entierement interpretables et
``Interpreter.unknown_*`` liste ce qui manque.

Les horaires de routine viennent de l'execution : ``GameLogic.schedule``
rejoue les groupes qui ecrivent ``CR``, ``CR_num``, ``Lesson``, ``Free_Type``
et les verrous de portes, a chaque quart d'heure, pour un jeu de routines
(``Camp``, ``MinSec``, ``MedSec``, ``MaxSec`` — champ ``RoutineSet`` des
cartes). Les conditions non decodees de ces groupes sont ignorees et
comptees ; rien d'autre n'est suppose.
"""

import collections
import math
import struct
from pathlib import Path

from . import exe as exe_module
from . import expressions, gamedata, mmf2, names

FRAME = "game"
COMPARISONS = {
    "==": lambda a, b: a == b,
    "!=": lambda a, b: a != b,
    "<=": lambda a, b: a <= b,
    "<": lambda a, b: a < b,
    ">=": lambda a, b: a >= b,
    ">": lambda a, b: a > b,
}

# Variables nommees qui decrivent la routine en cours.
ROUTINE_VARIABLES = ("CR", "CR_num", "Lesson", "Free_Type",
                     "Doors_Cell_Locked", "Doors_Outside_Locked",
                     "Trigger_Lock_OuterDoors")


def _number(value):
    """Conversion numerique du runtime (texte non numerique -> 0)."""
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return value
    try:
        return int(float(str(value).strip()))
    except (TypeError, ValueError):
        return 0


def _text(value):
    """Conversion en texte, sans le ``.0`` des flottants entiers."""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _first(values):
    return values[0] if values else 0


def _apply(number, left, right):
    """Operateur infixe applique a deux valeurs (``Plus`` concatene)."""
    if number == 2:                              # Plus
        if isinstance(left, str) or isinstance(right, str):
            return _text(left) + _text(right)
        return _number(left) + _number(right)
    if number == 4:                              # Minus
        return _number(left) - _number(right)
    if number == 6:                              # Multiply
        return _number(left) * _number(right)
    if number == 8:                              # Divide
        divisor = _number(right)
        return _number(left) / divisor if divisor else 0
    if number == 10:                             # Modulus
        divisor = _number(right)
        return _number(left) % divisor if divisor else 0
    if number == 12:                             # Power
        return _number(left) ** _number(right)
    if number == 14:                             # AND
        return int(_number(left)) & int(_number(right))
    if number == 16:                             # OR
        return int(_number(left)) | int(_number(right))
    if number == 18:                             # XOR
        return int(_number(left)) ^ int(_number(right))
    return left


def _min(values):
    return min(_number(value) for value in values) if values else 0


def _max(values):
    return max(_number(value) for value in values) if values else 0


# Expressions du System qui s'evaluent sans etat de jeu supplementaire.
_SYSTEM_FUNCTIONS = {
    1: lambda values: 0,                     # Random : non deterministe
    4: lambda values: _text(_first(values)),  # ToString
    5: lambda values: _number(_first(values)),  # ToNumber
    10: lambda values: math.sin(math.radians(_number(_first(values)))),
    11: lambda values: math.cos(math.radians(_number(_first(values)))),
    12: lambda values: math.tan(math.radians(_number(_first(values)))),
    13: lambda values: math.sqrt(abs(_number(_first(values)))),
    16: lambda values: format(int(_number(_first(values))), "x"),
    17: lambda values: format(int(_number(_first(values))), "b"),
    22: lambda values: len(_text(_first(values))),      # StringLength
    28: lambda values: int(_number(_first(values))),    # ToInt
    29: lambda values: abs(_number(_first(values))),    # Abs
    30: lambda values: math.ceil(_number(_first(values))),
    31: lambda values: math.floor(_number(_first(values))),
    35: lambda values: 0 if _number(_first(values)) else 1,   # Not
    40: _min, 41: _max,
    46: lambda values: 0,                    # LoopIndex : boucles non simulees
    48: lambda values: round(_number(_first(values))),
    51: lambda values: _text(_first(values)).lower(),
    52: lambda values: _text(_first(values)).upper(),
    53: lambda values: _text(_first(values)).find(
        _text(values[1]) if len(values) > 1 else ""),
    60: lambda values: 0,                    # Zero
    61: lambda values: "",                   # Empty
}


# Zone exigee par la routine, d'apres son nom (ou son type de periode libre).
ZONE_OF = {
    "MorningRollcall": "Rollcall", "EveningRollcall": "Rollcall",
    "Breakfast": "Canteen", "Lunch": "Canteen", "EveningMeal": "Canteen",
    "Workout": "Gym", "Shower": "Showers",
}


def build_containers(groups):
    """Conteneurs de groupes (``NewGroup`` .. ``GroupEnd``) de la frame.

    Rend ``(parents, initial)`` : ``parents[i]`` est la liste des identifiants
    de conteneurs qui englobent le groupe d'evenements ``i`` (du plus
    exterieur au plus interieur), ``initial`` l'etat d'activation de depart
    ``{id: actif}`` lu dans le bit « inactif » de chaque definition.
    """
    stack = []
    parents = []
    initial = {}
    for group in groups:
        numbers = [item.get("number") for item in group.get("conditions") or []
                   if item.get("object_type_name") == "System"]
        if -10 in numbers:
            for item in group["conditions"]:
                if item.get("object_type_name") == "System" and item.get("number") == -10:
                    for parameter in item.get("parameters") or []:
                        if parameter.get("type") == "group":
                            stack.append(parameter["id"])
                            initial[parameter["id"]] = not parameter["inactive"]
        parents.append(list(stack))
        if -11 in numbers and stack:
            stack.pop()
    return parents, initial


class World:
    """Etat minimal d'une frame : variables nommees, sans objets graphiques."""

    def __init__(self):
        self.numbers = {}
        self.strings = {}
        self.global_numbers = {}         # GlobalValue(index)
        self.global_strings = {}         # GlobalString(index)
        self.active = {}                 # id de conteneur -> actif ?
        self.activated = set()           # conteneurs actives depuis le dernier tour

    def set_group(self, group_id, active):
        if active and not self.active.get(group_id, True):
            self.activated.add(group_id)
        self.active[group_id] = active

    def group_active(self, group_id):
        return self.active.get(group_id, True)

    def number(self, name, default=0):
        return self.numbers.get(name, default)

    def set_number(self, name, value):
        self.numbers[name] = value

    def add_number(self, name, value):
        self.numbers[name] = self.number(name) + value

    def string(self, name, default=""):
        return self.strings.get(name, default)

    def set_string(self, name, value):
        self.strings[name] = value

    def global_number(self, index, default=0):
        return self.global_numbers.get(index, default)

    def global_string(self, index, default=""):
        return self.global_strings.get(index, default)


class Interpreter:
    """Execute des groupes d'evenements sur un :class:`World`.

    ``data`` est le contenu de ``data_<lang>.dat`` sous la forme
    ``{section: {cle: texte}}`` : il sert aux expressions ``INI_DATA``.
    """

    def __init__(self, data=None, world=None):
        self.data = data or {}
        self.world = world or World()
        self.trigger = ""
        self.triggers = []
        self.unknown_conditions = collections.Counter()
        self.unknown_actions = collections.Counter()
        self.unknown_terms = collections.Counter()
        self.ignore_unknown = True
        self.current_container = None

    # -- expressions -------------------------------------------------------
    def value(self, items):
        """Valeur d'une expression (grammaire de :mod:`escapists.expressions`)."""
        tokens = expressions.tokenize(items)
        result, _ = self._parse(tokens, 0, 0)
        return result

    def _parse(self, tokens, pos, minimum):
        """Expression infixe -> valeur, par priorite d'operateur."""
        left, pos = self._primary(tokens, pos)
        while pos < len(tokens) and tokens[pos][0] == "op":
            number = tokens[pos][1]
            _, precedence = expressions.INFIX.get(number, (None, -1))
            if precedence < minimum:
                break
            pos += 1
            right, pos = self._parse(tokens, pos, precedence + 1)
            left = _apply(number, left, right)
        return left, pos

    def _primary(self, tokens, pos):
        if pos >= len(tokens):
            return 0, pos
        kind, payload = tokens[pos]
        if kind == "open":
            value, pos = self._parse(tokens, pos + 1, 0)
            if pos < len(tokens) and tokens[pos][0] == "close":
                pos += 1
            return value, pos
        if kind == "term":
            item, arguments = payload
            return self._term(item, arguments), pos + 1
        return 0, pos + 1                        # operateur sans operande

    def _term(self, item, arguments):
        """Valeur d'un terme : litteral, variable nommee, INI, System..."""
        kind = item.get("type")
        if kind in ("long", "double", "string"):
            return item.get("value", 0)
        values = [self._parse(argument, 0, 0)[0] for argument in arguments]
        if kind == "object":
            name = item.get("object_name") or ""
            if name == "Named variable object" and values:
                return self._variable(str(values[0]), item.get("number"))
            if name in ("INI_DATA", "INI_SPEECH") and len(values) >= 2:
                return self._ini(str(values[0]), str(values[1]))
        elif kind == "raw" and item.get("object_type") == -1:
            return self._system(item, values)
        self.unknown_terms[(item.get("object_name") or item.get("object_type"),
                            item.get("number"))] += 1
        return 0

    def _system(self, item, values):
        """Expressions du System : conversions, globales, maths, boucles."""
        number = item.get("number")
        payload = bytes.fromhex(item.get("data") or "")
        if number in (24, 49, 50):               # GlobalValue / GlobalString
            index = struct.unpack_from("<h", payload, 4)[0] if len(payload) >= 6 else 0
            if number == 24:
                return self.world.global_number(index)
            return self.world.global_string(index)
        handler = _SYSTEM_FUNCTIONS.get(number)
        if handler is None:
            self.unknown_terms[("System", number)] += 1
            return 0
        return handler(values)

    def _variable(self, name, number):
        """Lecture d'une variable nommee (nombre, ou texte pour 81/89)."""
        if number in (81, 89) and name in self.world.strings:
            return self.world.string(name)
        return self.world.number(name)

    def _ini(self, section, key):
        return (self.data.get(section) or {}).get(str(key), "")

    @staticmethod
    def _pair(interpreter, item):
        parameters = item.get("parameters") or []
        if len(parameters) < 2:
            return None, None
        return (interpreter.value(parameters[0].get("items")),
                interpreter.value(parameters[1].get("items")))

    # -- conditions --------------------------------------------------------
    def condition(self, item):
        """Vrai, faux, ou ``None`` si l'identifiant n'est pas decode."""
        handler = CONDITIONS.get((item.get("object_type_name"), item.get("number")))
        if handler is None:
            self.unknown_conditions[(item.get("object_type_name"), item.get("number"))] += 1
            return True if self.ignore_unknown else None
        return handler(self, item)

    # -- actions -----------------------------------------------------------
    def action(self, item):
        handler = ACTIONS.get((item.get("object_type_name"), item.get("number")))
        if handler is None:
            self.unknown_actions[(item.get("object_type_name"), item.get("number"))] += 1
            return False
        handler(self, item)
        return True

    # -- execution ---------------------------------------------------------
    def conditions_hold(self, conditions):
        """Les conditions d'un groupe : des blocs ET, relies par des OU.

        MMF2 ecrit un ``OU`` entre deux blocs sous la forme d'une condition
        ``System -24`` sans parametre (les autres conditions portent le bit
        ``flags`` 0x20). Exemple reel : « T_hour >= 23 OU T_hour < 8 ».
        """
        blocks = [[]]
        for item in conditions or []:
            if (item.get("object_type_name"), item.get("number")) == OR_MARKER:
                blocks.append([])
            else:
                blocks[-1].append(item)
        return any(all(self.condition(item) for item in block) for block in blocks)

    def run_group(self, group):
        if not self.conditions_hold(group.get("conditions")):
            return False
        for item in group.get("actions") or []:
            self.action(item)
        return True

    def run(self, groups, ignore_unknown=True, parents=None, keep_activated=False):
        """Execute les groupes dans l'ordre ; rend ceux dont les conditions passent.

        ``parents`` (voir :func:`build_containers`) donne les conteneurs de
        chaque groupe : un groupe n'est execute que si tous sont actifs.
        """
        self.ignore_unknown = ignore_unknown
        ran = []
        for index, group in enumerate(groups):
            containers = parents[index] if parents else []
            if not all(self.world.group_active(c) for c in containers):
                continue
            self.current_container = containers[-1] if containers else None
            if self.run_group(group):
                ran.append(group)
        if not keep_activated:
            self.world.activated.clear()
        return ran


# --- semantique des identifiants (voir le docstring du module) -------------

def _condition_compare(interpreter, item):
    parameters = item.get("parameters") or []
    if len(parameters) < 2:
        return True
    left = interpreter.value(parameters[0].get("items"))
    right = interpreter.value(parameters[1].get("items"))
    test = COMPARISONS.get(parameters[1].get("comparison"))
    return True if test is None else bool(test(left, right))


def _condition_trigger(interpreter, item):
    parameters = item.get("parameters") or []
    name = interpreter.value(parameters[0].get("items")) if parameters else ""
    return interpreter.trigger == name


def _action_set_number(interpreter, item):
    name, value = Interpreter._pair(interpreter, item)
    if name is not None:
        interpreter.world.set_number(str(name), value)


def _action_add_number(interpreter, item):
    name, value = Interpreter._pair(interpreter, item)
    if name is not None:
        interpreter.world.add_number(str(name), value)


def _action_set_string(interpreter, item):
    name, value = Interpreter._pair(interpreter, item)
    if name is not None:
        interpreter.world.set_string(str(name), str(value))


def _action_trigger(interpreter, item):
    parameters = item.get("parameters") or []
    name = interpreter.value(parameters[0].get("items")) if parameters else ""
    interpreter.trigger = name
    interpreter.triggers.append(name)


def _group_id(item):
    """Identifiant du groupe vise par une condition/action de groupe."""
    for parameter in item.get("parameters") or []:
        if parameter.get("type") in ("group_pointer", "group"):
            return parameter.get("id")
    return None


def _negated(item):
    """Bit « Not » d'une condition (``other_flags`` & 1)."""
    return bool((item.get("other_flags") or 0) & 1)


def _condition_group_activated(interpreter, item):
    """``System -12`` : le conteneur vise est actif (inverse si « Not »)."""
    active = interpreter.world.group_active(_group_id(item))
    return active != _negated(item)


def _condition_on_group_activation(interpreter, item):
    """``System -23`` : le conteneur vient d'etre active."""
    group = interpreter.current_container
    return group is not None and group in interpreter.world.activated


def _action_activate_group(interpreter, item):
    interpreter.world.set_group(_group_id(item), True)


def _action_deactivate_group(interpreter, item):
    interpreter.world.set_group(_group_id(item), False)


# Condition sans parametre qui separe deux blocs OU dans un groupe.
OR_MARKER = ("System", -24)

CONDITIONS = {
    ("System", -1): lambda interpreter, item: True,
    ("System", -2): lambda interpreter, item: False,
    ("System", -3): _condition_compare,
    ("System", -7): lambda interpreter, item: True,       # NotAlways
    ("System", -9): lambda interpreter, item: True,       # Remark
    ("System", -10): lambda interpreter, item: True,      # NewGroup
    ("System", -11): lambda interpreter, item: True,      # GroupEnd
    ("System", -12): _condition_group_activated,
    ("System", -16): _condition_trigger,
    ("System", -23): _condition_on_group_activation,
    ("System", -24): lambda interpreter, item: True,      # OrFiltered
}

ACTIONS = {
    ("System", 0): lambda interpreter, item: None,        # Skip
    ("System", 6): _action_activate_group,
    ("System", 7): _action_deactivate_group,
    ("nvar.mfx", 80): _action_set_number,
    ("nvar.mfx", 81): _action_add_number,
    ("nvar.mfx", 88): _action_set_string,
    ("System", 14): _action_trigger,
}


# --- frame « game » -------------------------------------------------------

class GameLogic:
    """Les groupes de la frame « game » et leur execution."""

    def __init__(self, program, data=None):
        self.program = program
        self.data = data or {}
        self.groups = program.get("groups") or []
        self.parents, self.initial = build_containers(self.groups)
        self.tickover = self._container_id("Hour tickover")
        indexes = [i for i, group in enumerate(self.groups)
                   if self._is_routine(group) or
                   (self.tickover is not None and self.tickover in self.parents[i])]
        self.routine = [self.groups[i] for i in indexes]
        self.routine_parents = [self.parents[i] for i in indexes]

    def _container_id(self, name):
        """Identifiant du conteneur nomme ``name`` (premier trouve)."""
        for group in self.groups:
            for item in group.get("conditions") or []:
                if (item.get("object_type_name"), item.get("number")) != ("System", -10):
                    continue
                for parameter in item.get("parameters") or []:
                    if parameter.get("type") == "group" and parameter.get("name") == name:
                        return parameter["id"]
        return None

    @classmethod
    def load(cls, game_root, lang="fre", executable=None):
        root = Path(game_root)
        exe = exe_module.Executable.load(executable or (root / "TheEscapists_eur.exe"))
        objects = mmf2.object_bank(exe)
        extensions = {row["handle"]: row["name"]
                      for row in mmf2.extension_list(exe)}
        frame = next((frame for frame in mmf2.frame_list(exe)
                      if frame.name == FRAME), None)
        if frame is None or frame.events is None:
            raise ValueError("frame « %s » sans evenements" % FRAME)
        program = mmf2.parse_events(frame.events, objects, extensions)
        ini = gamedata.load_data(root, lang)
        data = {name: dict(ini.sections[name]) for name in ini.sections}
        return cls(program, data)

    # -- selection des groupes de routine ----------------------------------
    @staticmethod
    def _is_routine(group):
        """Groupe d'horaire : une comparaison sur ``T_hour`` (le temps du jeu).

        Ces groupes sont ceux qui changent la routine a une heure donnee ; les
        autres groupes qui touchent ``Lesson`` (demarrage, dialogue) ne font
        pas partie de l'horaire et ne sont pas executes ici.
        """
        for item in group.get("conditions") or []:
            if item.get("object_type_name") != "System" or item.get("number") != -3:
                continue
            for parameter in item.get("parameters") or []:
                for term in parameter.get("items") or []:
                    if term.get("type") == "string" and term.get("value") == "T_hour":
                        return True
        return False

    # -- execution ---------------------------------------------------------
    def routine_state(self, routine_set, hour, minute=0, ignore_unknown=True):
        """Etat du monde apres execution de la routine, a une heure donnee."""
        world = World()
        world.set_string("MapRoutine", routine_set)
        world.set_number("T_hour", hour)
        world.set_number("T_min", minute)
        world.set_number("T_day", 1)
        world.active = dict(self.initial)
        # Le groupe 679 (« OnGroupActivation » du chargement) active « Code »
        # au demarrage de la frame : la routine tourne dans ce contexte.
        code = self._container_id("Code")
        if code is not None:
            world.set_group(code, True)
        if self.tickover is not None:
            # Le tour d'horloge active « Hour tickover » (groupe 1795 : T_min
            # == 0 et MinTickover == 0) ; « OnGroupActivation » le voit au tour.
            world.set_group(self.tickover, True)
        interpreter = Interpreter(self.data, world)
        for tour in range(2):            # activer les jeux de routines, puis les executer
            interpreter.run(self.routine, ignore_unknown=ignore_unknown,
                            parents=self.routine_parents,
                            keep_activated=tour == 0)
        return world, interpreter

    def _snapshot(self, world):
        lesson = world.string("Lesson")
        return {
            "cr": world.string("CR"),
            "cr_num": world.number("CR_num"),
            "lesson": lesson,
            "key": self._lesson_key(lesson),
            "free": world.string("Free_Type"),
            "doors": {"cell": world.number("Doors_Cell_Locked"),
                      "outside": world.number("Doors_Outside_Locked")},
        }

    def _lesson_key(self, lesson):
        """Indice [Routines] du texte affiche (cle de la routine)."""
        for key, text in (self.data.get("Routines") or {}).items():
            if text == lesson:
                return int(key)
        return 0

    def schedule(self, routine_set="MinSec", step=15):
        """Periodes de la journee, executees depuis les groupes de la frame."""
        periods = []
        for minute in range(0, 1440, step):
            world, _ = self.routine_state(routine_set, minute // 60, minute % 60)
            snapshot = self._snapshot(world)
            if periods and periods[-1]["state"] == snapshot:
                continue
            periods.append({"from": minute, "state": snapshot})
        rows = []
        for index, period in enumerate(periods):
            end = periods[index + 1]["from"] if index + 1 < len(periods) else 1440
            row = {"from": period["from"], "to": end}
            row.update(period["state"])
            row["zone"] = zone_of(row)
            rows.append(row)
        return rows

    def ignored(self):
        """Identifiants non decodes presents dans les groupes d'horaire."""
        conditions = collections.Counter()
        actions = collections.Counter()
        for group in self.routine:
            for item in group.get("conditions") or []:
                key = (item.get("object_type_name"), item.get("number"))
                if key not in CONDITIONS:
                    conditions[key] += 1
            for item in group.get("actions") or []:
                key = (item.get("object_type_name"), item.get("number"))
                if key not in ACTIONS:
                    actions[key] += 1
        rows = [{"kind": "condition", "object": name, "number": number, "count": count,
                 "name": names.condition_name(name, number)}
                for (name, number), count in conditions.most_common()]
        rows += [{"kind": "action", "object": name, "number": number, "count": count,
                  "name": names.action_name(name, number)}
                 for (name, number), count in actions.most_common()]
        return rows

    def payload(self, routine_set="MinSec"):
        """Horaires d'un jeu de routines, et couverture de l'interpreteur."""
        return {
            "frame": FRAME,
            "routine_set": routine_set,
            "periods": self.schedule(routine_set),
            "routine_groups": len(self.routine),
            "ignored": self.ignored(),
            "coverage": self.coverage(),
        }

    def coverage(self):
        """Groupes entierement interpretables, et identifiants manquants."""
        unknown_conditions = collections.Counter()
        unknown_actions = collections.Counter()
        runnable = 0
        for group in self.groups:
            known = True
            for item in group.get("conditions") or []:
                key = (item.get("object_type_name"), item.get("number"))
                if key not in CONDITIONS:
                    unknown_conditions[key] += 1
                    known = False
            for item in group.get("actions") or []:
                key = (item.get("object_type_name"), item.get("number"))
                if key not in ACTIONS:
                    unknown_actions[key] += 1
                    known = False
            runnable += 1 if known else 0
        return {
            "groups": len(self.groups),
            "runnable": runnable,
            "routine_groups": len(self.routine),
            "unknown_conditions": len(unknown_conditions),
            "unknown_actions": len(unknown_actions),
        }


def zone_of(row):
    """Zone exigee par une periode de routine (nom de zone de la carte)."""
    if row.get("cr") in ZONE_OF:
        return ZONE_OF[row["cr"]]
    if row.get("free") == "Work":
        return "job"
    if row.get("key") == 1:
        return "YourCell"
    return None
