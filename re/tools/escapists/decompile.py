"""Decompilation lisible des groupes d'evenements d'une frame MMF2.

``mmf2.parse_events`` rend la structure binaire des groupes ; ce module en
fait du texte : conditions, actions, expressions, noms de groupes et
d'objets, dans l'ordre ou le runtime les execute.

Ce qui est decode est ecrit tel quel (``Var("T_hour") >= 8``,
``Guard : AlterableValue(3) = 1``, ``créer "Inmate 2" en (320, 288)``) ; ce
qui manque a la table est **signale** (``nvar.mfx : action 80``,
``?(0, 99)``) et jamais invente, comme dans :mod:`escapists.logic`.

    python -m escapists decompile --frame game --grep Guard
"""

import struct

from . import exe as exe_module, expressions, logic, mmf2, names


def group_names(groups):
    """``{identifiant: nom}`` des conteneurs declares par ``NewGroup``."""
    result = {}
    for group in groups:
        for item in group.get("conditions") or []:
            if (item.get("object_type_name"), item.get("number")) != ("System", -10):
                continue
            for parameter in item.get("parameters") or []:
                if parameter.get("type") == "group":
                    result[parameter["id"]] = parameter.get("name") or ""
    return result


def _own_container(group, containers):
    """Nom du conteneur que ce groupe ouvre (``NewGroup``), sinon ``""``."""
    for item in group.get("conditions") or []:
        if (item.get("object_type_name"), item.get("number")) != ("System", -10):
            continue
        for parameter in item.get("parameters") or []:
            if parameter.get("type") == "group":
                return containers.get(parameter["id"]) or ""
    return ""


def _number_text(value):
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


class Renderer:
    """Rend les conditions, actions et expressions d'une frame en texte."""

    def __init__(self, objects=None, containers=None):
        self.objects = objects or {}
        self.containers = containers or {}

    # -- expressions ------------------------------------------------------
    def expression(self, items):
        tokens = expressions.tokenize(items)
        text, _ = self._parse(tokens, 0, 0)
        return text

    def _parse(self, tokens, pos, minimum):
        left, pos = self._primary(tokens, pos)
        while pos < len(tokens) and tokens[pos][0] == "op":
            symbol, precedence = expressions.INFIX.get(tokens[pos][1], (None, -1))
            if precedence < minimum:
                break
            pos += 1
            right, pos = self._parse(tokens, pos, precedence + 1)
            left = "%s %s %s" % (left, symbol, right)
        return left, pos

    def _primary(self, tokens, pos):
        if pos >= len(tokens):
            return "", pos
        kind, payload = tokens[pos]
        if kind == "open":
            text, pos = self._parse(tokens, pos + 1, 0)
            if pos < len(tokens) and tokens[pos][0] == "close":
                pos += 1
            return "(" + text + ")", pos
        if kind == "term":
            item, arguments = payload
            return self._term(item, arguments), pos + 1
        return "", pos + 1

    def _term(self, item, arguments):
        kind = item.get("type")
        if kind == "long":
            return str(item.get("value"))
        if kind == "double":
            return _number_text(item.get("value"))
        if kind == "string":
            return '"%s"' % item.get("value")
        values = [self._parse(argument, 0, 0)[0] for argument in arguments]
        payload = bytes.fromhex(item.get("data") or "")
        if kind == "object":
            return self._object_term(item, values, payload)
        if kind == "raw":
            return self._system_term(item, values, payload)
        return "?"

    def _object_term(self, item, values, payload):
        name = item.get("object_name") or ""
        number = item.get("number")
        if name == "Named variable object":
            variable = values[0] if values else '""'
            if number in (81, 89):
                return "VarStr(%s)" % variable
            return "Var(%s)" % variable
        if name in ("INI_DATA", "INI_SPEECH"):
            return "%s(%s)" % (name, ", ".join(values))
        label = name or "objet %s" % item.get("object_type")
        function = (expressions.object_expression(number)
                    or expressions.internal(item.get("object_type"), number)
                    or "expression %s" % number)
        if len(payload) >= 2:
            index = struct.unpack_from("<h", payload, 0)[0]
            return "%s.%s(%d)" % (label, function, index)
        return "%s.%s" % (label, function)

    def _system_term(self, item, values, payload):
        number = item.get("number")
        name = expressions.system(number)
        if name is None:
            return "?(System %s)" % number
        if number in (24, 49, 50) and len(payload) >= 6:
            return "%s(%d)" % (name, struct.unpack_from("<h", payload, 4)[0])
        if values:
            return "%s(%s)" % (name, ", ".join(values))
        return name

    # -- parametres -------------------------------------------------------
    def parameters(self, parameters):
        return [self.parameter(parameter) for parameter in parameters or []]

    def parameter(self, parameter):
        kind = parameter.get("type")
        if kind == "expression":
            return self.expression(parameter.get("items"))
        if kind == "string":
            return '"%s"' % parameter.get("value")
        if kind in ("short", "int", "value"):
            return str(parameter.get("value"))
        if kind == "object_reference":
            return self.object_label(parameter)
        if kind == "create":
            return "%s en (%s, %s)" % (self.object_label(parameter),
                                       parameter.get("x"), parameter.get("y"))
        if kind == "position":
            return "(%s, %s) couche %s" % (parameter.get("x"),
                                           parameter.get("y"),
                                           parameter.get("layer"))
        if kind == "group":
            return '"%s"' % (parameter.get("name") or parameter.get("id"))
        if kind == "group_pointer":
            return '"%s"' % self.containers.get(parameter.get("id"),
                                                "#%s" % parameter.get("id"))
        if kind == "sample":
            return '"%s"' % parameter.get("name")
        if kind == "zone":
            return "(%s, %s)-(%s, %s)" % (parameter.get("x1"), parameter.get("y1"),
                                          parameter.get("x2"), parameter.get("y2"))
        if kind == "colour":
            return "rgb(%s)" % ", ".join(str(value) for value in parameter.get("value") or [])
        if kind == "every":
            return "toutes les %s ms" % parameter.get("delay")
        if kind == "time":
            return "timer %s" % parameter.get("timer")
        if kind == "click":
            return "clic bouton %s" % parameter.get("button")
        if kind == "key":
            return "touche %s" % parameter.get("value")
        return "code %s" % parameter.get("code")

    def object_label(self, item):
        name = item.get("object_name")
        if name:
            return '"%s"' % name
        return "objet %s" % item.get("object_info")

    def label(self, item):
        return item.get("object_name") or item.get("object_type_name")

    # -- conditions -------------------------------------------------------
    def condition(self, item):
        key = (item.get("object_type_name"), item.get("number"))
        handler = CONDITIONS.get(key)
        if handler is not None:
            return handler(self, item)
        return self.generic(item, names.condition_name(*key))

    def action(self, item):
        key = (item.get("object_type_name"), item.get("number"))
        handler = ACTIONS.get(key)
        if handler is not None:
            return handler(self, item)
        return self.generic(item, names.action_name(*key))

    def generic(self, item, name):
        """Forme commune : ``objet : Nom(parametres)``."""
        label = item.get("object_name") or item.get("object_type_name")
        title = name or "%s %s" % (item.get("object_type_name"), item.get("number"))
        parameters = self.parameters(item.get("parameters"))
        if parameters:
            return "%s : %s(%s)" % (label, title, ", ".join(parameters))
        return "%s : %s" % (label, title)

    def compare(self, left, parameter):
        """Comparaison portee par le dernier parametre d'expression."""
        symbol = parameter.get("comparison") or "=="
        return "%s %s %s" % (left, symbol, self.expression(parameter.get("items")))

    @staticmethod
    def parameters_of(item):
        return item.get("parameters") or []


# --- conditions -----------------------------------------------------------

def _compare_system(renderer, item):
    parameters = Renderer.parameters_of(item)
    if len(parameters) < 2:
        return renderer.generic(item, "Compare")
    left = renderer.expression(parameters[0].get("items"))
    return renderer.compare(left, parameters[1])


def _compare_value(renderer, item, title="AlterableValue"):
    parameters = Renderer.parameters_of(item)
    if len(parameters) < 2:
        return renderer.generic(item, title)
    index = parameters[0].get("value")
    return renderer.compare("%s(%s)" % (title, index), parameters[1])


def _compare_alterable(renderer, item):
    return _compare_value(renderer, item)


def _compare_alterable_string(renderer, item):
    return _compare_value(renderer, item, "AlterableString")


def _compare_x(renderer, item):
    parameters = Renderer.parameters_of(item)
    if not parameters:
        return renderer.generic(item, "CompareX")
    return renderer.compare("X", parameters[0])


def _compare_y(renderer, item):
    parameters = Renderer.parameters_of(item)
    if not parameters:
        return renderer.generic(item, "CompareY")
    return renderer.compare("Y", parameters[0])


def _compare_speed(renderer, item):
    parameters = Renderer.parameters_of(item)
    if not parameters:
        return renderer.generic(item, "CompareSpeed")
    return renderer.compare("vitesse", parameters[0])


def _compare_count(renderer, item):
    parameters = Renderer.parameters_of(item)
    if not parameters:
        return renderer.generic(item, "NumberOfObjects")
    return renderer.compare("nombre d'objets", parameters[0])


def _flag(renderer, item, state):
    parameters = Renderer.parameters_of(item)
    flag = renderer.expression(parameters[0].get("items")) if parameters else "?"
    return "%s : drapeau %s %s" % (renderer.label(item), flag, state)


def _visible(renderer, item, state):
    return "%s : %s" % (renderer.label(item), state)


def _on_loop(renderer, item):
    parameters = Renderer.parameters_of(item)
    name = renderer.expression(parameters[0].get("items")) if parameters else '""'
    return "boucle %s" % name


def _every(renderer, item):
    parameters = Renderer.parameters_of(item)
    delay = parameters[0].get("delay") if parameters else "?"
    return "toutes les %s ms" % delay


def _group_activated(renderer, item):
    parameters = Renderer.parameters_of(item)
    group = renderer.containers.get(parameters[0].get("id"), "?") if parameters else "?"
    negated = bool((item.get("other_flags") or 0) & 1)
    return "groupe \"%s\" %sactivé" % (group, "non " if negated else "")


def _on_group_activation(renderer, item):
    return "a l'activation d'un groupe"


def _overlaps(renderer, item):
    parameters = Renderer.parameters_of(item)
    target = renderer.object_label(parameters[0]) if parameters else "?"
    return "%s : chevauche %s" % (renderer.label(item), target)


def _compare_global(renderer, item):
    parameters = Renderer.parameters_of(item)
    if len(parameters) < 2:
        return renderer.generic(item, "CompareGlobalValue")
    return renderer.compare("GlobalValue(%s)" % parameters[0].get("value"),
                            parameters[1])


def _compare_global_string(renderer, item):
    parameters = Renderer.parameters_of(item)
    if len(parameters) < 2:
        return renderer.generic(item, "CompareGlobalString")
    return renderer.compare("GlobalString(%s)" % parameters[0].get("value"),
                            parameters[1])


def _animation(renderer, item, state):
    parameters = Renderer.parameters_of(item)
    animation = renderer.expression(parameters[0].get("items")) if parameters else "?"
    return "%s : animation %s %s" % (renderer.label(item), animation, state)


# --- actions --------------------------------------------------------------

def _set_variable(renderer, item, operator="="):
    parameters = Renderer.parameters_of(item)
    if len(parameters) < 2:
        return renderer.generic(item, "variable")
    name = renderer.expression(parameters[0].get("items"))
    value = renderer.expression(parameters[1].get("items"))
    return "Var(%s) %s %s" % (name, operator, value)


def _set_variable_text(renderer, item):
    parameters = Renderer.parameters_of(item)
    if len(parameters) < 2:
        return renderer.generic(item, "variable")
    name = renderer.expression(parameters[0].get("items"))
    value = renderer.expression(parameters[1].get("items"))
    return "VarStr(%s) = %s" % (name, value)


def _set_alterable(renderer, item, operator="="):
    parameters = Renderer.parameters_of(item)
    if len(parameters) < 2:
        return renderer.generic(item, "SetAlterableValue")
    index = parameters[0].get("value")
    value = renderer.expression(parameters[1].get("items"))
    return "%s : AlterableValue(%s) %s %s" % (renderer.label(item), index,
                                              operator, value)


def _set_alterable_string(renderer, item):
    parameters = Renderer.parameters_of(item)
    if len(parameters) < 2:
        return renderer.generic(item, "SetAlterableString")
    index = parameters[0].get("value")
    value = renderer.expression(parameters[1].get("items"))
    return "%s : AlterableString(%s) = %s" % (renderer.label(item), index, value)


def _spread(renderer, item):
    parameters = Renderer.parameters_of(item)
    if len(parameters) < 2:
        return renderer.generic(item, "SpreadValue")
    index = parameters[0].get("value")
    value = renderer.expression(parameters[1].get("items"))
    return "%s : spread AlterableValue(%s) = %s" % (renderer.label(item),
                                                    index, value)


def _set_x(renderer, item):
    parameters = Renderer.parameters_of(item)
    value = renderer.expression(parameters[0].get("items")) if parameters else "?"
    return "%s : X = %s" % (renderer.label(item), value)


def _set_y(renderer, item):
    parameters = Renderer.parameters_of(item)
    value = renderer.expression(parameters[0].get("items")) if parameters else "?"
    return "%s : Y = %s" % (renderer.label(item), value)


def _set_position(renderer, item):
    parameters = Renderer.parameters_of(item)
    if not parameters:
        return renderer.generic(item, "SetPosition")
    parameter = parameters[0]
    return "%s : position (%s, %s)" % (renderer.label(item),
                                       parameter.get("x"), parameter.get("y"))


def _destroy(renderer, item):
    return "%s : détruire" % renderer.label(item)


def _set_flag(renderer, item, state):
    parameters = Renderer.parameters_of(item)
    flag = renderer.expression(parameters[0].get("items")) if parameters else "?"
    return "%s : drapeau %s %s" % (renderer.label(item), flag, state)


def _create(renderer, item):
    parameters = Renderer.parameters_of(item)
    if not parameters:
        return renderer.generic(item, "CreateObject")
    parameter = parameters[0]
    return "créer %s en (%s, %s)" % (renderer.object_label(parameter),
                                     parameter.get("x"), parameter.get("y"))


def _activate(renderer, item):
    parameters = Renderer.parameters_of(item)
    group = renderer.containers.get(parameters[0].get("id"), "?") if parameters else "?"
    return "activer groupe \"%s\"" % group


def _deactivate(renderer, item):
    parameters = Renderer.parameters_of(item)
    group = renderer.containers.get(parameters[0].get("id"), "?") if parameters else "?"
    return "désactiver groupe \"%s\"" % group


def _start_loop(renderer, item):
    parameters = Renderer.parameters_of(item)
    name = renderer.expression(parameters[0].get("items")) if parameters else '""'
    return "démarrer boucle %s" % name


def _set_global_string(renderer, item):
    parameters = Renderer.parameters_of(item)
    if len(parameters) < 2:
        return renderer.generic(item, "SetGlobalString")
    return "GlobalString(%s) = %s" % (parameters[0].get("value"),
                                      renderer.expression(parameters[1].get("items")))


def _set_global_value(renderer, item):
    parameters = Renderer.parameters_of(item)
    if len(parameters) < 2:
        return renderer.generic(item, "SetGlobalValue")
    return "GlobalValue(%s) = %s" % (parameters[0].get("value"),
                                     renderer.expression(parameters[1].get("items")))


def _set_text(renderer, item):
    parameters = Renderer.parameters_of(item)
    if not parameters:
        return renderer.generic(item, "SetString")
    return "%s : texte = %s" % (renderer.label(item),
                                renderer.expression(parameters[0].get("items")))


def _play_sample(renderer, item):
    parameters = Renderer.parameters_of(item)
    name = parameters[0].get("name") if parameters else "?"
    return "jouer le son \"%s\"" % name


CONDITIONS = {
    ("System", -3): _compare_system,
    ("System", -16): _on_loop,
    ("System", -12): _group_activated,
    ("System", -23): _on_group_activation,
    ("System", -10): lambda renderer, item: "début du groupe",
    ("System", -11): lambda renderer, item: "fin du groupe",
    ("System", -24): lambda renderer, item: "OU",
    ("Active", -42): _compare_alterable,
    ("Active", -27): _compare_alterable,
    ("Active", -36): _compare_alterable_string,
    ("Active", -17): _compare_x,
    ("Active", -16): _compare_y,
    ("Active", -15): _compare_speed,
    ("Active", -32): _compare_count,
    ("Active", -24): lambda renderer, item: _flag(renderer, item, "éteint"),
    ("Active", -25): lambda renderer, item: _flag(renderer, item, "allumé"),
    ("Active", -28): lambda renderer, item: _visible(renderer, item, "invisible"),
    ("Active", -29): lambda renderer, item: _visible(renderer, item, "visible"),
    ("Active", -3): lambda renderer, item: _animation(renderer, item, "joue"),
    ("Active", -4): _overlaps,
    ("System", -20): _compare_global_string,
    ("Timer", -4): _every,
}

for _number in (-8, -28, -29, -30, -31, -32, -33, -34, -35, -36, -37, -38, -39):
    CONDITIONS[("System", _number)] = _compare_global

ACTIONS = {
    ("nvar.mfx", 80): _set_variable,
    ("nvar.mfx", 81): lambda renderer, item: _set_variable(renderer, item, "+="),
    ("nvar.mfx", 88): _set_variable_text,
    ("Active", 31): _set_alterable,
    ("Active", 32): lambda renderer, item: _set_alterable(renderer, item, "+="),
    ("Active", 33): lambda renderer, item: _set_alterable(renderer, item, "-="),
    ("Active", 34): _spread,
    ("Active", 49): _set_alterable_string,
    ("Active", 2): _set_x,
    ("Active", 3): _set_y,
    ("Active", 1): _set_position,
    ("Active", 24): _destroy,
    ("Active", 35): lambda renderer, item: _set_flag(renderer, item, "allumé"),
    ("Active", 36): lambda renderer, item: _set_flag(renderer, item, "éteint"),
    ("Create", 0): _create,
    ("System", 6): _activate,
    ("System", 7): _deactivate,
    ("System", 14): _start_loop,
    ("System", 19): _set_global_string,
    ("System", 3): _set_global_value,
    ("System", 5): _set_global_value,
    ("Text", 88): _set_text,
    ("Speaker", 11): _play_sample,
    ("Speaker", 0): _play_sample,
}


def decompile(program, objects=None):
    """Groupes d'une frame rendus en texte, avec leur conteneur."""
    groups = program.get("groups") or []
    parents, _ = logic.build_containers(groups)
    containers = group_names(groups)
    renderer = Renderer(objects, containers)
    rows = []
    for index, group in enumerate(groups):
        # ``parents`` contient deja le conteneur que ce groupe ouvre : il est
        # empile avant que le groupe ne soit enregistre.
        stack = [containers.get(container) or "#%s" % container
                 for container in parents[index]]
        own = _own_container(group, containers)
        conditions = [renderer.condition(item)
                      for item in group.get("conditions") or []]
        actions = [renderer.action(item) for item in group.get("actions") or []]
        rows.append({
            "index": index,
            "line": group.get("line"),
            "container": " > ".join(stack),
            "name": own or (stack[-1] if stack else ""),
            "conditions": conditions,
            "actions": actions,
            "text": "\n".join(conditions + actions),
        })
    return rows


def search(rows, query):
    """Groupes dont le texte, le nom ou le conteneur contient ``query``."""
    wanted = (query or "").strip().lower()
    if not wanted:
        return rows
    return [row for row in rows if wanted in row["text"].lower()
            or wanted in row["container"].lower()]


def load(game_root, frame="game", executable=None, lang="fre"):
    """Groupes decompiles d'une frame, lus dans l'executable du jeu."""
    from pathlib import Path

    root = Path(game_root)
    path = Path(executable) if executable else root / "TheEscapists_eur.exe"
    if not path.is_absolute() and not path.exists():
        path = root / path
    exe = exe_module.Executable.load(path)
    objects = mmf2.object_bank(exe)
    extensions = {row["handle"]: row["name"] for row in mmf2.extension_list(exe)}
    found = None
    for item in mmf2.frame_list(exe):
        if item.name == frame or str(item.index) == str(frame):
            found = item
            break
    if found is None or found.events is None:
        raise ValueError("frame « %s » sans evenements" % frame)
    program = mmf2.parse_events(found.events, objects, extensions)
    return decompile(program, objects)
