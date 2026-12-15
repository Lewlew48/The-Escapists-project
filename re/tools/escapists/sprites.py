"""Sprites du jeu extraits de l'executable (banque d'images + animations).

Les icones d'objets et les personnages ne sont pas dans ``Data/`` : ce sont
des objets Active de l'executable. Leurs animations (chunk ``Object Common``)
pointent vers des handles de la banque d'images 0x6666. On regroupe les
images utiles dans un seul atlas PNG et on decrit les animations en JSON.

* ``Items_HUD`` : une image par objet, ``id = rang * 32 + direction`` ou
  ``rang`` est la position de l'animation parmi celles presentes (0, 1, 2,
  5, 6...) ; ``id`` est la section de ``items_<lang>.dat`` ;
* ``Player_0`` a ``Player_8`` : corps et tete du joueur (9 apparences) ;
* ``Inmate``, ``Inmate 2`` a ``Inmate 11`` : apparences des detenus ;
* ``Guard`` : gardien ; ``Outfit - *`` : tenues portees par-dessus le corps.
"""

from io import BytesIO
from pathlib import Path

from . import mmf2
from .exe import Executable

ITEMS = "Items_HUD"
CHARACTERS = (["Player_%d" % index for index in range(9)] + ["Inmate"] +
              ["Inmate %d" % index for index in range(2, 12)] +
              ["Guard", "Outfit - Inmate", "Outfit - Guard", "Outfit - Overalls",
               "Outfit - POW"] +
              # Objets du decor et reperes du didacticiel (frame « tutorial »).
              ["Desks", "Bed - Player", "Bed - NPC", "Toilet 2", "Vent Cover",
               "Door - Cell", "Door - Outside", "Dig Hole", "TutArrow",
               "TutArrow 2", "Dest Arrow", "Icons"])
EXE_NAMES = ("TheEscapists_eur.exe", "TheEscapists.exe")

_CACHE = {}


def find_exe(game_root):
    for name in EXE_NAMES:
        path = Path(game_root, name)
        if path.exists():
            return path
    raise FileNotFoundError("executable du jeu introuvable dans %s" % game_root)


def _pack(images, handles):
    """Range les images sur des etageres ; rend ``(taille, {handle: rect})``."""
    width = 512
    x = y = shelf = 0
    rects = {}
    for handle in sorted(handles, key=lambda h: -images[h].height):
        image = images[handle]
        if x + image.width > width:
            x, y, shelf = 0, y + shelf, 0
        rects[handle] = (x, y)
        x += image.width
        shelf = max(shelf, image.height)
    return (width, y + shelf), rects


def build(game_root):
    """Rend ``(png, description)`` ; le resultat est garde en memoire."""
    key = str(game_root)
    if key in _CACHE:
        return _CACHE[key]
    from PIL import Image

    exe = Executable.load(find_exe(game_root))
    animations = mmf2.object_animations(exe)
    images = {image.handle: image for image in mmf2.image_bank(exe)}

    wanted = [ITEMS] + [name for name in CHARACTERS if name in animations]
    handles = {handle for name in wanted
               for directions in animations[name].values()
               for frames in directions.values()
               for handle in frames if handle in images}
    size, rects = _pack(images, handles)
    atlas = Image.new("RGBA", size, (0, 0, 0, 0))
    frames = {}
    for handle, (x, y) in rects.items():
        image = images[handle]
        atlas.paste(Image.frombytes("RGBA", (image.width, image.height),
                                    image.rgba()), (x, y))
        frames[handle] = [x, y, image.width, image.height,
                          image.hotspot[0], image.hotspot[1]]

    # Les animations 3 et 4 (Apparition/Disparition, reservees par MMF2) sont
    # absentes : l'identifiant suit le rang des animations presentes.
    items = {}
    for rank, anim in enumerate(sorted(animations[ITEMS])):
        for direction, handles_ in animations[ITEMS][anim].items():
            if handles_ and handles_[0] in frames:
                items[rank * 32 + direction] = handles_[0]
    characters = {
        name: {anim: {direction: [h for h in handles_ if h in frames]
                      for direction, handles_ in directions.items()}
               for anim, directions in animations[name].items()}
        for name in wanted[1:]}

    buffer = BytesIO()
    atlas.save(buffer, format="PNG")
    description = {"atlas": "/sprites.png", "frames": frames,
                   "items": items, "characters": characters}
    _CACHE[key] = (buffer.getvalue(), description)
    return _CACHE[key]
