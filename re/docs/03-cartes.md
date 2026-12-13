# 03 — Format des cartes (`.map`)

Une carte est un fichier **INI chiffre** (voir `02-chiffrement.md`). Une fois
dechiffre, c'est du texte cp1252 avec des sections.

## Sections

| Section | Role |
| --- | --- |
| `[Info]` | metadonnees de la prison |
| `[Jobs]` | ateliers ouverts |
| `[Zones]` | rectangles nommes (en pixels) |
| `[Perim]` | limites de la carte (en pixels) |
| `[Objects]` | objets places |
| `[Tiles]` | couche principale (murs, sols) |
| `[Vents]` | gaines d'aeration |
| `[Roof]` | toit |
| `[Underground]` | sous-sol (tunnels) |

L'ordre des sections varie d'une carte a l'autre ; il n'est pas significatif.

## Grilles

`[Tiles]`, `[Vents]`, `[Roof]` et `[Underground]` ont la meme forme : une ligne
par rangee, indexee par `y`, une valeur par colonne, separees par `_` et suivies
d'un `_` final.

```ini
[Tiles]
0=0_0_0_..._0_
1=0_0_19_19_..._0_
```

* `0` = case vide ;
* les identifiants utiles vont de **1 a 100** (100 valeurs distinctes sont
  effectivement utilisees dans les cartes fournies).

Trois tailles de grille existent : `96x93` (prisons de base), `109x108` (bonus,
DLC) et `139x108` (DLC). Une tuile fait **16 x 16 px**.

## Tuiles

Les identifiants renvoient a l'atlas `Data/images/tiles_<Tileset>.gif`
(**chiffre**), un GIF de 64 x 400 px : 4 colonnes x 25 rangees de cellules de
16 x 16. L'atlas se lit **en colonnes** :

```python
index = tile - 1
x = (index // 25) * 16
y = (index % 25) * 16
```

## Fond

`Data/images/ground_<Floor>.gif` (ou `ground_<Tileset>.gif` quand `Floor` est
absent) est un GIF **en clair** de 1500 x 1500 px (1712 x 1712 pour `CCL`), pose
a l'origine puis repete pour couvrir la grille.

## Objets

```ini
[Objects]
1=86x29x19x1
```

`index=xXyXidXcouche` :

* `x`, `y` : position en tuiles ;
* `id` : identifiant du registre `re/data/objects.json` (103 entrees, ids 1 a
  111) — lit, chaise, porte, waypoint d'IA, etc. ;
* `couche` : `0` sous-sol, `1` monde, `2` gaines, `3` toit.

Les cartes fournies contiennent de 211 a 666 objets.

Six identifiants apparaissent dans les cartes DLC mais pas dans le registre
public (etabli en 2015) : **104, 105, 106, 107, 108 et 109** — 105 est le plus
frequent (22 fois dans `pcpen`, 17 fois dans `escapeteam` pour le 109). Leur
nature exacte n'a pas ete identifiee ; l'outillage les nomme `UNKNOWN_<id>`.

Deux cartes referencent un tileset qui n'est pas livre : `BC` demande `lake`
(et `Floor=lake`) et `SS` demande `santa`. Le jeu et le rendu retombent alors
sur l'atlas `perks`.

## Zones et perimetre

```ini
[Zones]
Rollcall=634_582_790_719
YourCell=1001_581_1079_650
```

`x1_y1_x2_y2` en **pixels**. 32 noms apparaissent dans les cartes fournies :
`Rollcall`, `YourCell`, `SHU` (isolement), `Cells1`..`Cells15`, `Laundry`,
`Kitchen`, `Canteen`, `Gym`, `Showers`, `Woodshop`, `Metalshop`, `Tailorshop`,
`Deliveries`, `Janitor`, `Gardening`, `Safe1`..`Safe3`.

```ini
[Perim]
Top=16
Bottom=1696
Left=16
Right=1696
```

Limites jouables en pixels (16 px par tuile).

## Metadonnees `[Info]`

| Cle | Exemple | Sens |
| --- | --- | --- |
| `MapName` | `Center Perks` | nom affiche |
| `Warden` | `McMoth` | directeur |
| `Guards`, `Inmates` | `5`, `10` | effectifs |
| `Tileset` | `perks` | atlas de tuiles |
| `Floor` | `lake` | fond (defaut : `Tileset`) |
| `Music` | `perks` | piste de `Music/` |
| `MapType` | `Outside`, `Inside`, `InsideOnly` | regime de la prison |
| `RoutineSet` | `MinSec`, `MedSec`, `Camp` | emploi du temps |
| `NPClvl` | `1` | niveau des PNJ |
| `FightFreq` | `1` | frequence des bagarres |
| `Hint1`..`Hint3` | texte | astuces d'ecran de chargement |
| `Intro` | texte | lettre du directeur (`$name`, `$mapname`, `#` = saut de ligne) |
| `MapHash` | 32 hex | empreinte interne (8 cartes) |
| `Version` | 32 hex | identifiant de version (`TOL`) |
| `Custom` | `1` ou `2` | carte custom / officielle |
| `Rdy` | `1` | carte prete |

### Anomalies observees

* `campepsilon.map` contient la cle `dy=1` : la carte a ete enregistree avec un
  `Rdy=1` tronque, et le jeu l'accepte.
* `tutorial.map` et `perks.map` partagent le meme `MapHash`
  (`0861b651…`) alors que ce sont deux cartes differentes : la valeur ne depend
  donc pas du contenu complet de la grille.
* Plusieurs cartes (`BC`, `CCL`, `SS`, `TOL`, `campepsilon`, `escapeteam`...)
  portent des `Intro`/`Warden` de test (`sadsads`, `lol`, `jkjk`, `e`) : ce sont
  des cartes d'exemple livrees telles quelles, sans texte de presentation
  redige.

## Outils

```bash
cd re/tools
python -m escapists maps                          # tableau des 18 cartes
python -m escapists map tutorial --json           # structure complete en JSON
python -m escapists render tutorial --zones       # PNG 1536x1488 avec les zones
python -m escapists render alca --layer Underground --out alca-sous-sol.png
```
