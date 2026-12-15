# Reverse engineering de The Escapists

Documentation et outillage pour lire les donnees du jeu : cartes, tuiles,
textes, objets, repliques, ressources. Tout ce qui suit a ete verifie sur les
fichiers de ce depot.

## En bref

| Element | Resultat |
| --- | --- |
| Moteur | Multimedia Fusion 2 (Clickteam), logique compilee dans l'exe |
| Cartes | 18 fichiers `Data/Maps/*.map`, INI **chiffre** |
| Chiffrement | Blowfish ECB sans padding, cle `mothking`, blocs little-endian |
| Atlas de tuiles | 18 GIF `Data/images/tiles_*.gif`, **chiffres**, 64x400, 4x25 cellules |
| Textes | `data_*.dat` (38 sections), `items_*.dat` (279 objets), `speech_*.dat` (75 sections), 7 langues |
| Encodages | cp1252, et UTF-16LE pour `pol`, `rus` et `val.dat` |
| Objets plaçables | 103 identifiants (1 a 111) |
| Contenu de l'exe | 3 962 images, 26 sons, 774 objets, 12 frames, 8 278 groupes d'evenements |
| Chiffrement MMF2 | chunks zlib et transformation Anaconda (cle derivee des metadonnees) |
| Non original | `3DMGAME.ini` et `steam_api.dll` (crack 3DM, AppId 298630) |

## Demarrage rapide

```bash
cd re/tools
python -m escapists maps
python -m escapists render tutorial --zones   # ecrit tutorial.png
python -m escapists serve --port 3000        # jeu decompile dans le navigateur
python -m escapists map alca --json | head -50
python -m escapists exe info
python -m escapists exe dump --out extrait   # images, sons, frames, evenements
python -m escapists exe extensions           # 35 extensions utilisees
python -m escapists decompile --grep Guard   # groupes d'evenements en clair
```

Tests (bibliotheque standard seule) :

```bash
python -m unittest discover -s re/tests -v
```

## Documentation

| Fichier | Contenu |
| --- | --- |
| [docs/01-architecture.md](docs/01-architecture.md) | moteur, executables, arborescence, langues |
| [docs/02-chiffrement.md](docs/02-chiffrement.md) | Blowfish, cle, methode d'identification |
| [docs/03-cartes.md](docs/03-cartes.md) | sections, grilles, tuiles, objets, zones, metadonnees |
| [docs/04-donnees-texte.md](docs/04-donnees-texte.md) | `data_*`, `items_*`, `speech_*`, `val.dat` |
| [docs/05-ressources.md](docs/05-ressources.md) | images, police, musique, editeur |
| [docs/06-executables.md](docs/06-executables.md) | binaires, crack 3DM, protection d'integrite |
| [docs/07-outils.md](docs/07-outils.md) | CLI, modules, verification |
| [docs/08-moteur-mmf2.md](docs/08-moteur-mmf2.md) | conteneur PAMU, Anaconda, banques, frames, evenements |
| [docs/09-decompilation.md](docs/09-decompilation.md) | grammaire des expressions, decompilation des groupes, `/code` |

## Outillage

`re/tools/escapists/` — Python 3.9+, bibliotheque standard seule (Pillow
uniquement pour le rendu PNG) :

* Blowfish autonome dans la variante du jeu ;
* lecteur de cartes (info, jobs, zones, perimetre, objets, 4 couches) ;
* lecteur des fichiers de donnees et des 7 langues ;
* rendu PNG d'une carte (sol + tuiles + zones) ;
* lecteur d'executable MMF2 : conteneur PAMU, chunks, Anaconda, banques
  d'images, de sons et d'objets, liste des extensions, frames, instances et
  evenements ;
* decompilateur des groupes : conditions, actions, expressions (operateurs,
  `AlterableValue`, `GlobalString`, variables nommees), CLI et page `/code` ;
* extraction PNG/WAV/OGG/JSON sans dependance (hors Pillow pour les cartes) ;
* ligne de commande `python -m escapists`.

## Ce qui reste ouvert

* Le condensat exact des empreintes de `Data/val.dat` (la correspondance
  langue / fichier et la verification en jeu sont documentees).
* Le sens exact de `MapHash` / `Version` dans `[Info]`.
* Les expressions et actions propres aux extensions (`Mapload`, `KcArray`,
  `MMKPathPlanner`...) : leurs numeros s'affichent sans nom.
* Les mouvements, shaders et polices embarques dans l'executable.
* La semantique complete de la logique de jeu : les 8 278 groupes sont
  decodes, nommes et decompiles, mais l'execution ne simule ni les objets
  graphiques ni le pathfinding.

## Credits

Le registre des objets et le recoupement du format de carte s'appuient sur
l'editeur communautaire [EscapistsEditor](https://github.com/j-selby/EscapistsEditor)
(MIT, j-selby). Le chiffrement, les structures de donnees et l'outillage de ce
depot ont ete etablis ici, sur les fichiers fournis.
