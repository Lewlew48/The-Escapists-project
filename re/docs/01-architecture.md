# 01 — Architecture du jeu

## Moteur

The Escapists (Mouldy Toof Studios / Team17, 2015) n'est pas un jeu maison : c'est
un jeu **Multimedia Fusion 2** (Clickteam). Les executables importent le runtime
du moteur et les extensions Direct3D :

| Chaine trouvee dans les binaires | Role |
| --- | --- |
| `MMFS2.dll`, `MMF2Position:` | runtime Multimedia Fusion 2 (edition Steam) |
| `mmf2d3d8.dll`, `mmf2d3d9.dll` | extensions de rendu Direct3D 8 / 9 |
| `http://www.clickteam.com` | editeur du moteur |

Consequence pratique : la logique de jeu (evenements MMF2) est compilee dans le
binaire et n'est pas lisible comme du code source. Elle est neanmoins
**decodable** : le conteneur `PAMU`, les banques d'images/sons/objets et les
8 278 groupes d'evenements sont extraits par l'outillage (doc 08). Le reste des
donnees (cartes, textes, musique) vit dans des fichiers externes.

## Executables

| Fichier | Taille | Format | Note |
| --- | --- | --- | --- |
| `TheEscapists.exe` | 2 414 116 o | PE 32 bits (machine `0x14c`), sous-systeme GUI | build Steam (AppId 298630) |
| `TheEscapists_eur.exe` | 8 000 808 o | PE 32 bits, GUI | build retail EUR ; embarque 3 962 images, 26 sons, 774 objets et 12 frames |
| `Editor/editor_eur.exe` | 3 417 044 o | PE 32 bits, GUI | editeur de prison officiel |
| `Uninstal.exe` | 87 064 o | PE 32 bits, GUI | desinstalleur |
| `steam_api.dll` | 380 928 o | DLL | couche Steam (voir `06-executables.md`) |

Les deux executables de jeu partagent la meme structure de donnees : seuls les
fichiers `Data/`, `Music/` et `settings.cfg` sont lus a l'execution.

## Arborescence des donnees

```
TheEscapists.exe / TheEscapists_eur.exe
settings.cfg                    langue + fichier de repliques personnalise
3DMGAME.ini                     configuration Steam du crack 3DM (voir doc 06)
Data/
  data_<lang>.dat               textes d'interface et de journal (7 langues)
  items_<lang>.dat              base d'objets (279 objets)
  speech_<lang>.dat             repliques des PNJ (75 sections)
  val.dat                       empreintes de verification
  STG.ico                       icone
  fonts/Escapists.ttf           police du HUD
  images/
    tiles_<tileset>.gif         atlas de tuiles, chiffre
    ground_<sol>.gif            fond de carte, en clair
    custom/                     sols et tuiles additionnels (DLC)
  Maps/*.map                    cartes de prison, chiffrees
Music/*.ogg                     44 pistes Ogg Vorbis (69 Mo)
Editor/data/{eng,fre}.dat       textes de l'editeur officiel
```

## Langues

`eng`, `fre`, `ger`, `ita`, `pol`, `rus`, `spa`. Les quatre premieres et l'espagnol
sont en cp1252 ; le polonais et le russe sont en UTF-16LE avec BOM. Le jeu choisit
la langue via `settings.cfg` (`Lang=fre`).

## Cartes fournies

18 cartes : le tutoriel, les prisons de la campagne, les prisons bonus et les DLC
(`escapeteam`, `alca`, `campepsilon`...). Trois tailles de grille coexistent :
96x93, 109x108 et 139x108 tuiles de 16 px.
