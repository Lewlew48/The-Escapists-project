"""Lecture d'un executable Multimedia Fusion 2 (PE + conteneur PAMU).

Un executable MMF2 autonome est un PE 32 bits classique dont la derniere
section contient l'application compilee. Cette surcouche commence par le
magic ``wwww`` puis un conteneur ``PAMU`` :

* en-tete de 16 octets : magic, version, inconnu, build ;
* a partir de +16, une suite de chunks ``(id u16, flags u16, taille u32)``
  suivis de leur charge utile, terminee par ``0x7f7f``.

``flags`` vaut :

* ``0`` : charge utile brute ;
* ``1`` : zlib, prefixee par ``taille decompressee (u32) + taille compressee (u32)`` ;
* ``2`` : LZX (seul le chunk ``Protection`` l'utilise, non decode ici) ;
* ``3`` : transformee Anaconda (voir :mod:`escapists.anaconda`).

Les chunks de premier niveau sont en clair ou zlib ; les frames, elles,
melangent les trois modes.
"""

import struct
import zlib
from pathlib import Path

from . import anaconda

# Noms officiels des chunks (extraits de CTFAK).
CHUNK_NAMES = {
    0x1122: "Preview",
    0x2222: "Mini-Header",
    0x2223: "Header",
    0x2224: "Name",
    0x2225: "Author",
    0x2226: "Menu",
    0x2227: "Extension Path",
    0x2228: "Extensions",
    0x2229: "Frame Items",
    0x222A: "Global Events",
    0x222B: "Frame Handles",
    0x222C: "Extension Data",
    0x222D: "Additional Extension",
    0x222E: "App Editor-Filename",
    0x222F: "App Target-Filename",
    0x2230: "App Docs",
    0x2231: "Other Extensions",
    0x2232: "Global Values",
    0x2233: "Global Strings",
    0x2234: "Extension List",
    0x2235: "Icon 16x16",
    0x2236: "Is Demo",
    0x2237: "Serial Number",
    0x2238: "Binary Files",
    0x2239: "Menu Images",
    0x223A: "About Text",
    0x223B: "Copyright",
    0x223C: "Global Value Names",
    0x223D: "Global String Names",
    0x223E: "Movement Extensions",
    0x223F: "Frame Items 2",
    0x2240: "Exe Only",
    0x2242: "Protection",
    0x2243: "Shaders",
    0x2245: "Extended Header",
    0x2246: "Spacer",
    0x2247: "Frame Offset",
    0x2248: "Ad Mob ID",
    0x224B: "Android Menu",
    0x2253: "2.5+ Object Headers",
    0x2254: "2.5+ Object Names",
    0x2255: "2.5+ Object Shaders",
    0x2256: "2.5+ Object Properties",
    0x2258: "Font Info",
    0x2259: "Fonts",
    0x225A: "Shaders",
    0x3333: "Frame",
    0x3334: "Frame Header",
    0x3335: "Frame Name",
    0x3336: "Frame Password",
    0x3337: "Frame Palette",
    0x3338: "Frame Item Instances",
    0x3339: "Frame Fade In Frame",
    0x333A: "Frame Fade Out Frame",
    0x333B: "Frame Fade In",
    0x333C: "Frame Fade Out",
    0x333D: "Frame Events",
    0x333E: "Frame Play Header",
    0x333F: "Additional Frame Item",
    0x3340: "Additional Frame Item Instance",
    0x3341: "Frame Layers",
    0x3342: "Frame Virtual Rect",
    0x3343: "Demo File Path",
    0x3344: "Random Seed",
    0x3345: "Frame Layer Effects",
    0x3346: "Blu-Ray Frame Options",
    0x3347: "Mvt Timer Base",
    0x3348: "Mosaic Image Table",
    0x3349: "Frame Effects",
    0x334A: "Frame iPhone Options",
    0x4444: "Object Info Header",
    0x4445: "Object Info Name",
    0x4446: "Object Common",
    0x4447: "Unknown Object Chunk",
    0x4448: "Object Effects",
    0x4500: "Object Shapes",
    0x5555: "Image Handles",
    0x5556: "Font Handles",
    0x5557: "Sound Handles",
    0x5558: "Music Handles",
    0x6665: "Bank Offsets",
    0x6666: "Images",
    0x6667: "Fonts",
    0x6668: "Sounds",
    0x6669: "Music",
    0x7EEE: "Fusion 3 Seed",
    0x7F7F: "Last Chunk",
}

PAMU_MAGIC = b"PAMU"
LAST_CHUNK = 0x7F7F


class Chunk(object):
    """Un chunk MMF2 : identifiant, mode de compression et charge utile brute."""

    __slots__ = ("id", "flags", "payload")

    def __init__(self, chunk_id, flags, payload):
        self.id = chunk_id
        self.flags = flags
        self.payload = payload

    @property
    def name(self):
        return CHUNK_NAMES.get(self.id, "0x%04x" % self.id)

    def __repr__(self):
        return "<Chunk 0x%04x %s flags=%d %d octets>" % (
            self.id, self.name, self.flags, len(self.payload))


def overlay(path):
    """Retourne ``(fichier complet, fin des sections, surcouche)`` d'un PE."""
    data = Path(path).read_bytes()
    if data[:2] != b"MZ":
        raise ValueError("%s n'est pas un executable PE" % path)
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    if data[pe:pe + 4] != b"PE\0\0":
        raise ValueError("%s : en-tete PE introuvable" % path)
    sections = struct.unpack_from("<H", data, pe + 6)[0]
    optional_size = struct.unpack_from("<H", data, pe + 20)[0]
    table = pe + 24 + optional_size
    end = 0
    for i in range(sections):
        raw_size, raw_offset = struct.unpack_from("<II", data, table + i * 40 + 16)
        end = max(end, raw_offset + raw_size)
    return data, end, data[end:]


def chunk_stream(data):
    """Parcourt un flux de chunks MMF2 et rend des :class:`Chunk` bruts."""
    pos = 0
    total = len(data)
    while pos + 8 <= total:
        chunk_id, flags, size = struct.unpack_from("<HHI", data, pos)
        pos += 8
        if pos + size > total:
            raise ValueError("chunk 0x%04x tronque (%d octets demandes, %d restants)"
                             % (chunk_id, size, total - pos))
        yield Chunk(chunk_id, flags, data[pos:pos + size])
        pos += size


class Executable(object):
    """Un executable MMF2 : metadonnees, chunks et acces aux banques."""

    def __init__(self, path, build, version, chunks, overlay_bytes):
        self.path = str(path)
        self.build = build
        self.version = version
        self.chunks = chunks
        self._overlay = overlay_bytes
        self._key = None

    @classmethod
    def load(cls, path):
        _, _, data = overlay(path)
        offset = data.find(PAMU_MAGIC)
        if offset < 0:
            raise ValueError("%s : conteneur PAMU introuvable" % path)
        version = struct.unpack_from("<I", data, offset + 4)[0]
        build = struct.unpack_from("<I", data, offset + 12)[0]

        chunks = []
        pos = offset + 16
        while pos + 8 <= len(data):
            chunk_id, flags, size = struct.unpack_from("<HHI", data, pos)
            pos += 8
            if pos + size > len(data):
                break
            chunks.append(Chunk(chunk_id, flags, data[pos:pos + size]))
            pos += size
            if chunk_id == LAST_CHUNK:
                break
        if not chunks:
            raise ValueError("%s : aucun chunk MMF2" % path)
        return cls(path, build, version, chunks, data)

    # --- acces aux chunks -------------------------------------------------

    def chunk(self, chunk_id):
        for chunk in self.chunks:
            if chunk.id == chunk_id:
                return chunk
        return None

    def decode(self, chunk):
        """Decompresse un chunk selon son mode (0, 1 ou 3)."""
        if chunk.flags == 0:
            return chunk.payload
        if chunk.flags == 1:
            _, compressed = struct.unpack_from("<II", chunk.payload, 0)
            return zlib.decompress(chunk.payload[8:8 + compressed])
        if chunk.flags == 3:
            return anaconda.decode(chunk.payload, chunk.id, self.build, self.key)
        mode = {2: "LZX"}.get(chunk.flags, "inconnu")
        raise ValueError("compression %s non geree (flags %d, chunk 0x%04x)"
                         % (mode, chunk.flags, chunk.id))

    def data(self, chunk_id):
        chunk = self.chunk(chunk_id)
        return None if chunk is None else self.decode(chunk)

    def subchunks(self, data):
        """Decode un flux de chunks imbriques (frames, objets...)."""
        return [(chunk.id, self.decode(chunk)) for chunk in chunk_stream(data)]

    # --- metadonnees ------------------------------------------------------

    def _string(self, chunk_id):
        data = self.data(chunk_id)
        if data is None:
            return ""
        return data.decode("utf-16-le", "replace").split("\0", 1)[0]

    @property
    def name(self):
        return self._string(0x2224)

    @property
    def author(self):
        return self._string(0x2225)

    @property
    def copyright(self):
        return self._string(0x223B)

    @property
    def about(self):
        return self._string(0x223A)

    @property
    def editor_filename(self):
        return self._string(0x222E)

    @property
    def target_filename(self):
        return self._string(0x222F)

    @property
    def key(self):
        """Cle Anaconda derivee des metadonnees (calculee une seule fois)."""
        if self._key is None:
            self._key = anaconda.make_key(self.editor_filename, self.name,
                                          self.copyright, self.build)
        return self._key

    def summary(self):
        return {
            "file": self.path,
            "build": self.build,
            "version": self.version,
            "name": self.name,
            "author": self.author,
            "copyright": self.copyright,
            "source": self.editor_filename,
            "chunks": len(self.chunks),
        }

    def __repr__(self):
        return "<Executable %s build=%d chunks=%d>" % (
            Path(self.path).name, self.build, len(self.chunks))
