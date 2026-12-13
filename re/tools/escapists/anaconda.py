"""Transformation « Anaconda » de Clickteam Fusion 2.5.

Les chunks marques ``flags == 3`` dans un executable MMF2 sont passes dans un
chiffreur maison de Clickteam, surnomme Anaconda (le nom du projet qui l'a
documente). La cle n'est pas stockee : elle se **derive** des metadonnees du
jeu (nom de l'application, auteur, copyright, chemin du projet ``.mfa``) et de
la version du runtime (``build``).

La sortie de :func:`decode` est le contenu clair du chunk (souvent une banque
zlib). Le meme algorithme sert a *chiffrer* : il suffit de reappliquer
:func:`transform` a un tampon clair.

Verifie sur ``TheEscapists_eur.exe`` (build 286) et ``Editor/editor_eur.exe``
(build 284) : les 12 frames de chaque executable se lisent sans erreur.
"""

import struct
import zlib

# Graine du melange de cle.
TRANS_START = 54


def transform_part(data):
    """Compacte une chaine UTF-16LE en supprimant les octets nuls.

    ``b'T\\x00h\\x00e\\x00'`` devient ``b'The'`` : c'est la forme sous
    laquelle Anaconda attend les metadonnees.
    """
    out = bytearray()
    for i in range(0, len(data) - 1, 2):
        value = data[i] | (data[i + 1] << 8)
        if value & 0xFF:
            out.append(value & 0xFF)
        value >>= 8
        if value:
            out.append(value)
    return bytes(out)


def _prepare(buffer, length):
    """Melange la cle en place ; ``length`` est sa longueur utile.

    Les octets sont traites par paires, puis un octet isole quand la longueur
    est paire ; le dernier octet ecrit est une somme de controle.
    """
    seed = TRANS_START
    a = seed
    checksum_a = 0
    checksum_b = 0
    checksum_c = seed
    position = 0
    covered = 0

    pairs = ((length - 1) >> 1) + 1 if length >= 1 else 0
    covered = pairs * 2
    for _ in range(pairs):
        key = ((a >> 1) + (a << 7)) & 0xFF
        buffer[position] ^= key
        checksum_a = (checksum_a + buffer[position] * ((key & 1) + 2)) & 0xFF
        a = ((key >> 1) + (key << 7)) & 0xFF
        buffer[position + 1] ^= a
        checksum_b = (checksum_b + buffer[position + 1] * ((a & 1) + 2)) & 0xFF
        position += 2

    if covered < length + 1:
        key = ((a >> 1) + (a << 7)) & 0xFF
        buffer[position] ^= key
        checksum_c = (buffer[position] * ((key & 1) + 2) + TRANS_START) & 0xFF
        position += 1

    buffer[position] = (checksum_c + checksum_a + checksum_b) & 0xFF


def make_key(editor, name, copyright, build):
    """Construit la cle de 256 octets a partir des metadonnees.

    ``editor`` est le chemin du projet ``.mfa`` (chunk 0x222e), ``name`` le nom
    de l'application (0x2224), ``copyright`` le copyright (0x223b).
    """
    parts = [editor.encode("utf-16-le"),
             name.encode("utf-16-le"),
             copyright.encode("utf-16-le")]
    parts = [transform_part(part) for part in parts]
    if build > 285:
        raw = parts[1] + parts[2] + parts[0]   # nom, copyright, editeur
    else:
        raw = parts[0] + parts[1] + parts[2]   # editeur, nom, copyright

    length = min(len(raw), 128)
    raw = raw[:128]
    key = bytearray(raw + b"\0" * (256 - len(raw)))
    _prepare(key, length)
    return bytes(key)


def _init_table(table, key):
    """Initialise la table de 256 octets utilisee par :func:`transform`."""
    for i in range(256):
        table[i] = i
    table[256] = 0
    table[257] = 0

    seed = TRANS_START
    a = seed
    b = seed
    value = 0
    offset = 0
    index = 0
    first = True

    while True:
        a = ((a << 7) + (a >> 1)) & 0xFF
        keep = first
        if first:
            b = (b + ((a & 1) + 2) * key[offset]) & 0xFF
        mixed = a ^ key[offset]
        if a == key[offset]:
            if keep:
                pass  # le drapeau calcule ici n'est jamais relu
            a = ((seed >> 1) + (seed << 7)) & 0xFF
            offset = 0
            first = False
            mixed = a ^ key[0]
        current = table[index]
        value = (mixed + current + value) & 0xFF
        table[index] = table[value]
        offset += 1
        table[value] = current
        index += 1
        if index >= 256:
            break


def transform(data, key):
    """Applique le flot Anaconda a ``data`` (bytearray, modifie en place)."""
    table = [0] * 258
    _init_table(table, key)
    a = table[256]
    b = table[257]
    count = 0
    total = len(data)
    if total <= 0:
        return

    while True:
        a = (a + 1) & 0xFF
        count += 1
        current = table[a]
        slot = (current + b) & 0xFF
        other = table[slot]
        table[a] = other
        table[slot] = current
        data[count - 1] ^= table[(current + other) & 0xFF] & 0xFF
        if count >= total:
            break
        b = slot

    table[257] = slot
    table[256] = a


def decode(payload, chunk_id, build, key):
    """Dechiffre et decompresse un chunk ``flags == 3``.

    ``payload`` contient un entete de 4 octets puis le flux Anaconda ; le
    resultat clair commence par la taille compressee (4 octets) suivie d'un
    flux zlib.
    """
    if len(payload) < 4:
        raise ValueError("chunk 0x%04x trop court" % chunk_id)
    data = bytearray(payload[4:])
    if (chunk_id & 1) and build > 285:
        data[0] ^= (chunk_id & 0xFF) ^ ((chunk_id >> 8) & 0xFF)
    transform(data, key)
    size = struct.unpack_from("<I", data, 0)[0]
    return zlib.decompress(bytes(data[4:4 + size]))
