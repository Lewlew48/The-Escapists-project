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
python -m escapists decompile --grep Guard        # groupes decompiles en clair
python -m escapists exe dump --out extrait        # tout : images, sons, JSON
python -m escapists exe info --exe Editor/editor_eur.exe
```

`--game-root` (defaut : la racine du depot) permet de pointer vers une autre
installation du jeu.

## Mode jeu

`python -m escapists serve --port 3000` sert une page jouable sur `/jeu`
(lien « jouer » depuis la galerie). Tout ce qui s'affiche vient des fichiers du
jeu, lus a l'execution :

| Element | Source |
| --- | --- |
| decor, collision | rendu `Tiles` de la carte ; solidite deduite de la luminance (seuil 110) |
| portes, lits, bureaux, postes de travail, detecteurs | section `[Objects]` de la carte |
| lieux et routine exigee | zones nommees `[Zones]` |
| emplois disponibles, emploi de depart | section `[Jobs]` de la carte |
| PNJ | waypoints `AI_WP_GUARD_*` et `AI_WP_PRISONER_*` |
| personnages | objets Active `Player_0`..`Player_8`, `Inmate*`, `Guard`, `Outfit - *` de l'exe |
| icones d'objets | objet Active `Items_HUD` de l'exe |
| objets, recettes, durabilite, prix | `items_<lang>.dat` (`Craft`, `Decay`, `Buy`, `Illegal`, `Chipping`...) |
| textes d'interface, routines, arrestation, evasion | `data_<lang>.dat` |
| repliques des PNJ | `speech_<lang>.dat` |

Fonctions jouables : creation du detenu (9 apparences), inventaire de 6 poches
+ tenue, bureau personnel (20 places), fouille des bureaux et caches,
artisanat des 63 recettes (intelligence requise), outils qui s'usent
(`Decay` en % par coup), murs de briques a casser, grillages et barreaux a
decouper, tunnels (un support en bois tous les 4 metres), portes a cles de
couleur, emplois (laverie, atelier metal, courrier : quota de 10, 5 $ par
livraison), boutique et faveurs des detenus, entrainement (force, vitesse,
intelligence), repas, douche, sommeil avec sauvegarde (`localStorage`),
attention des gardiens, detecteurs de contrebande, fouille du bureau a
l'appel, combat, infirmerie, isolement, evasion hors du grillage d'enceinte.

Commandes : ZQSD/fleches, `E` interagir, `F` utiliser l'objet tenu, `Espace`
frapper, `1`-`6` choisir la poche, `X` poser, `R` porter/poser un bureau, `C`
bricolage, `I` profil (equiper arme et tenue), `Echap` fermer. Sur ecran
tactile, les memes actions ont des boutons.

### Didacticiel (`/jeu?map=tutorial`, bouton « Didacticiel »)

Rejoue la frame 11 « tutorial » de l'exe, pas une prison ordinaire :

* decor : `tutorial.map`, mais avec `tiles_tutorial.gif` et
  `ground_tutorial.gif` charges en dur par la frame (`GameMap.tileset`
  renvoie `tutorial` pour cette carte) ;
* script : le compteur `popup_num` (groupes 582 a 659) affiche `[Tut] n+2` et
  avance sur la condition relevee dans les evenements : tournevis (24) et
  chaussette (74) pris dans ton bureau, bureau pose en (1024,608), monte
  dessus, grille devissee, sortie des gaines dans une autre cellule, savon (48)
  achete a Durden, chaussette lestee (103) fabriquee puis equipee, gardien
  assomme, tenue de gardien (3) recuperee puis portee, descente dans le trou
  (808,264), pelle (5) ramassee, creusage, remontee a la surface ;
* personnages : Durden (lit en (720,432), place en (776,472), vend `48,0,0,0`),
  les gardiens `TUT - Guard LEFT/RIGHT` en (656,512) et (832,512) ; depart avec
  10 $ et 20 de fatigue ; seule la tenue de gardien ouvre « Door - Outside »,
  les portes de cellule restent fermees ;
* reperes : fleche verte `TutArrow`, silhouette clignotante `TutArrow 2` sur la
  case du bureau, fleche jaune `Dest Arrow` vers la cellule de Durden puis la
  sortie ; objets du decor (`Desks`, `Bed - *`, `Toilet 2`, `Vent Cover`,
  `Door - *`, `Dig Hole`) dessines avec leurs sprites de l'exe.

Approche : le prix du savon (5 $) n'apparait pas dans les evenements lus ; les
gaines se parcourent sur la couche `Vents` (tuiles 26-27 praticables).

API : `GET /api/world?name=<carte>` (grille de collision, tuiles, perimetre,
objets, zones, emplois, PNJ), `/api/items?lang=fre` (objets et recettes
resolues), `/api/sprites` + `/sprites.png` (atlas des sprites et animations),
`/api/texts` et `/api/speech`, `/tiles.png?set=<tileset>` (atlas dechiffre).

### Ce qui est decode et ce qui est reconstruit

* **Animations** : `mmf2.object_animations` lit le chunk `Object Common`
  (0x4446) des objets Active : offset des animations a +4, puis 32 directions
  (0 droite, 8 haut, 16 gauche, 24 bas) et handles d'images. Pour
  `Items_HUD`, les animations 3 et 4 (reservees par MMF2) sont absentes :
  l'identifiant d'objet vaut `rang de l'animation * 32 + direction`.
* **Recettes** : quelques ingredients de `items_fre.dat` ne correspondent a
  aucun nom (traductions oubliees : `Timber`, `Bedsheet`, `Madera`,
  « Ne importe quelle tenue ») ; `escapists.crafting.ALIASES` les resout.
* **Tuiles** : la meme disposition sert a tous les atlas (briques 5-15,
  76-89 ; grillage d'enceinte 20-25 et 91-92 ; barreaux 56 ; grille 18).
* **Reconstruit** : les horaires de la routine `MinSec`, les seuils
  d'attention, l'effort par coup d'outil et le comportement des PNJ sont dans
  les 8 278 groupes d'evenements compiles de l'exe, que l'outillage decode
  mais n'interprete pas. Les gaines (bureau + tournevis) sont jouables ; les
  toits et echelles ne le sont pas.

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
| `escapists.world` | monde jouable : collision deduite du rendu, spawn, PNJ, perimetre |
| `escapists.sprites` | atlas PNG des personnages et icones d'objets de l'exe |
| `escapists.crafting` | base d'objets et recettes d'artisanat resolues |
| `escapists.serve` | serveur local de la galerie, du mode jeu et de `/code` |
| `escapists.exe` | PE, surcouche, conteneur `PAMU`, chunks, metadonnees |
| `escapists.anaconda` | transformation Anaconda et derivation de la cle |
| `escapists.mmf2` | images, sons, objets, frames, instances, evenements |
| `escapists.names` | noms des conditions et actions natives (table Anaconda) |
| `escapists.expressions` | grammaire des expressions : operateurs, termes, arguments |
| `escapists.logic` | execution des groupes : conteneurs, horaires, expressions |
| `escapists.decompile` | groupes d'evenements rendus en texte (CLI, `/code`) |
| `escapists.png` | ecriture PNG RGBA minimale (sans Pillow) |
| `escapists.cli` | sous-commandes `python -m escapists` |

## Tests

```bash
python -m unittest discover -s re/tests -v
```

La suite (48 tests, environ 9 secondes) ne demande que la bibliotheque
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
* PNG et ligne de commande (sortie JSON) ;
* mode jeu : animations des personnages, 281 icones, 63 recettes resolues
  en francais et en anglais, atlas de sprites.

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
