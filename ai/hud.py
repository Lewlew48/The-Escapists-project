"""Lecture de ce que le jeu affiche (HUD) sans service externe.

Les chiffres sont reconnus en comparant les glyphes de l'écran à ceux de la
police du jeu (Data/fonts/Escapists.ttf) : segmentation par projection, puis
plus proche voisin. Sert à lire l'horloge du jeu (heure/jour) pour construire
la récompense et l'état fourni au réseau.
"""

import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import config

GLYPH_W, GLYPH_H = 10, 14
CLOCK_STRIP = float(os.environ.get("HUD_CLOCK_STRIP", "0.22"))
THRESHOLD = int(os.environ.get("HUD_THRESHOLD", "150"))


def _build_templates() -> dict:
    """Glyphes 0-9 rendus avec la police du jeu, normalisés en 10x14."""
    templates = {}
    try:
        font = ImageFont.truetype(str(config.FONT_PATH), 18)
    except OSError:
        return templates
    for char in "0123456789":
        canvas = Image.new("L", (48, 48), 0)
        ImageDraw.Draw(canvas).text((4, 4), char, fill=255, font=font)
        box = canvas.getbbox()
        if not box:
            continue
        glyph = canvas.crop(box).resize((GLYPH_W, GLYPH_H), Image.BILINEAR)
        templates[char] = np.asarray(glyph, dtype=np.float32) / 255.0
    return templates


def _columns(binary: np.ndarray) -> list:
    """Découpe une bande binaire en colonnes de glyphes."""
    ink = binary.sum(axis=0)
    runs, start = [], None
    for index, value in enumerate(ink):
        if value > 0 and start is None:
            start = index
        elif value == 0 and start is not None:
            runs.append((start, index))
            start = None
    if start is not None:
        runs.append((start, len(ink)))
    return runs


def _bands(binary: np.ndarray) -> list:
    """Bandes horizontales contenant du texte."""
    ink = binary.sum(axis=1)
    runs, start = [], None
    for index, value in enumerate(ink):
        if value > 0 and start is None:
            start = index
        elif value == 0 and start is not None:
            runs.append((start, index))
            start = None
    if start is not None:
        runs.append((start, len(ink)))
    return runs


class HudReader:
    def __init__(self):
        self.templates = _build_templates()
        self.last = {}

    # -- reconnaissance ---------------------------------------------------
    def _classify(self, patch: np.ndarray):
        best, best_error = None, 1e9
        for char, template in self.templates.items():
            error = float(np.mean((patch - template) ** 2))
            if error < best_error:
                best, best_error = char, error
        return best, max(0.0, 1.0 - best_error)

    def read_digits(self, binary: np.ndarray) -> list:
        """Bande binaire → liste de (chiffres, confiance) par groupe de texte."""
        if not self.templates:
            return []
        glyphs = []          # (x0, x1, caractère, confiance)
        for x0, x1 in _columns(binary):
            if x1 - x0 < 2 or x1 - x0 > 26:
                continue
            column = binary[:, x0:x1]
            rows = np.where(column.sum(axis=1) > 0)[0]
            if rows.size == 0:
                continue
            patch = column[rows[0]:rows[-1] + 1, :]
            glyph = Image.fromarray((patch * 255).astype(np.uint8)).resize(
                (GLYPH_W, GLYPH_H), Image.BILINEAR)
            char, score = self._classify(np.asarray(glyph, dtype=np.float32) / 255.0)
            glyphs.append((x0, x1, char if score >= 0.35 else " ", score))

        # Regroupe les glyphes proches : un nombre, puis un grand blanc, puis un
        # autre texte (argent, jour...) = deux groupes distincts.
        clusters, current, previous_end = [], [], None
        for glyph in glyphs:
            if previous_end is not None and glyph[0] - previous_end > 8:
                clusters.append(current)
                current = []
            current.append(glyph)
            previous_end = glyph[1]
        if current:
            clusters.append(current)

        results = []
        for cluster in clusters:
            digits = "".join(g[2] for g in cluster).replace(" ", "")
            scores = [g[3] for g in cluster if g[2] != " "]
            results.append((digits, float(np.mean(scores)) if scores else 0.0))
        return results

    def _scan(self, image: Image.Image, fraction: float):
        """Cherche un groupe de 3-4 chiffres dans une bande de l'image."""
        strip = image.crop((0, 0, image.width, max(1, int(image.height * fraction))))
        pixels = np.asarray(strip, dtype=np.int16)
        best = None
        # Texte clair sur fond sombre, ou l'inverse selon le menu du jeu.
        for binary in ((pixels > THRESHOLD), (pixels < 255 - THRESHOLD)):
            mask = binary.astype(np.uint8)
            for y0, y1 in _bands(mask):
                if y1 - y0 < 6 or y1 - y0 > 40:
                    continue
                for digits, score in self.read_digits(mask[y0:y1, :]):
                    if len(digits) < 3 or len(digits) > 4:
                        continue
                    if best is None or score > best[1]:
                        best = (digits, score)
        return best

    def read_clock(self, image: Image.Image):
        """Heure du jeu (minutes depuis minuit) ou None si illisible."""
        best = self._scan(image, CLOCK_STRIP)
        if best is None or best[1] < 0.6:
            # Repli : le HUD n'est pas forcément en haut de l'écran.
            best = self._scan(image, 1.0)
        if best is None or best[1] < 0.6:
            return None
        text = best[0]
        if len(text) == 3:
            text = "0" + text
        hour, minute = int(text[:2]), int(text[2:])
        if hour > 23 or minute > 59:
            return None
        return hour * 60 + minute

    # -- vecteur d'état ---------------------------------------------------
    def read(self, image: Image.Image) -> np.ndarray:
        """Vecteur HUD_DIM : heure normalisée, minute, puis placeholders."""
        image = image.convert("L")       # la reconnaissance lit des niveaux de gris
        vector = np.zeros(config.HUD_DIM, dtype=np.float32)
        clock = self.read_clock(image)
        self.last = {"clock": clock}
        if clock is not None:
            vector[0] = (clock // 60) / 24.0
            vector[1] = (clock % 60) / 60.0
        # Occupation de l'écran : un menu ouvert masque le jeu.
        small = np.asarray(image.resize((32, 32)), dtype=np.float32) / 255.0
        vector[2] = float(small.mean())
        vector[3] = float(small.std())
        return vector
