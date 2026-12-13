"""Lecture et ecriture du dialecte INI utilise par The Escapists.

Le jeu utilise un format tres proche d'un fichier INI classique :

* ``[Section]`` sur une ligne, puis des paires ``cle=valeur`` ;
* aucune echappement : la valeur va jusqu'a la fin de la ligne ;
* la premiere ligne de certains fichiers est un avertissement en texte libre,
  place avant la premiere section ;
* les lignes vides sont ignorees ;
* l'ordre des sections et des cles est significatif (les lignes de ``[Tiles]``
  sont numerotees par l'index de ligne).

Ce module ne suppose aucun encodage : on lit les octets, on detecte le BOM
UTF-16LE utilise par les versions polonaise et russe, sinon on decode en
cp1252.
"""

from collections import OrderedDict


def decode_bytes(data: bytes):
    """Rend ``(texte, encodage)`` en respectant le BOM UTF-16LE du jeu."""
    if data[:2] == b"\xff\xfe":
        return data[2:].decode("utf-16-le"), "utf-16-le"
    return data.decode("cp1252"), "cp1252"


def encode_text(text: str, encoding: str = "cp1252") -> bytes:
    if encoding == "utf-16-le":
        return b"\xff\xfe" + text.encode("utf-16-le")
    return text.encode("cp1252", errors="replace")


class IniFile:
    """Un fichier INI du jeu : sections ordonnees de paires cle/valeur."""

    def __init__(self, preamble: str = ""):
        self.preamble = preamble
        self.sections = OrderedDict()
        #: certains fichiers se terminent par un saut de ligne, d'autres non.
        self.trailing_newline = True
        #: texte d'origine, restitue tel quel tant que rien n'est modifie.
        self.raw_text = None
        self.dirty = False

    # -- lecture -----------------------------------------------------------
    @classmethod
    def parse(cls, text: str) -> "IniFile":
        ini = cls()
        section = None
        preamble = []
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith("[") and stripped.endswith("]"):
                section = OrderedDict()
                ini.sections[stripped[1:-1]] = section
                continue
            if section is None:
                preamble.append(line)
                continue
            if "=" in stripped:
                key, value = stripped.split("=", 1)
                section[key] = value
        ini.preamble = "\n".join(preamble)
        ini.trailing_newline = text.endswith("\n")
        ini.raw_text = text
        return ini

    @classmethod
    def load(cls, path):
        with open(path, "rb") as handle:
            text, encoding = decode_bytes(handle.read())
        ini = cls.parse(text)
        ini.encoding = encoding
        ini.path = str(path)
        return ini

    # -- acces -------------------------------------------------------------
    def section(self, name: str):
        return self.sections.get(name)

    def get(self, name: str, key: str, default=None):
        section = self.sections.get(name)
        if section is None:
            return default
        return section.get(key, default)

    def set(self, name: str, key: str, value) -> None:
        self.sections.setdefault(name, OrderedDict())[key] = str(value)
        self.dirty = True

    def keys(self, name: str):
        return list(self.sections.get(name, {}).keys())

    # -- ecriture ----------------------------------------------------------
    def to_text(self, newline: str = "\r\n") -> str:
        if self.raw_text is not None and not self.dirty:
            # Fichier charge et non modifie : on le restitue a l'identique
            # (doublons de cles, lignes vides et espaces de fin compris).
            return self.raw_text
        lines = []
        if self.preamble:
            lines.extend(self.preamble.splitlines())
            lines.append("")
        for name, section in self.sections.items():
            lines.append("[%s]" % name)
            for key, value in section.items():
                lines.append("%s=%s" % (key, value))
        text = newline.join(lines)
        return text + newline if self.trailing_newline and lines else text

    def to_bytes(self, encoding: str = "cp1252", newline: str = "\r\n") -> bytes:
        return encode_text(self.to_text(newline), encoding)

    def save(self, path, encoding: str = "cp1252") -> None:
        with open(path, "wb") as handle:
            handle.write(self.to_bytes(encoding))

    def __repr__(self):
        return "<IniFile %s>" % list(self.sections)
