"""Langage d'expressions du runtime MMF2 (termes, operateurs, fonctions).

``mmf2.parse_events`` decoupe une expression en une suite de termes sans leur
donner de sens. Ce module porte la table qui les nomme, reprise du projet
AnacondaDecompiler (``mmfparser/data/chunkloaders/expressions/names.py``,
Copyright (c) Mathias Kaerlev 2012, GPL-3) — la meme source que
:mod:`escapists.names` pour les conditions et actions.

Une expression est une suite **infixe** de termes et d'operateurs :

* un terme ``(type, numero)`` porte une valeur : entier ``(0, 0)``, chaine
  ``(0, 3)``, flottant ``(0, 23)``, expression systeme ``(-1, n)``, ou
  expression d'objet ``(>= 2, n)`` ;
* un terme qui prend des arguments est suivi de ses arguments, separes par
  ``Virgule`` ``(-1, -3)`` et termines par ``EndParenthesis`` ``(-1, -2)`` —
  c'est ainsi que ``NamedVariable("T_hour")`` ou ``INI_DATA("Routines", "2")``
  sont ecrits ;
* ``Parenthesis`` ``(-1, -1)`` ouvre un groupement explicite ;
* les operateurs sont ``(0, n)`` : ``Plus`` 2, ``Minus`` 4, ``Multiply`` 6,
  ``Divide`` 8, ``Modulus`` 10, ``Power`` 12, ``AND`` 14, ``OR`` 16, ``XOR`` 18.

Exemple verifie sur la frame « game » : ``261 Plus 1`` pour l'action
``nvar.mfx 80`` qui ecrit ``ITEM_COUNT``, et ``GlobalString(6)`` pour le
numero d'atlas de tuiles passe a ``kcpica.mfx 80``.
"""

# Operateurs d'expression (type d'objet 0).
OPERATORS = {
    0: "End", 2: "Plus", 4: "Minus", 6: "Multiply", 8: "Divide",
    10: "Modulus", 12: "Power", 14: "AND", 16: "OR", 18: "XOR",
}

# Operateurs infixes : symbole et priorite (plus grand = plus fort).
INFIX = {
    12: ("^", 5),
    6: ("*", 4), 8: ("/", 4), 10: ("%", 4),
    2: ("+", 3), 4: ("-", 3),
    14: ("and", 2), 16: ("or", 2), 18: ("xor", 2),
}

# Termes de ponctuation du type d'objet -1 (System).
PARENTHESIS = -1
END_PARENTHESIS = -2
VIRGULE = -3

# Expressions du System (type d'objet -1).
SYSTEM_EXPRESSIONS = {
    0: "Long", 1: "Random", 2: "GlobalValueExpression", 3: "String",
    4: "ToString", 5: "ToNumber", 6: "ApplicationDrive",
    7: "ApplicationDirectory", 8: "ApplicationPath", 9: "ApplicationFilename",
    10: "Sin", 11: "Cos", 12: "Tan", 13: "SquareRoot", 14: "Log", 15: "Ln",
    16: "Hex", 17: "Bin", 18: "Exp", 19: "LeftString", 20: "RightString",
    21: "MidString", 22: "StringLength", 23: "Double", 24: "GlobalValue",
    28: "ToInt", 29: "Abs", 30: "Ceil", 31: "Floor", 32: "Acos", 33: "Asin",
    34: "Atan", 35: "Not", 36: "DroppedFileCount", 37: "DroppedFilename",
    38: "GetCommandLine", 39: "GetCommandItem", 40: "Min", 41: "Max",
    42: "GetRGB", 43: "GetRed", 44: "GetGreen", 45: "GetBlue",
    46: "LoopIndex", 47: "NewLine", 48: "Round", 49: "GlobalStringExpression",
    50: "GlobalString", 51: "LowerString", 52: "UpperString", 53: "Find",
    54: "ReverseFind", 55: "GetClipboard", 56: "TemporaryPath",
    57: "TemporaryBinaryFilePath", 58: "FloatToString", 59: "Atan2",
    60: "Zero", 61: "Empty", 62: "DistanceBetween", 63: "AngleBetween",
    64: "ClampValue", 65: "RandomRange",
    PARENTHESIS: "Parenthesis", VIRGULE: "Virgule",
    END_PARENTHESIS: "EndParenthesis",
}

# Expressions d'un objet (extension Active et objets internes).
OBJECT_EXPRESSIONS = {
    1: "YPosition", 2: "AnimationFrame", 3: "Speed", 4: "GetAcceleration",
    5: "GetDeceleration", 6: "GetDirection", 7: "ObjectLeft",
    8: "ObjectRight", 9: "ObjectTop", 10: "ObjectBottom", 11: "XPosition",
    12: "FixedValue", 13: "GetFlag", 14: "AnimationNumber", 15: "ObjectCount",
    16: "AlterableValue", 17: "SemiTransparency", 18: "MovementNumber",
    19: "AlterableString", 20: "FontName", 21: "FontSize", 22: "FontColor",
    23: "ObjectLayer", 24: "GetGravity", 25: "ActionX", 26: "ActionY",
    27: "AlphaCoefficient", 28: "RGBCoefficient", 29: "EffectParameter",
    30: "AlterableValueIndex", 31: "AlterableStringIndex",
    32: "ObjectDistanceBetween", 33: "ObjectAngleBetween",
    34: "ObjectLoopIndex", 35: "RigidbodyFriction", 36: "RigidbodyRestitution",
    37: "RigidbodyDensity", 38: "RigidbodyVelocity", 39: "RigidbodyAngle",
    40: "GetWidth", 41: "GetHeight",
}

# Expressions propres a un objet interne (type d'objet MMF2 -> numero -> nom).
INTERNAL_EXPRESSIONS = {
    2: {80: "GetColorAt", 81: "GetXScale", 82: "GetYScale", 83: "GetAngle"},
    3: {80: "CurrentParagraphIndex", 81: "CurrentText", 82: "GetParagraph",
        83: "TextAsNumber", 84: "ParagraphCount"},
    7: {80: "CounterValue", 81: "CounterMinimumValue", 82: "CounterMaximumValue",
        83: "CounterColor1", 84: "CounterColor2"},
    9: {80: "SubApplicationFrameNumber", 81: "SubApplicationGlobalValue",
        82: "SubApplicationGlobalString"},
    -2: {0: "GetMainVolume", 1: "GetSampleVolume", 2: "GetChannelVolume",
         3: "GetMainPan", 4: "GetSamplePan", 5: "GetChannelPan",
         6: "GetSamplePosition", 7: "GetChannelPosition",
         8: "GetSampleDuration", 9: "GetChannelDuration",
         10: "GetSampleFrequency", 11: "GetChannelFrequency"},
    -7: {0: "PlayerScore", 1: "PlayerLives", 2: "PlayerInputDevice",
         3: "PlayerKeyName", 4: "PlayerName"},
    -6: {0: "XMouse", 1: "YMouse", 2: "MouseWheelValue"},
    -5: {0: "TotalObjectCount"},
    -4: {0: "TimerValue", 1: "TimerHundreds", 2: "TimerSeconds",
         3: "TimerHours", 4: "TimerMinutes", 5: "TimerEventIndex"},
    -3: {0: "CurrentFrameOld", 1: "PlayerCount", 2: "XLeftFrame",
         3: "XRightFrame", 4: "YTopFrame", 5: "YBottomFrame", 6: "FrameWidth",
         7: "FrameHeight", 8: "CurrentFrame", 9: "GetCollisionMask",
         10: "FrameRate", 11: "GetVirtualWidth", 12: "GetVirtualHeight",
         13: "FrameBackgroundColor", 14: "DisplayMode",
         15: "PixelShaderVersion", 16: "FrameAlphaCoefficient",
         17: "FrameRGBCoefficient", 18: "FrameEffectParameter"},
}

# Types d'objets MMF2 (memes constantes que ``mmf2.OBJECT_TYPES``) : sert a
# retrouver le numero de type depuis le nom rendu par ``mmf2.type_name``.
TYPE_NUMBERS = {
    "System": -1, "Speaker": -2, "Game": -3, "Timer": -4, "Create": -5,
    "Keyboard": -6, "Player": -7, "Active": 2, "Text": 3, "Question": 4,
    "Counter": 7, "Rtf": 8, "SubApplication": 9,
}

# Codes de parametres (``mmfparser/data/chunkloaders/parameters/names.py``).
PARAMETERS = {
    1: "OBJECT", 2: "TIME", 3: "SHORT", 4: "SHORT", 5: "INT", 6: "SAMPLE",
    7: "SAMPLE", 9: "CREATE", 10: "SHORT", 11: "SHORT", 12: "SHORT",
    13: "Every", 14: "KEY", 15: "EXPRESSION", 16: "POSITION",
    17: "JOYDIRECTION", 18: "SHOOT", 19: "ZONE", 21: "SYSCREATE",
    22: "EXPRESSION", 23: "COMPARISON", 24: "COLOUR", 25: "BUFFER4",
    26: "FRAME", 27: "SAMLOOP", 28: "MUSLOOP", 29: "NEWDIRECTION",
    31: "TEXTNUMBER", 32: "Click", 33: "PROGRAM", 34: "OLDPARAM_VARGLO",
    35: "CNDSAMPLE", 36: "CNDMUSIC", 37: "REMARK", 38: "GROUP",
    39: "GROUPOINTER", 40: "FILENAME", 41: "STRING", 42: "CMPTIME",
    43: "PASTE", 44: "VMKEY", 45: "EXPSTRING", 46: "CMPSTRING",
    47: "INKEFFECT", 48: "MENU", 49: "GlobalValue", 50: "AlterableValue",
    51: "FLAG", 52: "VARGLOBAL_EXP", 53: "AlterableValueExpression",
    54: "FLAG_EXP", 55: "EXTENSION", 56: "8DIRECTIONS", 57: "MVT",
    58: "GlobalString", 59: "STRINGGLOBAL_EXP", 60: "PROGRAM2",
    61: "ALTSTRING", 62: "ALTSTRING_EXP", 63: "FILENAME", 64: "FASTLOOPNAME",
    65: "CHAR_ENCODING_INPUT", 66: "CHAR_ENCODING_OUTPUT",
}

# Termes qui portent leur valeur dans leur charge utile (pas d'arguments).
INLINE_TERMS = {0, 3, 23, 24, 49, 50, 60, 61}


def operator(number):
    """Nom d'un operateur d'expression ``(0, numero)``."""
    return OPERATORS.get(number)


def system(number):
    """Nom d'une expression systeme ``(-1, numero)``."""
    return SYSTEM_EXPRESSIONS.get(number)


def object_expression(number):
    """Nom d'une expression d'objet (``AlterableValue``, ``XPosition``...)."""
    return OBJECT_EXPRESSIONS.get(number)


def internal(object_type, number):
    """Nom d'une expression propre a un objet interne (Timer, Game...)."""
    return INTERNAL_EXPRESSIONS.get(object_type, {}).get(number)


def expression_name(object_type_name, number):
    """Nom d'une expression d'apres le nom de type et son numero."""
    kind = TYPE_NUMBERS.get(object_type_name)
    if kind is None:
        return object_expression(number)
    name = internal(kind, number)
    if name is None and kind == 2:
        name = object_expression(number)
    return name


def parameter_name(code):
    """Nom d'un code de parametre d'evenement."""
    return PARAMETERS.get(code)


# --- lecture d'une expression ---------------------------------------------

PUNCTUATION = {
    PARENTHESIS: "open",
    END_PARENTHESIS: "close",
    VIRGULE: "comma",
}


def punctuation(item):
    """Ponctuation portee par un terme (``open``, ``close``, ``comma``)."""
    if item.get("type") != "raw" or item.get("data"):
        return None
    if item.get("object_type") != -1:
        return None
    return PUNCTUATION.get(item.get("number"))


def is_operator(item):
    """Operateur infixe ``(0, 2)`` (``Plus``), ``(0, 4)`` (``Minus``)..."""
    return (item.get("type") == "raw" and item.get("object_type") == 0
            and item.get("number") in INFIX and not item.get("data"))


def tokenize(items):
    """Decoupe une expression en jetons ``(genre, charge)``.

    Genres : ``("op", numero)``, ``("open", None)``, ``("close", None)``,
    ``("comma", None)`` et ``("term", (terme, arguments))`` ou les arguments
    sont eux-memes des listes de jetons.

    Un terme prend des arguments quand il n'a pas de charge utile et qu'il est
    suivi d'une valeur (``NamedVariable("T_hour")``, ``INI_DATA("Routines",
    "2")``, ``LoopIndex("load_x")``) ; ``XPosition``, ``GlobalString(6)`` ou
    ``261`` portent leur valeur et sont suivis d'un operateur. Les listes
    d'arguments s'imbriquent : l'``EndParenthesis`` d'un terme ferme ce terme,
    pas celui qui le contient.
    """
    tokens, _, _ = _sequence(list(items or []), 0, frozenset())
    return tokens


def _sequence(items, pos, stop):
    """Jetons jusqu'a une ponctuation de ``stop`` ; rend aussi laquelle."""
    tokens = []
    depth = 0
    while pos < len(items):
        item = items[pos]
        mark = punctuation(item)
        if mark is not None:
            if mark == "open":
                depth += 1
            elif mark == "close":
                if depth == 0 and "close" in stop:
                    return tokens, pos + 1, "close"
                depth -= 1
            elif mark == "comma" and depth == 0 and "comma" in stop:
                return tokens, pos + 1, "comma"
            tokens.append((mark, None))
            pos += 1
            continue
        if is_operator(item):
            tokens.append(("op", item["number"]))
            pos += 1
            continue
        if _starts_arguments(items, pos):
            arguments = []
            pos += 1
            while pos < len(items):
                argument, pos, end = _sequence(items, pos, frozenset(("comma", "close")))
                if argument:
                    arguments.append(argument)
                if end != "comma":
                    break
            tokens.append(("term", (item, arguments)))
            continue
        tokens.append(("term", (item, [])))
        pos += 1
    return tokens, pos, None


def _starts_arguments(items, pos):
    if pos + 1 >= len(items) or items[pos].get("data"):
        return False
    following = items[pos + 1]
    return not (punctuation(following) or is_operator(following))
