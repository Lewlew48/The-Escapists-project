"""Blowfish en mode ECB sans padding, dans la variante utilisee par The Escapists.

Le jeu chiffre ses cartes et ses atlas de tuiles avec ``Blowfish/ECB/NoPadding``
et la cle ``mothking``. Particularite : chaque bloc de 8 octets est lu comme
deux mots de 32 bits **little-endian** (la variante « blowfish-compat » de
mcrypt), alors que l'implementation de reference lit du big-endian. Le
calendrier de cle reste, lui, le calendrier standard.

L'implementation ci-dessous est autonome (aucune dependance) et reproduit
exactement ce comportement : ``little_endian_blocks=True``.
"""

from .blowfish_tables import P_INIT, S_INIT

MASK = 0xFFFFFFFF


class Blowfish:
    """Blowfish ECB sur des blocs de 8 octets.

    :param key: cle de 4 a 56 octets.
    :param little_endian_blocks: lecture little-endian des mots du bloc
        (necessaire pour The Escapists).
    """

    def __init__(self, key: bytes, little_endian_blocks: bool = True):
        if not 4 <= len(key) <= 56:
            raise ValueError("cle Blowfish de 4 a 56 octets attendue")
        self.le = little_endian_blocks
        self.P = list(P_INIT)
        self.S = [list(box) for box in S_INIT]
        self._expand_key(key)

    # -- calendrier de cle -------------------------------------------------
    def _expand_key(self, key: bytes) -> None:
        words = []
        for i in range(0, len(key) - len(key) % 4, 4):
            words.append(int.from_bytes(key[i:i + 4], "big"))
        if len(key) % 4:
            words.append(int.from_bytes(key[len(key) - len(key) % 4:], "big"))

        j = 0
        for i in range(18):
            self.P[i] ^= words[j]
            j = (j + 1) % len(words)

        left = right = 0
        for i in range(0, 18, 2):
            left, right = self._encrypt_words(left, right)
            self.P[i], self.P[i + 1] = left, right

        for box in range(4):
            for i in range(0, 256, 2):
                left, right = self._encrypt_words(left, right)
                self.S[box][i], self.S[box][i + 1] = left, right

    # -- primitives --------------------------------------------------------
    def _f(self, x: int) -> int:
        s0, s1, s2, s3 = self.S
        return ((((s0[x >> 24] + s1[(x >> 16) & 0xFF]) & MASK)
                 ^ s2[(x >> 8) & 0xFF]) + s3[x & 0xFF]) & MASK

    def _encrypt_words(self, left: int, right: int):
        p = self.P
        for i in range(16):
            left ^= p[i]
            right ^= self._f(left)
            left, right = right, left
        left, right = right, left
        right ^= p[16]
        left ^= p[17]
        return left & MASK, right & MASK

    def _decrypt_words(self, left: int, right: int):
        p = self.P
        for i in range(17, 1, -1):
            left ^= p[i]
            right ^= self._f(left)
            left, right = right, left
        left, right = right, left
        right ^= p[1]
        left ^= p[0]
        return left & MASK, right & MASK

    # -- blocs -------------------------------------------------------------
    def _split(self, block: bytes):
        order = "little" if self.le else "big"
        return (int.from_bytes(block[0:4], order),
                int.from_bytes(block[4:8], order))

    def _join(self, left: int, right: int) -> bytes:
        order = "little" if self.le else "big"
        return left.to_bytes(4, order) + right.to_bytes(4, order)

    def encrypt_block(self, block: bytes) -> bytes:
        return self._join(*self._encrypt_words(*self._split(block)))

    def decrypt_block(self, block: bytes) -> bytes:
        return self._join(*self._decrypt_words(*self._split(block)))

    # -- flux --------------------------------------------------------------
    def encrypt(self, data: bytes) -> bytes:
        return b"".join(self.encrypt_block(data[i:i + 8])
                        for i in range(0, len(data) - len(data) % 8, 8))

    def decrypt(self, data: bytes) -> bytes:
        return b"".join(self.decrypt_block(data[i:i + 8])
                        for i in range(0, len(data) - len(data) % 8, 8))
