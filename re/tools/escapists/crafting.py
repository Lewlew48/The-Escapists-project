"""Base d'objets et recettes d'artisanat jouables.

Les recettes sont dans le champ ``Craft`` de ``items_<lang>.dat`` :
``<intelligence>_<ingredient>, <ingredient> x2, ...``. Les ingredients sont
designes par leur **nom affiche** dans la meme langue, avec quelques
incoherences des fichiers d'origine (noms anglais ou espagnols oublies dans la
traduction, alternative « Peigne / Brosse a dents », « Ne importe quelle
tenue »). On les resout ici en identifiants d'objets.
"""

import re

from . import gamedata

# Noms d'ingredients qui ne correspondent a aucun ``Name`` de la langue
# (traductions oubliees dans les fichiers du jeu) -> identifiants d'objets.
ALIASES = {
    "timber": [12], "madera": [12], "bedsheet": [69], "bed sheet": [69],
    "papier aluminium": [100], "foil": [100],
    "peigne / brosse à dents": [17, 96], "comb / toothbrush": [17, 96],
    "wad of putty": [53], "putty": [53], "overalls": [38],
    "chocolate": [46], "metal sheet": [76], "sheet metal": [76],
    "rope": [44], "toilet paper": [47], "super glue": [51], "ink": [36],
    "duct tape": [13], "bleach": [37], "floss": [158],
    "talcum powder": [52], "toothpaste": [45],
}
ANY_OUTFIT = ("ne importe quelle tenue", "any outfit")
COUNT = re.compile(r"^(.*?)\s*x\s*(\d+)$")


def _flag(value):
    try:
        return int(str(value).strip() or 0)
    except ValueError:
        return 0


def load(game_root, lang="fre"):
    """Rend ``{"items": [...], "recipes": [...]}`` pour la page de jeu."""
    raw = gamedata.load_items(game_root, lang)
    names = {}
    for item in raw:
        names.setdefault(item.get("Name", "").strip().lower(), item["id"])
    outfits = [item["id"] for item in raw if "Outfit" in item]

    items = []
    for item in raw:
        entry = {"id": item["id"], "name": item.get("Name", "").strip(),
                 "info": item.get("Info", "").strip()}
        if "Found" in item:
            entry["found"] = item["Found"].strip()
        for field in ("Illegal", "Desk", "Gift", "Decay", "Buy",
                      "Weapon", "Outfit", "Chipping", "Digging", "Cutting",
                      "Unscrewing", "FAT", "HP", "CamDis", "NPC_carry", "NPC_Carry"):
            if field in item:
                entry[field.lower()] = _flag(item[field]) or 1 \
                    if field.startswith("NPC") else _flag(item[field])
        items.append(entry)

    recipes = []
    for item in raw:
        craft = item.get("Craft")
        if not craft:
            continue
        level, _, rest = craft.partition("_")
        ingredients = []
        for part in rest.split(","):
            part = part.strip()
            if not part:
                continue
            match = COUNT.match(part)
            name, count = (match.group(1), int(match.group(2))) if match else (part, 1)
            key = name.strip().lower()
            if key in ANY_OUTFIT:
                ids = outfits
            elif key in names:
                ids = [names[key]]
            else:
                ids = ALIASES.get(key)
            if not ids:
                raise ValueError("ingredient inconnu %r (objet %d)" % (name, item["id"]))
            ingredients.append({"any": ids, "count": count, "label": name.strip()})
        recipes.append({"result": item["id"], "intellect": _flag(level),
                        "ingredients": ingredients})
    return {"items": items, "recipes": recipes}
