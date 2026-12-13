# 04 — Fichiers de donnees texte

Les trois familles `data_*.dat`, `items_*.dat` et `speech_*.dat` partagent le
meme dialecte INI que les cartes, mais elles sont **en clair**.

## Encodages

| Langue | Encodage |
| --- | --- |
| `eng`, `fre`, `ger`, `ita`, `spa` | cp1252 (ASCII etendu) |
| `pol`, `rus` | UTF-16LE avec BOM (`FF FE`) |

`Data/val.dat` est aussi en UTF-16LE. Les fins de ligne sont `CRLF` en UTF-16 et
`LF` en cp1252.

## `data_<lang>.dat` — textes d'interface

38 sections, dans cet ordre : `Missions_Journal`, `Missions_StealChar`,
`Missions_Beat`, `Missions_Give`, `Missions_Distract`, `Job_Descrip`,
`Job Board`, `Title`, `Title_Play`, `Leaderboards`, `Settings`, `Jobs`,
`Routines`, `HUD`, `Stats`, `Journal`, `PauseMenu`, `PauseMenu_Quit`,
`Favour_Box`, `Load`, `Warden_Welcome`, `Hovers`, `Caught`, `Profile`,
`Escaped`, `Action`, `Misc`, `Popups`, `Tut`, `Tut_Mac`, `PhoneTips`, `Help`,
`Help_Mac`, `escTeam`, `DTAF`, `SS`, `DLC`, `CCL`.

Deux conventions de substitution :

* `$target`, `$giver`, `$item`, `$routine`, `$inmate`, `$name`, `$mapname`...
  sont remplaces a l'affichage ;
* `#` marque un saut de ligne dans les textes longs (`Intro`, journal).

Les sections de missions commencent par `Count=n` puis `1=`..`n=`.

Exemple (`data_fre.dat`) :

```ini
[Missions_Journal]
2=$giver veux que tu tabasses $target
```

## `items_<lang>.dat` — base d'objets

279 sections numerotees `[0]` a `[278]`, une par objet. Champs observes :

| Champ | Occurrences | Sens deduit |
| --- | --- | --- |
| `Name` | 279 | nom affiche |
| `Illegal` | 149 | objet interdit en cellule (1/2) |
| `Desk` | 92 | peut etre range dans le bureau |
| `Gift` | 91 | peut etre offert |
| `NPC_carry` / `NPC_Carry` | 68 / 3 | les PNJ peuvent le porter |
| `Craft` | 63 | recette (`50_Overalls, Jar of Ink` = quantite_objet, ingreidents) |
| `Found` | 51 | peut etre trouve |
| `Decay` | 50 | duree avant degradation |
| `Buy` | 34 | prix au magasin |
| `Weapon` | 25 | arme |
| `Info` | 20 | description |
| `Outfit` | 16 | tenue (`1` detenu, `2` gardien) |
| `Chipping`, `Digging`, `Cutting`, `Unscrewing` | 12, 9, 7, 2 | outil utilisable sur tel decor |
| `FAT` | 11 | nourriture (valeur de gras) |
| `HP` | 4 | soin |
| `CamDis` | 3 | desactive les cameras |
| `Carry` | 1 | transportable |

L'identifiant d'objet est l'index de section (`[12]` = objet 12), ce qui le relie
aux cartes et aux sauvegardes.

## `speech_<lang>.dat` — repliques des PNJ

75 sections, une par situation (`OnDesk`, `DropIt`, `Sheets`, `Rep_1`,
`SeeEscape_Call`, `Guard_Talk`, `Attacked`, `Canteen`, `Gym`...), chacune avec
`Count=n` puis `1=`..`n=`. Le jeu tire une replique au hasard dans la section
correspondant a l'evenement.

`settings.cfg` permet de remplacer ce fichier :

```ini
[Settings]
Lang=fre
CustomSpeechFile=
```

## `Data/val.dat` — empreintes de verification

```ini
[Val]
e=5c918ec6…_e0065185…_c3a29199…
```

7 cles (`e`, `f`, `g`, `i`, `p`, `r`, `s`), une par langue : `e`ng, `f`re,
`g`er, `i`ta, `p`ol, `r`us, `s`pa. Les trois empreintes de 32 caracteres
hexadecimaux, separees par `_`, couvrent dans l'ordre `data_<lang>.dat`,
`items_<lang>.dat` et `speech_<lang>.dat`.

Le fichier est precede de `DO NOT REMOVE OR CHANGE THIS FILE`. Les frames
`load` et `game` le lisent avec `kcini.mfx`, decoupent chaque valeur sur `_`
dans des variables `HASH_<cle>_DATA`, `HASH_<cle>_ITEMS` et
`HASH_<cle>_SPEECH`, puis comparent ces valeurs au contenu des fichiers
(instances `data`, `items` et `speech` de `parser.mfx`) : au moindre ecart le
jeu affiche « missing or corrupted » et refuse de continuer.

Le calcul des empreintes n'est pas reproductible hors du jeu : aucune des 21
valeurs ne correspond au MD5, SHA-1 ou SHA-256 du fichier brut, de sa version
texte normalisee (fins de ligne, espaces de fin, BOM, encodage UTF-16), ni d'un
fichier dechiffre du depot. La comparaison passe par une expression de
`parser.mfx`, extension non livree avec le jeu, qui calcule l'empreinte sur le
contenu tel qu'elle le lit. `escapists.gamedata.load_val_entries` expose la
correspondance langue / fichier, et `python -m escapists val` l'affiche.

## Outils

```bash
cd re/tools
python -m escapists texts fre --json | head -40
python -m escapists items fre --json | head -40
python -m escapists speech eng --json | head -40
```
