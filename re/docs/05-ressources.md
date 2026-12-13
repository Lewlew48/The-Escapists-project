# 05 — Images, police et musique

## Images

52 GIF dans `Data/images/` : 34 en clair, 18 chiffres.

| Famille | Taille | Chiffre | Role |
| --- | --- | --- | --- |
| `tiles_<tileset>.gif` (18) | 64 x 400 | oui | atlas de tuiles, 4 x 25 cellules de 16 px |
| `ground_<sol>.gif` | 1500 x 1500 | non | fond de carte (`ground_CCL.gif` : 1712 x 1712) |
| `custom/ground_cus_*.gif`, `custom/tiles_cus_*.gif` | variable | non | variantes DLC |
| `custom/soil_cus.gif` | 2500 x 1800 | non | sol de labour |

L'atlas de tuiles se lit en colonnes (voir `03-cartes.md`) et se dechiffre
comme les cartes :

```python
from escapists import crypto
from PIL import Image
from io import BytesIO

atlas = Image.open(BytesIO(crypto.decrypt(open("Data/images/tiles_perks.gif", "rb").read())))
```

`Data/STG.ico` est l'icone Windows du jeu.

## Police

`Data/fonts/Escapists.ttf` (31 312 octets) est la police bitmap du HUD. Ses
glyphes chiffres sont dessines sur une grille fixe, ce qui permet de lire
l'horloge du jeu sans OCR generique (c'est ce que faisait l'ancien module `ai/`
supprime du depot).

## Musique

44 fichiers Ogg Vorbis dans `Music/`, 69 Mo au total. Les noms se retrouvent dans
la cle `Music` de chaque carte, plus les boucles de routine :

* themes de prison : `theme`, `tutorial`, `perks`, `jungle`, `irongate`,
  `sanpancho`, `shanktonstatepen`, `stalagflucht`, `escapeteam`, `alca`,
  `DTAF`, `SS` ;
* boucles de routine : `rollcall`, `chow`, `shower`, `work`, `workout`,
  `lightsout`, `lockdown`, declinees par prison (`DTAF_chow`,
  `escteam_lockdown`...) ;
* evenements : `escaped`, `escteam_trumpet`, `SS_sign1`, `SS_sign2`.

Les 18 cartes pointent vers une piste qui existe : `perks` (tutoriel, Center
Perks), `shanktonstatepen` (BC, EA, TOL, campepsilon, fortbamford...), `SS`
(CCL, SS), `DTAF`, `alca`, `escapeteam`, `irongate` (aussi utilise par pcpen),
`jungle`, `sanpancho`, `stalagflucht`.

## Textes de l'editeur officiel

`Editor/data/eng.dat` et `fre.dat` (cp1252, 17 et 20 Ko) contiennent l'interface
de l'editeur de prison, avec les sections `Objects`, `New`, `Boxes`, `Validator`,
`Jobs`, `Publish`, `Zones`, `Menu`.
