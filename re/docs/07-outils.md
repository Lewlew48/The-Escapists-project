# 07 — Outillage

L'outillage est en Python 3.9+, sans dependance sauf Pillow pour le rendu PNG.
Il vit dans `re/tools/` et s'utilise depuis ce dossier.

## Installation

```bash
cd re/tools
pip install -r ../requirements.txt      # Pillow, uniquement pour render
```

## Ligne de commande

```bash
python -m escapists maps                          # tableau des 18 cartes
python -m escapists map tutorial --json           # structure complete d'une carte
python -m escapists map tutorial --out map.json   # vers un fichier
python -m escapists render tutorial --zones       # PNG 1536x1488, zones en magenta
python -m escapists render EA --layer Roof --out EA-toit.png
python -m escapists decrypt Data/Maps/EA.map --out EA.txt
python -m escapists encrypt EA.txt --out EA.map
python -m escapists texts fre --json
python -m escapists items fre --json
python -m escapists speech eng --json
python -m escapists objects                       # registre des 103 objets
```

`--game-root` (defaut : la racine du depot) permet de pointer vers une autre
installation du jeu.

## Modules

| Module | Role |
| --- | --- |
| `escapists.blowfish` | Blowfish autonome, blocs little-endian |
| `escapists.blowfish_tables` | P-array et S-boxes (constantes de pi, generees) |
| `escapists.crypto` | cle `mothking`, dechiffrement/chiffrement de fichiers |
| `escapists.inifile` | dialecte INI du jeu, detection d'encodage |
| `escapists.maps` | `GameMap` : info, jobs, zones, perimetre, objets, couches |
| `escapists.gamedata` | `data_*`, `items_*`, `speech_*`, `val.dat` |
| `escapists.objects` | registre `re/data/objects.json` |
| `escapists.render` | rendu PNG d'une carte (sol + tuiles + zones) |
| `escapists.cli` | sous-commandes `python -m escapists` |

## Exemple

```python
import sys
sys.path.insert(0, "re/tools")

from escapists import maps, render

carte = maps.GameMap.load("Data/Maps/alca.map")
print(carte.info["MapName"], carte.width, "x", carte.height)
print(len(carte.objects), "objets,", len(carte.zones), "zones")

render.save_png(render.render_map(carte, ".", zones=True), "alca.png")
```

## Verification

Les commandes ci-dessus ont ete passees sur les fichiers du depot :

* `maps` : les 18 cartes se dechiffrent, se parsent et affichent leur taille et
  leur nombre d'objets ;
* `render` : `tutorial` produit un PNG de 1536 x 1488 (96 x 93 tuiles de 16 px)
  ou les murs, cellules et couloirs se lisent correctement ;
* `decrypt` / `encrypt` : les 18 cartes reviennent **a l'octet pres** apres un
  chargement puis une sauvegarde sans modification (le texte d'origine est
  restitue tel quel : doublons de cles, lignes vides et espaces de fin
  compris) ; apres une modification, le texte est regenere, ce qui normalise
  ces cas particuliers ;
* `items`, `texts`, `speech` : les 7 langues se chargent (cp1252 et UTF-16LE) ;
* `objects` : les 103 identifiants sont resolus dans les cartes.

## Ajouter une carte

1. Deposer le `.map` dans `Data/Maps/` ;
2. `python -m escapists map <nom>` pour verifier qu'il se dechiffre ;
3. `python -m escapists render <nom>` pour controler visuellement.

Le chargeur attend un fichier chiffre (voir `02-chiffrement.md`) : pour partir
d'un texte en clair, il faut le repasser par `python -m escapists encrypt`.
