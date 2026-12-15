"""Rendu d'une carte en PNG (necessite Pillow).

Le sol vient de ``Data/images/ground_<Floor>.gif`` (GIF en clair, 1500x1500,
pose a l'origine puis repete comme dans le jeu). Les murs et objets de decor
viennent de l'atlas ``Data/images/tiles_<Tileset>.gif`` (GIF **chiffre**,
64x400, soit 4 colonnes x 25 rangees de tuiles de 16x16). L'atlas se lit
**en colonnes** : la tuile ``n`` (1..100) occupe la cellule
``(n-1)//25`` en abscisse et ``(n-1)%25`` en ordonnee.

Le rendu sert de verification du reverse engineering : si les tuiles tombent
juste, le format est compris.
"""

import os
from io import BytesIO

from . import crypto

TILE = 16
ATLAS_ROWS = 25

# Couleur de transparence du jeu (rose fluo). Les GIF deposes la gardent en
# dur, sans index transparent exploitable : sans ce nettoyage, elle s'affiche.
KEY_COLOR = (240, 0, 255)


def _resource(game_root, name: str) -> str:
    """Chemin d'une image, avec repli sur ``perks`` comme le jeu.

    Deux cartes referencent un tileset qui n'est pas livre : ``BC`` demande
    ``lake`` et ``SS`` demande ``santa``.
    """
    path = "%s/Data/images/%s" % (game_root, name)
    if not os.path.exists(path):
        prefix = name.split("_", 1)[0]
        path = "%s/Data/images/%s_perks.gif" % (game_root, prefix)
    return path


def _clear_key_color(image):
    """Rend transparente la couleur de transparence du jeu."""
    from PIL import Image, ImageChops

    solid = Image.new("RGB", image.size, KEY_COLOR)
    red, green, blue = ImageChops.difference(image.convert("RGB"), solid).split()
    spread = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    alpha = spread.point(lambda value: 0 if value == 0 else 255)
    image.putalpha(ImageChops.multiply(image.getchannel("A"), alpha))
    return image


def _open_atlas(path):
    from PIL import Image

    with open(path, "rb") as handle:
        data = handle.read()
    if not data.startswith(b"GIF89a"):
        data = crypto.decrypt(data)
    return _clear_key_color(Image.open(BytesIO(data)).convert("RGBA"))


def render_map(game_map, game_root, layer: str = "Tiles", zones: bool = False,
               base: str = None):
    """Rend une carte et retourne une image Pillow RGBA.

    ``base`` dessine d'abord une couche de fond (les murs, par exemple) pour
    superposer les gaines ou le toit au decor.
    """
    from PIL import Image, ImageDraw

    width = game_map.width * TILE
    height = game_map.height * TILE

    floor_path = _resource(game_root, "ground_%s.gif" % game_map.floor)
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 255))
    ground = _clear_key_color(Image.open(floor_path).convert("RGBA"))
    for y in range(0, height, ground.height):
        for x in range(0, width, ground.width):
            canvas.alpha_composite(ground, (x, y))

    atlas = _open_atlas(_resource(game_root, "tiles_%s.gif" % game_map.tileset))

    layers = [base, layer] if base and base != layer else [layer]
    for name in layers:
        for y, row in enumerate(game_map.layers[name]):
            for x, tile in enumerate(row):
                if not tile:
                    continue
                index = tile - 1
                column = index // ATLAS_ROWS
                line = index % ATLAS_ROWS
                cell = atlas.crop((column * TILE, line * TILE,
                                   column * TILE + TILE, line * TILE + TILE))
                canvas.alpha_composite(cell, (x * TILE, y * TILE))

    if zones:
        draw = ImageDraw.Draw(canvas)
        for name, rect in game_map.zones.items():
            if rect:
                draw.rectangle(rect, outline=(255, 0, 255, 255), width=2)
                draw.text((rect[0] + 2, rect[1] + 2), name, fill=(255, 0, 255, 255))

    return canvas


def save_png(image, path) -> None:
    image.save(path)
