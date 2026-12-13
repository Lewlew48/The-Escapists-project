"""Ecriture PNG minimale (RGBA 8 bits), sans dependance.

Suffit a extraire les images de l'executable sans Pillow : un seul type de
filtre (``None``) et une compression zlib standard.
"""

import struct
import zlib


def _chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def to_png(width, height, rgba):
    """Retourne les octets d'un PNG RGBA (``rgba`` = width*height*4 octets)."""
    if len(rgba) != width * height * 4:
        raise ValueError("taille RGBA incoherente : %d octets pour %dx%d"
                         % (len(rgba), width, height))
    stride = width * 4
    raw = bytearray()
    for y in range(height):
        raw.append(0)                       # filtre None
        raw += rgba[y * stride:(y + 1) * stride]
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + _chunk(b"IHDR", header)
            + _chunk(b"IDAT", zlib.compress(bytes(raw), 6))
            + _chunk(b"IEND", b""))


def write(path, width, height, rgba):
    """Ecrit un PNG RGBA sur disque."""
    with open(path, "wb") as handle:
        handle.write(to_png(width, height, rgba))
