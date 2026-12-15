"""Noms des conditions et actions natives MMF2 (table du lecteur Anaconda).

Source : ``mmfparser/data/chunkloaders/{conditions,actions}/names.py`` du projet
AnacondaDecompiler (gfktrin), Copyright (c) Mathias Kaerlev 2012, GPL-3.

Les numeros sont ceux du runtime : ``SYSTEM_*`` est indexe par le type d'objet
(``-1`` System, ``2`` Active, ``-7`` Player...), ``EXTENSION_*`` par le numero
d'action ou de condition d'un objet Active (mouvements, animations, variables).

Ce module ne fait que **nommer** : il n'ajoute aucune semantique d'execution.
Un nom absent de la table reste « inconnu » dans ``logic.coverage()``.
"""

SYSTEM_CONDITIONS = {
    2: {-81: "ObjectClicked"},
    4: {-83: "AnswerMatches", -82: "AnswerFalse", -81: "AnswerTrue"},
    7: {-81: "CompareCounter"},
    9: {-84: "SubApplicationPaused", -83: "SubApplicationVisible",
        -82: "SubApplicationFinished", -81: "SubApplicationFrameChanged"},
    -2: {-1: "SampleNotPlaying", -9: "ChannelPaused", -8: "ChannelNotPlaying",
         -7: "MusicPaused", -6: "SamplePaused", -5: "MusicFinished",
         -4: "NoMusicPlaying", -3: "NoSamplesPlaying", -2: "SpecificMusicNotPlaying"},
    -7: {-1: "PLAYERPLAYING", -6: "PlayerKeyDown", -5: "PlayerDied",
         -4: "PlayerKeyPressed", -3: "NumberOfLives", -2: "CompareScore"},
    -6: {-2: "KeyDown", -12: "MouseWheelDown", -11: "MouseWheelUp",
         -10: "MouseVisible", -9: "AnyKeyPressed", -8: "WhileMousePressed",
         -7: "ObjectClicked", -6: "MouseClickedInZone", -5: "MouseClicked",
         -4: "MouseOnObject", -3: "MouseInZone", -1: "KeyPressed"},
    -5: {-2: "AllObjectsInZone", -23: "PickObjectsInLine", -22: "PickFlagOff",
         -21: "PickFlagOn", -20: "PickAlterableValue", -19: "PickFromFixed",
         -18: "PickObjectsInZone", -17: "PickRandomObject",
         -16: "PickRandomObjectInZone", -15: "CompareObjectCount",
         -14: "AllObjectsInZone", -13: "NoAllObjectsInZone", -12: "PickFlagOff",
         -11: "PickFlagOn", -8: "PickAlterableValue", -7: "PickFromFixed",
         -6: "PickObjectsInZone", -5: "PickRandomObject",
         -4: "PickRandomObjectInZoneOld", -3: "CompareObjectCount",
         -1: "NoAllObjectsInZone"},
    -4: {-8: "Every", -7: "TimerEquals", -6: "OnTimerEvent", -5: "CompareAwayTime",
         -4: "Every", -3: "TimerEquals", -2: "TimerLess", -1: "TimerGreater"},
    -3: {-1: "StartOfFrame", -10: "FrameSaved", -9: "FrameLoaded",
         -8: "ApplicationResumed", -7: "VsyncEnabled", -6: "IsLadder",
         -5: "IsObstacle", -4: "EndOfApplication", -3: "LEVEL", -2: "EndOfFrame"},
    -1: {-1: "Always", -2: "Never", -3: "Compare", -4: "RestrictFor", -5: "Repeat",
         -6: "Once", -7: "NotAlways", -8: "CompareGlobalValue", -9: "Remark",
         -10: "NewGroup", -11: "GroupEnd", -12: "GroupActivated", -13: "RECORDKEY",
         -14: "MenuSelected", -15: "FilesDropped", -16: "OnLoop", -17: "MenuChecked",
         -18: "MenuEnabled", -19: "MenuVisible", -20: "CompareGlobalString",
         -21: "CloseSelected", -22: "ClipboardDataAvailable",
         -23: "OnGroupActivation", -24: "OrFiltered", -25: "OrLogical",
         -26: "Chance", -27: "ElseIf", -28: "CompareGlobalValueIntEqual",
         -29: "CompareGlobalValueIntNotEqual", -30: "CompareGlobalValueIntLessEqual",
         -31: "CompareGlobalValueIntLess", -32: "CompareGlobalValueIntGreaterEqual",
         -33: "CompareGlobalValueIntGreater", -34: "CompareGlobalValueDoubleEqual",
         -35: "CompareGlobalValueDoubleNotEqual",
         -36: "CompareGlobalValueDoubleLessEqual", -37: "CompareGlobalValueDoubleLess",
         -38: "CompareGlobalValueDoubleGreaterEqual",
         -39: "CompareGlobalValueDoubleGreater", -40: "RunningAs"},
}

SYSTEM_ACTIONS = {
    2: {80: "PasteActive", 81: "BringToFront", 82: "BringToBack", 83: "AddBackdrop",
        84: "ReplaceColor", 85: "SetScale", 86: "SetXScale", 87: "SetYScale",
        88: "SetAngle", 89: "LoadActiveFrame"},
    3: {80: "EraseText", 81: "DisplayText", 82: "FlashText", 83: "SetTextColor",
        84: "SetParagraph", 85: "PreviousParagraph", 86: "NextParagraph",
        87: "DisplayAlterableString", 88: "SetString"},
    4: {80: "AskQuestion"},
    7: {80: "SetCounterValue", 81: "AddCounterValue", 82: "SubtractCounterValue",
        83: "SetMinimumValue", 84: "SetMaximumValue", 85: "SetCounterColor1",
        86: "SetCounterColor2"},
    9: {80: "RestartSubApplication", 81: "RestartSubApplicationFrame",
        82: "NextSubApplicationFrame", 83: "PreviousSubApplicationFrame",
        84: "EndSubApplication", 85: "LoadApplication", 86: "JumpSubApplicationFrame",
        87: "SetSubApplicationGlobalValue", 88: "ShowSubApplication",
        89: "HideSubApplication", 90: "SetSubApplicationGlobalString",
        91: "PauseSubApplication", 92: "ResumeSubApplication"},
    -1: {0: "Skip", 1: "SKIPMONITOR", 2: "ExecuteFixedProgram", 3: "SetGlobalValue",
         4: "SubtractGlobalValue", 5: "AddGlobalValue", 6: "ActivateGroup",
         7: "DeactivateGroup", 8: "ActivateMenu", 9: "DeactivateMenu", 10: "CheckMenu",
         11: "UncheckMenu", 12: "ShowMenu", 13: "HideMenu", 14: "StartLoop",
         15: "StopLoop", 16: "SetLoopIndex", 17: "SetRandomSeed",
         18: "SendMenuCommand", 19: "SetGlobalString", 20: "SetClipboard",
         21: "ClearClipboard", 22: "ExecuteEvaluatedProgram", 23: "OpenDebugger",
         24: "PauseDebugger", 25: "ExtractBinaryFile", 26: "ReleaseBinaryFile",
         27: "SetGlobalValueInt", 28: "SetGlobalValue2", 29: "SetGlobalValueDouble",
         30: "SetGlobalValue3", 31: "AddGlobalValueInt", 32: "AddGlobalValue2",
         33: "AddGlobalValueDouble", 34: "AddGlobalValue3",
         35: "SubtractGlobalValueInt", 36: "SubtractGlobalValue2",
         37: "SubtractGlobalValueDouble", 38: "SubtractGlobalValue3"},
    -7: {0: "SetScore", 1: "SetLives", 2: "IgnoreControls", 3: "RestoreControls",
         4: "AddScore", 5: "AddLives", 6: "SubtractScore", 7: "SubtractLives",
         8: "ChangeControlType", 9: "ChangeInputKey", 10: "SetPlayerName"},
    -6: {0: "HideCursor", 1: "ShowCursor"},
    -5: {0: "CreateObject", 1: "CreateObjectByName"},
    -4: {0: "SetTimer", 1: "ScheduleEvent", 2: "ScheduleEventTimes"},
    -3: {0: "NextFrame", 1: "PreviousFrame", 2: "JumpToFrame", 3: "PauseApplication",
         4: "EndApplication", 5: "RestartApplication", 6: "RestartFrame",
         7: "CenterDisplay", 8: "CenterDisplayX", 9: "CenterDisplayY", 10: "LOADGAME",
         11: "SAVEGAME", 12: "ClearScreen", 13: "ClearZone", 14: "FullscreenMode",
         15: "WindowedMode", 16: "SetFrameRate", 17: "PauseApplicationWithKey",
         18: "PauseApplication", 19: "EnableVsync", 20: "DisableVsync",
         21: "SetVirtualWidth", 22: "SetVirtualHeight", 23: "SetFrameBackgroundColor",
         24: "DeleteCreatedBackdrops", 25: "DeleteAllCreatedBackdrops",
         26: "SetFrameWidth", 27: "SetFrameHeight", 28: "SaveFrame", 29: "LoadFrame",
         30: "LoadApplication", 31: "PlayDemo", 32: "SetFrameEffect",
         33: "SetFrameEffectParameter", 34: "SetFrameEffectImage",
         35: "SetFrameAlphaCoefficient", 36: "SetFrameRGBCoefficient"},
    -2: {0: "PlaySample", 1: "StopAllSamples", 2: "PlayMusic", 3: "StopMusic",
         4: "PlayLoopingSample", 5: "PlayLoopingMusic", 6: "StopSample",
         7: "PauseSample", 8: "ResumeSample", 9: "PauseMusic", 10: "ResumeMusic",
         11: "PlayChannelSample", 12: "PlayLoopingChannelSample", 13: "PauseChannel",
         14: "ResumeChannel", 15: "StopChannel", 16: "SetChannelPosition",
         17: "SetChannelVolume", 18: "SetChannelPan", 19: "SetSamplePosition",
         20: "SetMainVolume", 21: "SetSampleVolume", 22: "SetMainPan",
         23: "SetSamplePan", 24: "PauseAllSounds", 25: "ResumeAllSounds",
         26: "PlayMusicFile", 27: "PlayLoopingMusicFile", 28: "PlayChannelFileSample",
         29: "PlayLoopingChannelFileSample", 30: "LockChannel", 31: "UnlockChannel",
         32: "SetChannelFrequency", 33: "SetSampleFrequency"},
}

# Objet Active : conditions (negatives) et actions (positives) de mouvement,
# animation, variables et effets.
EXTENSION_NAMES = {
    -1: "AnimationFrame", -2: "AnimationFinished", -3: "AnimationPlaying",
    -4: "IsOverlapping", -5: "Reversed", -6: "Bouncing", -7: "MovementStopped",
    -8: "FacingInDirection", -9: "InsidePlayfield", -10: "OutsidePlayfield",
    -11: "EnteringPlayfield", -12: "LeavingPlayfield", -13: "OnBackgroundCollision",
    -14: "OnCollision", -15: "CompareSpeed", -16: "CompareY", -17: "CompareX",
    -18: "CompareDeceleration", -19: "CompareAcceleration", -20: "NodeReached",
    -21: "PathFinished", -22: "NearWindowBorder", -23: "IsOverlappingBackground",
    -24: "FlagOff", -25: "FlagOn", -26: "CompareFixedValue",
    -27: "CompareAlterableValue", -28: "ObjectInvisible", -29: "ObjectVisible",
    -30: "ObjectsInZone", -31: "NoObjectsInZone", -32: "NumberOfObjects",
    -33: "AllDestroyed", -34: "PickRandom", -35: "NamedNodeReached",
    -36: "CompareAlterableString", -37: "IsBold", -38: "IsItalic",
    -39: "IsUnderline", -40: "IsStrikeOut", -41: "OnObjectLoop",
    -42: "CompareAlterableValueInt", -43: "CompareAlterableValueDouble",
    1: "SetPosition", 2: "SetX", 3: "SetY", 4: "Stop", 5: "Start", 6: "SetSpeed",
    7: "SetMaximumSpeed", 8: "Wrap", 9: "Bounce", 10: "Reverse", 11: "NextMovement",
    12: "PreviousMovement", 13: "SelectMovement", 14: "LookAt", 15: "StopAnimation",
    16: "StartAnimation", 17: "ForceAnimation", 18: "ForceDirection",
    19: "ForceSpeed", 20: "RestoreAnimation", 21: "RestoreDirection",
    22: "RestoreSpeed", 23: "SetDirection", 24: "Destroy", 25: "SwapPosition",
    26: "Hide", 27: "Show", 28: "FlashDuring", 29: "Shoot", 30: "ShootToward",
    31: "SetAlterableValue", 32: "AddToAlterable", 33: "SubtractFromAlterable",
    34: "SpreadValue", 35: "EnableFlag", 36: "DisableFlag", 37: "ToggleFlag",
    38: "SetInkEffect", 39: "SetSemiTransparency", 40: "ForceFrame",
    41: "RestoreFrame", 42: "SetAcceleration", 43: "SetDeceleration",
    44: "SetRotatingSpeed", 45: "SetDirections", 46: "BranchNode", 47: "SetGravity",
    48: "GoToNode", 49: "SetAlterableString", 50: "SetFontName", 51: "SetFontSize",
    52: "SetBold", 53: "SetItalic", 54: "SetUnderline", 55: "SetStrikeOut",
    56: "SetTextColor", 57: "BringToFront", 58: "BringToBack", 59: "MoveBehind",
    60: "MoveInFront", 61: "MoveToLayer", 62: "AddToDebugger", 63: "SetEffect",
    64: "SetEffectParameter", 65: "SetAlphaCoefficient", 66: "SetRGBCoefficient",
    67: "SetEffectImage", 68: "SetFriction", 69: "SetElasticity", 70: "ApplyImpulse",
    71: "ApplyAngularImpulse", 72: "ApplyForce", 73: "ApplyTorque",
    74: "SetLinearVelocity", 75: "SetAngularVelocity", 76: "Foreach",
    77: "ForeachTwoObjects", 78: "StopForce", 79: "StopTorque", 80: "SetDensity",
    81: "SetGravityScale",
}

# Types d'objets (noms du decodeur) -> numero de type dans les tables ci-dessus.
TYPE_NUMBERS = {
    "System": -1, "Speaker": -2, "Game": -3, "Timer": -4, "Create": -5,
    "Keyboard": -6, "Player": -7, "Active": 2, "Text": 3, "Question": 4,
    "Counter": 7, "Rtf": 8, "SubApplication": 9,
}


def condition_name(object_name, number):
    """Nom d'une condition native, ou ``None`` si la table ne la connait pas."""
    return _name(object_name, number, SYSTEM_CONDITIONS)


def action_name(object_name, number):
    """Nom d'une action native, ou ``None`` si la table ne la connait pas."""
    return _name(object_name, number, SYSTEM_ACTIONS)


def _name(object_name, number, system):
    kind = TYPE_NUMBERS.get(object_name)
    if kind is None:
        return None
    if kind == 2:
        # Les actions 80-89 de ``SYSTEM_ACTIONS[2]`` sont celles du System sur
        # un objet (``PasteActive``...) : elles portent le type System, pas
        # celui de l'Active. Un Active n'a que les actions d'extension.
        return EXTENSION_NAMES.get(number)
    return system.get(kind, {}).get(number)
