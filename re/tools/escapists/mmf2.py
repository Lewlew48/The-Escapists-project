"""Banques et frames d'un executable Multimedia Fusion 2.

Tout ce que le jeu embarque dans son executable est ici : images, sons,
objets, frames, instances et evenements. Les formats sont documentes dans
``re/docs/08-moteur-mmf2.md``.

Les banques sont lues **paresseusement** : :func:`image_bank` decompresse les
entrees mais ne convertit en RGBA qu'a l'appel de :meth:`Image.rgba`.
"""

import struct
import zlib

from .exe import Chunk

# Types d'objets MMF2 (noms officiels de CTFAK).
OBJECT_TYPES = {
    -7: "Player",
    -6: "Keyboard",
    -5: "Create",
    -4: "Timer",
    -3: "Game",
    -2: "Speaker",
    -1: "System",
    0: "QuickBackdrop",
    1: "Backdrop",
    2: "Active",
    3: "Text",
    4: "Question",
    5: "Score",
    6: "Lives",
    7: "Counter",
    8: "Rtf",
    9: "SubApplication",
    32: "Extension",
}

# Codes de parametres d'evenements (CTFAK).
PARAM_TYPES = {
    3: "short", 4: "short", 10: "short", 11: "short", 12: "short",
    17: "short", 26: "short", 31: "short", 43: "short", 57: "short",
    58: "short", 60: "short", 61: "short",
    5: "int", 25: "int", 29: "int", 34: "int", 48: "int", 56: "int",
    67: "int", 70: "int",
    41: "string", 64: "string",
    15: "expression", 22: "expression", 23: "expression", 27: "expression",
    28: "expression", 45: "expression", 46: "expression", 52: "expression",
    53: "expression", 54: "expression", 59: "expression", 62: "expression",
    2: "time", 42: "time",
    13: "every",
    9: "create",
    16: "position",
    19: "zone",
    24: "colour",
    47: "two_shorts", 51: "two_shorts",
    33: "program",
    6: "sample", 7: "sample", 35: "sample", 36: "sample",
    1: "object_reference",
    49: "value", 50: "value",
    32: "click",
    14: "key", 44: "key",
    38: "group", 39: "group_pointer",
}

COMPARISONS = {0: "==", 1: "!=", 2: "<=", 3: "<", 4: ">=", 5: ">"}


def type_name(object_type, extensions=None):
    """Nom lisible d'un type d'objet.

    ``extensions`` est l'index ``{handle: nom}`` de la liste ``0x2234`` ; il
    permet de nommer les types ``32 + handle`` (``nvar.mfx``, ``AdvDir.mfx``).
    """
    if object_type >= 32:
        if extensions and object_type - 32 in extensions:
            return extensions[object_type - 32]
        return "Extension %d" % (object_type - 32)
    return OBJECT_TYPES.get(object_type, str(object_type))


# --- structures -----------------------------------------------------------

class Image(object):
    """Une image de la banque 0x6666."""

    __slots__ = ("index", "handle", "width", "height", "mode", "flags",
                 "hotspot", "action", "transparent", "pixels")

    def __init__(self, index, handle, width, height, mode, flags,
                 hotspot, action, transparent, pixels):
        self.index = index
        self.handle = handle
        self.width = width
        self.height = height
        self.mode = mode
        self.flags = flags
        self.hotspot = hotspot
        self.action = action
        self.transparent = transparent
        self.pixels = pixels

    @property
    def has_alpha(self):
        return bool(self.flags & 0x10)

    def rgba(self):
        """Convertit les pixels en RGBA (width*height*4 octets).

        Mode 4 : plan couleur 24 bits, rangees completees a un nombre **pair**
        de pixels, puis eventuellement un plan alpha 8 bits dont les rangees
        sont alignees sur 4 octets. La couleur transparente sert de masque
        quand il n'y a pas de plan alpha.
        """
        if self.mode != 4:
            raise ValueError("mode graphique %d non gere (image %d)"
                             % (self.mode, self.index))
        width, height = self.width, self.height
        row = width * 3
        row_pad = 3 if width % 2 else 0

        colour = bytearray()
        offset = 0
        for _ in range(height):
            colour += self.pixels[offset:offset + row]
            offset += row + row_pad

        # Les octets sont stockes dans l'ordre BGR (comme un DIB Windows).
        out = bytearray(width * height * 4)
        out[0::4] = colour[2::3]
        out[1::4] = colour[1::3]
        out[2::4] = colour[0::3]

        if self.has_alpha:
            pad = (4 - width % 4) % 4
            alpha = bytearray()
            for _ in range(height):
                alpha += self.pixels[offset:offset + width]
                offset += width + pad
            out[3::4] = alpha
        else:
            out[3::4] = b"\xff" * (width * height)
            key = bytes(reversed(self.transparent))
            pos = colour.find(key)
            while pos >= 0:
                if pos % 3 == 0:
                    out[(pos // 3) * 4 + 3] = 0
                pos = colour.find(key, pos + 1)
        return bytes(out)


class Sound(object):
    """Un son de la banque 0x6668 (WAV ou OGG deja decode)."""

    __slots__ = ("index", "handle", "name", "flags", "data")

    def __init__(self, index, handle, name, flags, data):
        self.index = index
        self.handle = handle
        self.name = name
        self.flags = flags
        self.data = data

    @property
    def extension(self):
        if self.data[:4] == b"RIFF":
            return ".wav"
        if self.data[:4] == b"OggS":
            return ".ogg"
        return ".bin"


class ObjectInfo(object):
    """Un type d'objet de la banque 0x2229 (frame items).

    Les types negatifs a 9 sont les objets internes de MMF2 ; a partir de 32
    c'est une extension : ``type = 32 + handle`` dans la liste ``0x2234``.
    """

    __slots__ = ("handle", "type", "name", "extension")

    def __init__(self, handle, object_type, name, extension=None):
        self.handle = handle
        self.type = object_type
        self.name = name
        self.extension = extension

    @property
    def type_name(self):
        if self.extension:
            return self.extension
        return type_name(self.type)


class Instance(object):
    """Une instance d'objet placee dans une frame."""

    __slots__ = ("handle", "object_info", "x", "y", "parent_type",
                 "parent_handle", "layer", "instance")

    def __init__(self, handle, object_info, x, y, parent_type,
                 parent_handle, layer, instance):
        self.handle = handle
        self.object_info = object_info
        self.x = x
        self.y = y
        self.parent_type = parent_type
        self.parent_handle = parent_handle
        self.layer = layer
        self.instance = instance

    def to_dict(self):
        return {name: getattr(self, name) for name in self.__slots__}


class Frame(object):
    """Une frame (chunk 0x3333) et ses sous-chunks."""

    __slots__ = ("index", "name", "width", "height", "background", "flags",
                 "instances", "layers", "events")

    def __init__(self, index):
        self.index = index
        self.name = ""
        self.width = 0
        self.height = 0
        self.background = (0, 0, 0, 0)
        self.flags = 0
        self.instances = []
        self.layers = []
        self.events = None


# --- outils ---------------------------------------------------------------

def _utf16(data, offset=0, limit=None):
    """Lit une chaine UTF-16LE terminee par NUL."""
    if limit is None:
        limit = len(data)
    end = offset
    while end + 1 < limit and (data[end] or data[end + 1]):
        end += 2
    return data[offset:end].decode("utf-16-le", "replace")


def _utf16_at(data, offset):
    """Lit une chaine UTF-16LE terminee par NUL ; rend ``(texte, fin)``."""
    text = _utf16(data, offset)
    return text, offset + (len(text) + 1) * 2


# --- banques --------------------------------------------------------------

def image_bank(exe):
    """Retourne la liste des :class:`Image` de l'executable."""
    data = exe.data(0x6666)
    if data is None:
        return []
    count = struct.unpack_from("<I", data, 0)[0]
    pos = 4
    images = []
    for index in range(count):
        handle, _, compressed = struct.unpack_from("<III", data, pos)
        pos += 12
        blob = zlib.decompress(data[pos:pos + compressed])
        pos += compressed

        _, _, data_size = struct.unpack_from("<III", blob, 0)
        width, height = struct.unpack_from("<HH", blob, 12)
        mode, flags = struct.unpack_from("<BB", blob, 16)
        hsx, hsy, ax, ay = struct.unpack_from("<hhhh", blob, 20)
        tr, tg, tb, _ = struct.unpack_from("<BBBB", blob, 28)
        pixels = blob[32:32 + data_size]
        images.append(Image(index, handle - 1 if exe.build >= 284 else handle,
                            width, height, mode, flags, (hsx, hsy), (ax, ay),
                            (tr, tg, tb), pixels))
    return images


def sound_bank(exe):
    """Retourne la liste des :class:`Sound` de l'executable."""
    data = exe.data(0x6668)
    if data is None:
        return []
    count = struct.unpack_from("<I", data, 0)[0]
    pos = 4
    sounds = []
    for index in range(count):
        handle, _, _, decompressed = struct.unpack_from("<IIIi", data, pos)
        pos += 16
        flags = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        pos += 4                                  # reserve
        name_units = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        if flags == 1:                            # zlib
            size = struct.unpack_from("<I", data, pos)[0]
            pos += 4
            body = zlib.decompress(data[pos:pos + size])
            pos += size
        else:                                     # brut, longueur = decompresse
            body = data[pos:pos + decompressed]
            pos += decompressed
        name = body[:name_units * 2].decode("utf-16-le", "replace").strip("\0")
        sounds.append(Sound(index, handle, name, flags, body[name_units * 2:]))
    return sounds


def extension_list(exe):
    """Retourne la liste des extensions (chunk 0x2234).

    Chaque entree fait ``i16 taille, i16 handle, i32 magic, i32 version_ls,
    i32 version_ms``, puis le nom et le sous-type en UTF-16LE termines par
    NUL ; la taille permet de sauter les octets de remplissage.
    """
    data = exe.data(0x2234)
    if data is None:
        return []
    count = struct.unpack_from("<H", data, 0)[0]
    pos = 4
    extensions = []
    for _ in range(count):
        start = pos
        size, handle = struct.unpack_from("<hh", data, pos)
        pos += 4
        magic, version_ls, version_ms = struct.unpack_from("<iii", data, pos)
        pos += 12
        name, pos = _utf16_at(data, pos)
        subtype, pos = _utf16_at(data, pos)
        extensions.append({"handle": handle, "name": name, "subtype": subtype,
                           "magic": magic, "version_ls": version_ls,
                           "version_ms": version_ms})
        pos = start + abs(size)
    return extensions


def object_bank(exe):
    """Retourne ``{handle: ObjectInfo}`` pour les objets de l'executable."""
    data = exe.data(0x2229)
    if data is None:
        return {}
    count = struct.unpack_from("<I", data, 0)[0]
    extensions = {ext["handle"]: ext["name"] for ext in extension_list(exe)}
    pos = 4
    objects = {}
    for _ in range(count):
        handle = None
        object_type = None
        name = ""
        while True:
            chunk_id, flags, size = struct.unpack_from("<HHI", data, pos)
            pos += 8
            payload = data[pos:pos + size]
            pos += size
            if chunk_id == 0x7F7F:
                break
            decoded = exe.decode(Chunk(chunk_id, flags, payload))
            if chunk_id == 0x4444:
                handle, object_type = struct.unpack_from("<hh", decoded, 0)
            elif chunk_id == 0x4445:
                name = _utf16(decoded)
        if handle is not None:
            extension = (extensions.get(object_type - 32)
                         if object_type is not None and object_type >= 32
                         else None)
            objects[handle] = ObjectInfo(handle, object_type, name, extension)
    return objects


def _animations(common):
    """Animations d'un ``Object Common`` (chunk 0x4446) d'objet Active.

    Build >= 284 : ``u32 taille``, puis ``i16`` offset des animations. A cet
    offset : ``i16 taille, i16 nombre, i16 offsets[nombre]`` ; chaque
    animation a 32 offsets de directions (0 = droite, 8 = haut, 16 = gauche,
    24 = bas) ; une direction est ``u8 vmin, u8 vmax, i16 repetition,
    i16 retour, i16 nombre`` puis les handles d'images.
    """
    base = struct.unpack_from("<h", common, 4)[0]
    if base <= 0:
        return {}
    count = struct.unpack_from("<h", common, base + 2)[0]
    offsets = struct.unpack_from("<%dh" % count, common, base + 4)
    result = {}
    for index, offset in enumerate(offsets):
        if not offset:
            continue
        start = base + offset
        directions = {}
        for direction, dir_offset in enumerate(
                struct.unpack_from("<32h", common, start)):
            if not dir_offset:
                continue
            pos = start + dir_offset
            frames = struct.unpack_from("<h", common, pos + 6)[0]
            directions[direction] = list(
                struct.unpack_from("<%dh" % frames, common, pos + 8))
        if directions:
            result[index] = directions
    return result


def object_animations(exe):
    """Retourne ``{nom: {animation: {direction: [handles]}}}`` des Active."""
    data = exe.data(0x2229)
    if data is None:
        return {}
    count = struct.unpack_from("<I", data, 0)[0]
    pos = 4
    result = {}
    for _ in range(count):
        object_type = None
        name = ""
        common = None
        while True:
            chunk_id, flags, size = struct.unpack_from("<HHI", data, pos)
            pos += 8
            payload = data[pos:pos + size]
            pos += size
            if chunk_id == 0x7F7F:
                break
            if chunk_id == 0x4444:
                object_type = struct.unpack_from(
                    "<hh", exe.decode(Chunk(chunk_id, flags, payload)), 0)[1]
            elif chunk_id == 0x4445:
                name = _utf16(exe.decode(Chunk(chunk_id, flags, payload)))
            elif chunk_id == 0x4446:
                common = (chunk_id, flags, payload)
        if object_type == 2 and common and name not in result:
            result[name] = _animations(exe.decode(Chunk(*common)))
    return result


# --- frames ---------------------------------------------------------------

def _instances(data):
    count = struct.unpack_from("<I", data, 0)[0]
    result = []
    pos = 4
    for _ in range(count):
        handle, object_info = struct.unpack_from("<HH", data, pos)
        x, y = struct.unpack_from("<ii", data, pos + 4)
        parent_type, parent_handle, layer, instance = struct.unpack_from(
            "<hhhh", data, pos + 12)
        result.append(Instance(handle, object_info, x, y, parent_type,
                               parent_handle, layer, instance))
        pos += 20
    return result


def _layers(data):
    count = struct.unpack_from("<I", data, 0)[0]
    names = []
    pos = 4
    for _ in range(count):
        pos += 4                                  # flags
        pos += 4 + 4                              # coefficients x, y
        pos += 4 + 4                              # fonds
        name = _utf16(data, pos)
        names.append(name)
        pos += (len(name) + 1) * 2
    return names


def frame_list(exe):
    """Retourne les frames (chunk 0x3333) de l'executable."""
    frames = []
    index = 0
    for chunk in exe.chunks:
        if chunk.id != 0x3333:
            continue
        frame = Frame(index)
        for chunk_id, decoded in exe.subchunks(exe.decode(chunk)):
            if chunk_id == 0x3334:
                frame.width, frame.height = struct.unpack_from("<II", decoded, 0)
                frame.background = tuple(decoded[8:12])
                frame.flags = struct.unpack_from("<I", decoded, 12)[0]
            elif chunk_id == 0x3335:
                frame.name = _utf16(decoded)
            elif chunk_id == 0x3338:
                frame.instances = _instances(decoded)
            elif chunk_id == 0x333D:
                frame.events = decoded
            elif chunk_id == 0x3341:
                frame.layers = _layers(decoded)
        frames.append(frame)
        index += 1
    return frames


# --- evenements -----------------------------------------------------------

def _expression(data, start, end):
    """Decode une suite d'expressions jusqu'au terminateur (0, 0)."""
    items = []
    pos = start
    while pos + 4 <= end:
        expr_start = pos
        object_type, number = struct.unpack_from("<hh", data, pos)
        pos += 4
        if object_type == 0 and number == 0:
            break
        size = struct.unpack_from("<h", data, pos)[0]
        pos += 2
        expr_end = expr_start + size
        if object_type in (0, -1) and number == 0:
            items.append({"type": "long",
                          "value": struct.unpack_from("<i", data, pos)[0]})
        elif object_type in (0, -1) and number == 3:
            items.append({"type": "string", "value": _utf16(data, pos, expr_end)})
        elif object_type in (0, -1) and number == 23:
            items.append({"type": "double",
                          "value": struct.unpack_from("<d", data, pos)[0]})
        elif object_type >= 2 or object_type == -7:
            info, info_list = struct.unpack_from("<Hh", data, pos)
            items.append({"type": "object", "object_type": object_type,
                          "number": number, "object_info": info,
                          "object_info_list": info_list,
                          "data": data[pos + 4:expr_end].hex()})
        else:
            items.append({"type": "raw", "object_type": object_type,
                          "number": number,
                          "data": data[pos:expr_end].hex()})
        pos = expr_end
    return items


def _parameter(data, pos):
    """Decode un parametre ; retourne ``(dict, position suivante)``."""
    start = pos
    size, code = struct.unpack_from("<hh", data, pos)
    end = start + size
    pos += 4
    kind = PARAM_TYPES.get(code, "raw")
    result = {"code": code, "type": kind}
    try:
        if kind == "short":
            result["value"] = struct.unpack_from("<h", data, pos)[0]
        elif kind == "int":
            result["value"] = struct.unpack_from("<i", data, pos)[0]
        elif kind == "string":
            result["value"] = _utf16(data, pos, end)
        elif kind == "expression":
            comparison = struct.unpack_from("<h", data, pos)[0]
            result["comparison"] = COMPARISONS.get(comparison, comparison)
            result["items"] = _expression(data, pos + 2, end)
        elif kind == "time":
            timer, loops, comparison = struct.unpack_from("<iih", data, pos)
            result.update(timer=timer, loops=loops,
                          comparison=COMPARISONS.get(comparison, comparison))
        elif kind == "every":
            delay, counter = struct.unpack_from("<ii", data, pos)
            result.update(delay=delay, counter=counter)
        elif kind == "create":
            # Position (22 octets), puis instance et objet crees, 4 octets libres.
            (parent, flags, x, y, slope, angle, direction, type_parent,
             info_list, layer) = struct.unpack_from("<Hhhhhhihhh", data, pos)
            instance, info = struct.unpack_from("<hh", data, pos + 22)
            result.update(object_info_parent=parent, flags=flags, x=x, y=y,
                          slope=slope, angle=angle, direction=direction,
                          type_parent=type_parent, object_info_list=info_list,
                          layer=layer, instance=instance, object_info=info)
        elif kind == "position":
            (parent, flags, x, y, slope, angle, direction, type_parent,
             info_list, layer) = struct.unpack_from("<Hhhhhhihhh", data, pos)
            result.update(object_info_parent=parent, flags=flags, x=x, y=y,
                          slope=slope, angle=angle, direction=direction,
                          type_parent=type_parent, object_info_list=info_list,
                          layer=layer)
        elif kind == "zone":
            x1, y1, x2, y2 = struct.unpack_from("<hhhh", data, pos)
            result.update(x1=x1, y1=y1, x2=x2, y2=y2)
        elif kind == "colour":
            result["value"] = list(data[pos:pos + 3])
        elif kind == "two_shorts":
            result["value"] = list(struct.unpack_from("<hh", data, pos))
        elif kind == "program":
            flags = struct.unpack_from("<h", data, pos)[0]
            filename = data[pos + 2:pos + 262].split(b"\0", 1)[0].decode("latin-1")
            result.update(flags=flags, filename=filename)
        elif kind == "sample":
            handle = struct.unpack_from("<h", data, pos)[0]
            result.update(handle=handle, name=_utf16(data, pos + 4, end))
        elif kind == "object_reference":
            info_list, info, object_type = struct.unpack_from("<hHh", data, pos)
            result.update(object_info_list=info_list, object_info=info,
                          object_type=object_type)
        elif kind == "value":
            result["value"] = struct.unpack_from("<h", data, pos)[0]
        elif kind == "group":
            # flags (bit 0 : inactif au depart), id, nom UTF-16, mot de passe.
            flags, group_id = struct.unpack_from("<HH", data, pos)
            result.update(flags=flags, id=group_id, inactive=bool(flags & 1),
                          name=_utf16(data, pos + 4, end))
        elif kind == "group_pointer":
            # i32 deplacement relatif, i16 identifiant du groupe vise.
            pointer, group_id = struct.unpack_from("<ih", data, pos)
            result.update(pointer=pointer, id=group_id)
        elif kind == "click":
            result.update(button=data[pos], double=data[pos + 1])
        elif kind == "key":
            result["value"] = struct.unpack_from("<H", data, pos)[0]
        else:
            result["data"] = data[pos:end].hex()
    except struct.error as error:
        result = {"code": code, "type": "raw", "error": str(error),
                  "data": data[pos:end].hex()}
    return result, end


def _event_item(data, pos, with_identifier, objects, extensions=None):
    start = pos
    size, object_type, number, info, info_list = struct.unpack_from(
        "<HhhHh", data, pos)
    pos += 10
    flags, other_flags, count, def_type = struct.unpack_from("<bbBB", data, pos)
    pos += 4
    identifier = None
    if with_identifier:
        identifier = struct.unpack_from("<h", data, pos)[0]
        pos += 2

    parameters = []
    for _ in range(count):
        parameter, pos = _parameter(data, pos)
        if objects:
            parameter = _resolve_parameter(parameter, objects)
        parameters.append(parameter)

    item = {
        "object_type": object_type,
        "object_type_name": type_name(object_type, extensions),
        "number": number,
        "object_info": info,
        "object_info_list": info_list,
        "flags": flags,
        "other_flags": other_flags,
        "definition_type": def_type,
        "identifier": identifier,
        "object_name": (objects[info].name
                        if objects and object_type >= 0 and info in objects
                        else None),
        "parameters": parameters,
    }
    return item, start + size


def _resolve_parameter(parameter, objects):
    if parameter.get("type") in ("object_reference", "create"):
        info = parameter.get("object_info")
        if parameter.get("object_type", 0) >= 0 and info in objects:
            parameter["object_name"] = objects[info].name
    elif parameter.get("type") == "expression":
        for item in parameter.get("items", []):
            if item.get("type") == "object" and item.get("object_type", -1) >= 2:
                if item.get("object_info") in objects:
                    item["object_name"] = objects[item["object_info"]].name
    return parameter


def parse_events(data, objects=None, extensions=None):
    """Decode un chunk d'evenements (0x333d ou 0x222a).

    Retourne ``{"header": {...}, "groups": [...]}``. Les identifiants de
    conditions et d'actions (``number``) sont ceux du runtime : leur nom
    depend de l'objet et n'est pas fourni par le binaire. ``extensions``
    (``{handle: nom}``) nomme les types d'extension dans ``object_type_name``.
    """
    header = {}
    groups = []
    pos = 0
    total = len(data)
    while pos + 4 <= total:
        identifier = data[pos:pos + 4]
        pos += 4
        if identifier == b"ER>>":
            (max_objects, max_object_info,
             players) = struct.unpack_from("<hhh", data, pos)
            pos += 6
            condition_counts = list(struct.unpack_from("<17h", data, pos))
            pos += 34
            qualifiers = struct.unpack_from("<h", data, pos)[0]
            pos += 2 + qualifiers * 4
            header = {
                "max_objects": max_objects,
                "max_object_info": max_object_info,
                "players": players,
                "condition_counts": condition_counts,
                "qualifiers": qualifiers,
            }
        elif identifier == b"ERes":
            pos += 4
        elif identifier == b"ERev":
            size = struct.unpack_from("<I", data, pos)[0]
            pos += 4
            end = pos + size
            while pos < end:
                start = pos
                _, conditions, actions = struct.unpack_from("<hBB", data, pos)
                pos += 4
                flags = struct.unpack_from("<H", data, pos)[0]
                pos += 2
                line = struct.unpack_from("<h", data, pos)[0]
                pos += 10                          # ligne + restrictions
                conds = []
                acts = []
                for index in range(conditions + actions):
                    item, pos = _event_item(data, pos, index < conditions,
                                            objects, extensions)
                    (conds if index < conditions else acts).append(item)
                groups.append({
                    "offset": start,
                    "length": pos - start,
                    "flags": flags,
                    "line": line,
                    "conditions": conds,
                    "actions": acts,
                })
        elif identifier == b"ERop":
            pos += 4
        elif identifier == b"<<ER":
            break
        else:
            raise ValueError("identifiant d'evenement inconnu %r a %d"
                             % (identifier, pos - 4))
    return {"header": header, "groups": groups}
