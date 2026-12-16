# Combat (groupes « Conflict » de la frame game)

Lu dans les evenements de `TheEscapists_eur.exe` (frame `game`, groupes
1455 a 1645, conteneur `Conflict` et ses sous-conteneurs `trigger fights`,
`You Attacking`, `new beat code`, `Chase / Attack`, `new attack`,
`HP gone`, `Wake Up`), plus `set_stats` (groupes 551/552), `Witness Attack`
(1240), `Reporting Body` (1293-1297) et `Insta KO items` (3874-3877).
Reimplementation : `re/tools/escapists/web/js/combat.js`.

Operateurs des expressions MMF2 : `2` +, `4` -, `6` *, `8` /, `-1` (,
`-2` ), `-3` virgule ; `System 1` = `Random(`. Valeurs alterables : `7` PV,
`12` opinion, `16` compteur de KO (negatif = assomme), `2` cible.

| Regle | Expression lue |
| --- | --- |
| Stats des PNJ | force, vitesse = `Random(25) + NPClvl * 25` |
| PV max | `force / 2` (joueur, detenus, gardiens) |
| Opinion de depart d'un detenu | `75 - 25 * NPClvl + Random(50)` ; gardien `15 + Random(65)` |
| Portee d'attaque | `TargDist <= 20`, `TargDist = 0.941246 * max(dx,dy) + 0.41 * min(dx,dy)` |
| Perte de cible | `Range > 100` ou plus de ligne de vue |
| Degats | `1 + force / 20 + Weapon(arme)`, puis `- (Outfit(tenue cible) - 1)` |
| Delai entre deux coups | `55 - force / 3` images |
| Fatigue | `+2` par coup |
| Frapper un gardien | `Heat += 25` |
| Frapper un detenu | opinion `-15`, phrase `Attacked`, il riposte |
| Gardien temoin | `Heat += 15 * NPClvl` |
| Regeneration du joueur | `+1 PV` toutes les 3000 ms jusqu'a `force / 2` |
| KO d'un PNJ | compteur `= -800`, `+1` par image ; a 0 il se releve avec ses PV max |
| Gardien qui se releve | `Heat = 100` |
| KO du joueur | fondu, `Fatigue -= 50`, activites annulees, infirmerie ; PV a 75 % |
| Bagarres de detenus | `TimeToFight += 3` par image ; a 4000, toutes les 3000 ms, un detenu libre attaque un detenu qu'il voit |
| KO immediat | objets 105, 235, 241 utilises sur un personnage : PV `= -100`, delai 30 images |

Hypotheses de la reimplementation : 60 images par seconde ; la sante du joueur
reste affichee en pourcentage (`degats / PV max * 100`) ; les PNJ n'ont pas
d'arme (leur `Weapon` vient de leur inventaire, non decode).
