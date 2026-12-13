"""Chiffrement des ressources de The Escapists (Blowfish ECB, cle « mothking »).

Deux familles de fichiers sont chiffrees dans le jeu :

* les cartes ``Data/Maps/*.map`` (texte INI complet) ;
* les atlas de tuiles ``Data/images/tiles_*.gif`` (un GIF en clair une fois
  dechiffre).

Les autres ressources (``ground_*.gif``, ``Music/*.ogg``, ``*.dat``) sont en
clair.
"""

from .blowfish import Blowfish

KEY = b"mothking"
BLOCK_SIZE = 8


def decrypt(data: bytes, key: bytes = KEY) -> bytes:
    """Dechiffre un bloc de donnees ; les octets nuls de fin sont retires.

    Le jeu chiffre le contenu padde a un multiple de 8 octets, donc le
    dechiffrement rend le texte suivi de ``\\x00`` de remplissage.
    """
    if len(data) % BLOCK_SIZE:
        raise ValueError("taille non multiple de 8 octets : %d" % len(data))
    return Blowfish(key).decrypt(data).rstrip(b"\x00")


def encrypt(data: bytes, key: bytes = KEY) -> bytes:
    """Chiffre un contenu ; le remplissage est fait avec des octets nuls."""
    if len(data) % BLOCK_SIZE:
        data += b"\x00" * (BLOCK_SIZE - len(data) % BLOCK_SIZE)
    return Blowfish(key).encrypt(data)


def decrypt_file(path, out=None) -> bytes:
    with open(path, "rb") as handle:
        data = decrypt(handle.read())
    if out is not None:
        with open(out, "wb") as handle:
            handle.write(data)
    return data


def encrypt_file(path, out=None) -> bytes:
    with open(path, "rb") as handle:
        data = encrypt(handle.read())
    if out is not None:
        with open(out, "wb") as handle:
            handle.write(data)
    return data


def is_encrypted_gif(path) -> bool:
    """Vrai si le fichier est un GIF chiffre (donc a dechiffrer avant usage)."""
    with open(path, "rb") as handle:
        return handle.read(6) != b"GIF89a"
