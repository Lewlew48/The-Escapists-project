# 06 — Executables, protection et fichiers annexes

## Binaires

| Fichier | Taille | Entete | Entropie | Chaines ASCII |
| --- | --- | --- | --- | --- |
| `TheEscapists.exe` | 2 414 116 o | PE, machine `0x14c` (i386), sous-systeme GUI | 7,20 | 4 258 |
| `TheEscapists_eur.exe` | 8 000 808 o | idem | 7,83 | 14 922 |
| `Editor/editor_eur.exe` | 3 417 044 o | idem | 7,50 | 6 003 |
| `Uninstal.exe` | 87 064 o | idem | — | — |

Les trois premiers embarquent le runtime Multimedia Fusion 2 (`MMFS2.dll`,
`mmf2d3d8.dll`, `mmf2d3d9.dll`, `http://www.clickteam.com`). L'entropie elevee
et le faible nombre de chaines lisibles sont ceux d'un binaire MMF2 autonome :
la logique de jeu y est compilee, pas interpretee.

`TheEscapists_eur.exe` contient 160 occurrences de l'en-tete `OggS`. Une seule
est une piste complete : `TheEscapists_Canteen` (690 372 octets), stockee non
compressee dans la banque de sons. Les autres appartiennent a des donnees
binaires quelconques. La banque contient aussi 25 WAV (`door`, `step`, `hit`,
`bell`, `shoot`...). Tout est extrait par `python -m escapists exe sounds`
(voir `08-moteur-mmf2.md`).

## `steam_api.dll` et `3DMGAME.ini` — contenu non original

`3DMGAME.ini` est la configuration du groupe **3DM** (encodage GBK), qui
accompagne une version crackee du jeu :

```ini
[Steam]
AppId=298630
DLC001=343680
DLC002=349310
DLC003=349350
DLC004=376700
DLC005=408730
DLC006=412990
```

Il fixe l'AppId Steam (298630, celui de The Escapists), les identifiants des six
DLC et les versions d'interface Steam que le faux client doit presenter.
`steam_api.dll` (380 928 o) est la DLL qui remplace le client Steam officiel.
Ces deux fichiers **ne font pas partie du jeu original** et ne sont pas
necessaires a la lecture des donnees.

## `Data/val.dat` — protection d'integrite

Fichier UTF-16LE en lecture seule logique, precede de
`DO NOT REMOVE OR CHANGE THIS FILE`. Il contient 7 cles (`e`, `f`, `g`, `i`,
`p`, `r`, `s`) — une par langue — et 21 empreintes hexadecimales de 32
caracteres, trois par langue, qui couvrent `data_<lang>.dat`,
`items_<lang>.dat` et `speech_<lang>.dat` (voir `04-donnees-texte.md`).

Les frames `load` et `game` comparent ces valeurs au contenu des fichiers via
une expression de `parser.mfx` et affichent « missing or corrupted » en cas
d'ecart. Ce qui a ete teste sans resultat : MD5, SHA-1 et SHA-256 de chaque
fichier du depot (brut ou normalise : fins de ligne, espaces de fin, BOM,
UTF-16), ainsi que des cartes et atlas **dechiffres**. Le condensat exact
reste inconnu : il est calcule par l'extension, qui n'est pas livree avec le
jeu.

## Contenu de l'application compilee

La surcouche PE contient le conteneur `PAMU` et ses 43 chunks : images, sons,
objets, frames et evenements. Le format complet, la transformation Anaconda et
les banques sont decrits dans `08-moteur-mmf2.md`. En resume : 3 962 images,
26 sons, 774 objets, 12 frames et 8 278 groupes d'evenements, tous extractibles
sans desassembler le binaire.

## Ce qui n'a pas ete fait

* Aucun depaquage ni desassemblage du code machine : les **formats de donnees**
  sont lus directement, sans executer le jeu.
* Les noms des conditions et actions MMF2 restent inconnus (numeros seuls) :
  la table est dans le runtime, pas dans l'executable.
* Aucune falsification de `val.dat` ni du couple `steam_api.dll` /
  `3DMGAME.ini`.
* Le condensat utilise pour les empreintes de `val.dat` (structure et usage
  connus, calcul non reproductible hors du jeu).
