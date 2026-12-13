"""Fichiers de donnees texte : ``data_*.dat``, ``items_*.dat``, ``speech_*.dat``.

Ces trois familles partagent le meme dialecte INI que les cartes, mais elles
sont en clair. Les versions occidentales sont en cp1252 ; les versions
polonaise et russe sont en UTF-16LE avec BOM (comme ``val.dat``).

``data_<lang>.dat``
    textes d'interface et de journal, 38 sections (missions, HUD, menus,
    tutoriel, DLC...). Les valeurs contiennent des variables ``$nom`` et des
    sauts de ligne notes ``#``.
``items_<lang>.dat``
    279 objets indexes ``[0]``..``[278]``, avec des champs comme ``Name``,
    ``Illegal``, ``Gift``, ``Decay``, ``Buy``, ``Craft``, ``Outfit``...
``speech_<lang>.dat``
    repliques des PNJ, 75 sections avec ``Count=n`` puis ``1=``..``n=``.
    ``settings.cfg`` (``CustomSpeechFile=``) permet de charger un fichier
    personnel a la place.
"""

from .inifile import IniFile, decode_bytes

LANGS = ("eng", "fre", "ger", "ita", "pol", "rus", "spa")

KINDS = {
    "data": "data_%s.dat",
    "items": "items_%s.dat",
    "speech": "speech_%s.dat",
}


def load_ini(path) -> IniFile:
    with open(path, "rb") as handle:
        text, encoding = decode_bytes(handle.read())
    ini = IniFile.parse(text)
    ini.encoding = encoding
    ini.path = str(path)
    return ini


def path_for(game_root, kind: str, lang: str):
    return "%s/Data/%s" % (game_root, KINDS[kind] % lang)


def load_kind(game_root, kind: str, lang: str) -> IniFile:
    return load_ini(path_for(game_root, kind, lang))


def load_data(game_root, lang="eng") -> IniFile:
    """Textes d'interface et de journal."""
    return load_kind(game_root, "data", lang)


def load_speech(game_root, lang="eng") -> IniFile:
    """Repliques des PNJ."""
    return load_kind(game_root, "speech", lang)


def load_items(game_root, lang="eng") -> list:
    """Base d'objets : une liste de dict, indexee par l'identifiant d'objet."""
    ini = load_kind(game_root, "items", lang)
    items = []
    for key in sorted(ini.sections, key=int):
        fields = dict(ini.sections[key])
        fields["id"] = int(key)
        items.append(fields)
    return items


def load_val(game_root) -> dict:
    """``Data/val.dat`` : empreintes de verification du contenu du jeu.

    Le fichier est protege en lecture seule par le jeu ; les cles (``e``, ``f``,
    ``g``, ``s``, ``r``, ``p``, ``i``) contiennent trois empreintes de 32
    caracteres hexadecimales separees par ``_``. Voir :func:`load_val_entries`
    pour la correspondance avec les fichiers.
    """
    return dict(load_ini("%s/Data/val.dat" % game_root).section("Val") or {})


#: Chaque cle de ``[Val]`` est une langue : les trois empreintes couvrent
#: ``data_<lang>.dat``, ``items_<lang>.dat`` et ``speech_<lang>.dat``. Les
#: frames « load » et « game » comparent ces valeurs au contenu des fichiers
#: (voir ``re/docs/04-donnees-texte.md``).
VAL_LANGS = {"e": "eng", "f": "fre", "g": "ger", "i": "ita",
             "p": "pol", "r": "rus", "s": "spa"}
VAL_KINDS = ("data", "items", "speech")


def load_val_entries(game_root) -> dict:
    """``{langue: {"data": empreinte, "items": ..., "speech": ...}}``."""
    entries = {}
    for key, value in load_val(game_root).items():
        lang = VAL_LANGS.get(key)
        if lang is None:
            continue
        entries[lang] = dict(zip(VAL_KINDS, value.split("_")))
    return entries
