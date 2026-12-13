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

`TheEscapists_eur.exe` contient 160 occurrences de l'en-tete `OggS` : il
embarque tres probablement des flux audio, que nous n'avons pas extraits (voir
« Ce qui n'a pas ete fait »).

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
`DO NOT REMOVE OR CHANGE THIS FILE`. Il contient 7 cles (`e`, `f`, `g`, `s`,
`r`, `p`, `i`) et 21 empreintes hexadecimales de 32 caracteres, reparties par
trois par cle, et s'annonce lui-meme comme obligatoire (« DO NOT REMOVE OR
CHANGE THIS FILE »).

Ce qui a ete teste sans resultat : MD5, SHA-1 et SHA-256 de chaque fichier du
depot, ainsi que des cartes et atlas **dechiffres**. Les empreintes ne
correspondent a aucun de ces condensats ; l'algorithme (ou la donnee hachee)
reste inconnu.

## Ce qui n'a pas ete fait

* Aucune desassemblage ni decompilation des evenements MMF2 : le but etait de
  comprendre les **formats de donnees**, pas de reconstruire la logique.
* Aucun depaquage des executables, aucune extraction des flux `OggS` de
  `TheEscapists_eur.exe`.
* Aucune falsification de `val.dat` ni du couple `steam_api.dll` /
  `3DMGAME.ini`.
* Le role exact des cles `e`/`f`/`g`/`s`/`r`/`p`/`i` de `val.dat` n'est pas
  identifie.
