# 07 — Outillage

L'outillage est en Python 3.9+, sans dependance sauf Pillow pour le rendu PNG
des cartes. Il vit dans `re/tools/` et s'utilise depuis ce dossier.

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
python -m escapists val                           # empreintes de val.dat par langue

python -m escapists exe info                      # metadonnees + chunks de l'exe
python -m escapists exe images --out images       # 3 962 PNG
python -m escapists exe sounds --out sons         # 25 WAV + 1 OGG
python -m escapists exe objects                   # 774 objets (frame items)
python -m escapists exe extensions                # 35 extensions (.mfx)
python -m escapists exe frames                    # 12 frames, tailles, groupes
python -m escapists exe events game --limit 10    # conditions/actions de « game »
python -m escapists exe events title_screen --out titre.json
python -m escapists exe instances game            # 607 instances placees
python -m escapists exe dump --out extrait        # tout : images, sons, JSON
python -m escapists exe info --exe Editor/editor_eur.exe
```

`--game-root` (defaut : la racine du depot) permet de pointer vers une autre
installation du jeu.

## Mode jeu

`python -m escapists serve --port 3000` sert aussi une page jouable sur
`/jeu` (lien « jouer » depuis la galerie de cartes). Elle reconstruit une
session a partir des seules donnees du jeu :

* le decor est le rendu `Tiles` de la carte (sols, murs, mobilier) ;
* les portes, lits, tables, douches, gaines et autres objets viennent de la
  section `[Objects]` ; les waypoints `AI_WP_GUARD_*` et
  `AI_WP_PRISONER_*` servent de points de depart aux PNJ ;
* les zones nommees de `[Zones]` donnent le lieu affiche en haut de l'ecran ;
* la grille de collision est recalculee par `escapists.world` : les fichiers
  ne contiennent pas de masque de collision, on mesure donc la luminance du
  rendu case par case (seuil 110). Le seuil a ete cale en verifiant que les
  zones de la carte restent atteignables ;
* l'heure, la journee et la routine affichee sont une reconstruction, pas une
  donnee du jeu.

`GET /api/world?name=<carte>` renvoie le monde complet (grille de collision,
objets, zones, spawn, PNJ) et le PNG de fond. Le mode jeu ne reproduit pas le
moteur du jeu : l'IA des gardiens, les routines, l'inventaire, l'artisanat et
l'evasion ne sont pas dans les fichiers de donnees.

## Modules

| Module | Role |
| --- | --- |
| `escapists.blowfish` | Blowfish autonome, blocs little-endian |
| `escapists.blowfish_tables` | P-array et S-boxes (constantes de pi, generees) |
| `escapists.crypto` | cle `mothking`, dechiffrement/chiffrement de fichiers |
| `escapists.inifile` | dialecte INI du jeu, detection d'encodage |
| `escapists.maps` | `GameMap` : info, jobs, zones, perimetre, objets, couches |
| `escapists.gamedata` | `data_*`, `items_*`, `speech_*`, `val.dat` (par langue) |
| `escapists.objects` | registre `re/data/objects.json` |
| `escapists.render` | rendu PNG d'une carte (sol + tuiles + zones) |
| `escapists.world` | monde jouable : collision deduite du rendu, spawn, PNJ |
| `escapists.serve` | serveur local de la galerie et du mode jeu |
| `escapists.exe` | PE, surcouche, conteneur `PAMU`, chunks, metadonnees |
| `escapists.anaconda` | transformation Anaconda et derivation de la cle |
| `escapists.mmf2` | images, sons, objets, frames, instances, evenements |
| `escapists.png` | ecriture PNG RGBA minimale (sans Pillow) |
| `escapists.cli` | sous-commandes `python -m escapists` |

## Tests

```bash
python -m unittest discover -s re/tests -v
```

La suite (45 tests, environ 7 secondes) ne demande que la bibliotheque
standard et les fichiers du depot ; le seul test qui utilise Pillow compare
les images extraites aux atlas GIF et est ignore quand elle manque. Elle
verifie :

* Blowfish : aller-retour octet pres sur une carte, remplissage, detection des
  atlas chiffres ;
* fichiers INI : restitution a l'identique, detection UTF-16LE ;
* cartes : les 18 cartes se chargent, tailles et couches coherentes, zones,
  `[Perim]` des DLC, sauvegarde identique a l'original ;
* donnees texte : 7 langues, 279 objets, sections de `data_*` et `speech_*`,
  empreintes de `val.dat` (format et correspondance langue / fichier) ;
* registre : 103 objets, correspondance nom/identifiant dans les deux sens ;
* executable : metadonnees, 43 chunks et leurs 4 modes, les 3 binaires ;
* images : 3 962 images en mode 4, conversion RGBA, masque de transparence,
  plan alpha, et ordre BGR confirme contre l'atlas `tiles_TOL.gif` ;
* sons : 26 fichiers WAV/OGG valides ;
* extensions : 35 entrees et correspondance `type = 32 + handle` ;
* frames : 12 frames, 8 278 groupes, terminateur `<<ER` et longueurs ;
* Anaconda : compaction des metadonnees et derivation de la cle ;
* PNG et ligne de commande (sortie JSON).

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
* `objects` : les 103 identifiants sont resolus dans les cartes ;
* `exe info` : les trois executables se chargent (build 284 et 286) et leurs
  43 chunks s'affichent ;
* `exe images` : 3 962 PNG pour `TheEscapists_eur.exe`, 254 pour l'editeur,
  17 pour le lanceur ; les sprites se lisent correctement (voir doc 08) ;
  l'ordre BGR a ete confirme en retrouvant 8 tuiles identiques a l'octet pres
  dans les atlas `tiles_TOL.gif` et `tiles_BC.gif` ;
* `exe sounds` : 25 WAV valides (`wave`) et 1 OGG (`OggS`) ;
* `exe frames` / `exe events` : les 12 frames du jeu totalisent 8 278 groupes,
  1 023 pour l'editeur ; chaque chunk se termine exactement sur `<<ER` ;
* `exe dump` : environ 5 secondes pour 3 962 images, 26 sons et 12 fichiers
  d'evenements (67 Mo avec les JSON complets).

## Ajouter une carte

1. Deposer le `.map` dans `Data/Maps/` ;
2. `python -m escapists map <nom>` pour verifier qu'il se dechiffre ;
3. `python -m escapists render <nom>` pour controler visuellement.

Le chargeur attend un fichier chiffre (voir `02-chiffrement.md`) : pour partir
d'un texte en clair, il faut le repasser par `python -m escapists encrypt`.
