# 09 — Decompilation des expressions et des groupes

`mmf2.parse_events` decoupe un evenement en termes bruts. Ce document decrit
la **grammaire** qui leur donne un sens, et la facon dont
`escapists.decompile` en fait du texte lisible — verifie sur les 5 473 groupes
de la frame « game » et les 1 899 de la frame « tutorial ».

## 1. Une expression est une suite infixe de termes

Chaque terme commence par `i16 type d'objet, i16 numero`, suivi de sa taille
`i16` (comptee depuis le debut du terme). La liste s'arrete au terme
`(0, 0)`.

| Terme | Sens | Charge utile |
| --- | --- | --- |
| `(0, 0)` | fin de l'expression | — |
| `(0, 3)` | chaine | UTF-16LE terminee par NUL |
| `(0, 23)` | flottant | `f64` |
| `(0, 2 / 4 / 6 / 8 / 10 / 12 / 14 / 16 / 18)` | operateur infixe | — |
| `(-1, 0)` / `(-1, 3)` / `(-1, 23)` | entier / chaine / flottant du System | valeur |
| `(-1, 24)` / `(-1, 50)` | `GlobalValue(n)` / `GlobalString(n)` | `4 octets libres, i16 n` |
| `(-1, -1)` / `(-1, -2)` / `(-1, -3)` | `Parenthesis` / `EndParenthesis` / `Virgule` | — |
| `(>= 2, n)` | expression d'un objet | `u16 object_info, i16 object_info_list` puis charge d'extension |

Les **operateurs** sont les numeros pairs de `(0, n)` :

| n | Nom | n | Nom |
| --- | --- | --- | --- |
| 2 | `Plus` | 10 | `Modulus` |
| 4 | `Minus` | 12 | `Power` |
| 6 | `Multiply` | 14 | `AND` |
| 8 | `Divide` | 16 / 18 | `OR` / `XOR` |

`Plus` sert aussi a **concatener** deux textes : le jeu ecrit
`"Data\images\tiles_" + GlobalString(6) + ".gif"` de cette facon.

### Arguments d'un terme

Un terme sans charge utile et suivi d'une valeur prend des **arguments**,
separes par `Virgule` et termines par `EndParenthesis` :

```
NamedVariable("T_hour")            -> [objet 36/80] "T_hour" EndParenthesis
INI_DATA("Routines", "2")          -> [objet 63/85] "Routines" Virgule "2" EndParenthesis
LoopIndex("load_x")                -> [System 46] "load_x" EndParenthesis
```

Ces listes **s'imbriquent** : l'`EndParenthesis` d'un terme ferme ce terme,
pas celui qui le contient. C'est ce que reproduit
`escapists.expressions.tokenize`, et c'est ce qui permet de rendre
`Find(VarStr("Overlapper"), "_" + x + "_", 0) != -1` (groupe 62 de « game »).

Un terme qui porte sa valeur n'a pas d'arguments : `XPosition`, `GetDirection`,
`AlterableValue(3)` (charge `i16 3`), `GlobalString(6)`, `261`.

## 2. Tables de noms

Les tables viennent du lecteur AnacondaDecompiler
(`mmfparser/data/chunkloaders/expressions/names.py` et
`parameters/names.py`, Copyright (c) Mathias Kaerlev 2012, GPL-3) — la meme
source que `escapists.names` :

| Table | Contenu | Exemple |
| --- | --- | --- |
| `expressions.OPERATORS` | operateurs `(0, n)` | `2 -> Plus` |
| `expressions.SYSTEM_EXPRESSIONS` | expressions `(-1, n)` | `46 -> LoopIndex`, `50 -> GlobalString` |
| `expressions.OBJECT_EXPRESSIONS` | expressions d'objet | `16 -> AlterableValue`, `11 -> XPosition` |
| `expressions.INTERNAL_EXPRESSIONS` | expressions par objet interne | `Timer 0 -> TimerValue` |
| `expressions.PARAMETERS` | codes de parametres | `38 -> GROUP`, `50 -> AlterableValue` |

Ce qui n'est pas dans ces tables reste **anonyme** : les expressions d'une
extension (`Mapload`, `String tokenizer`...) s'ecrivent
`Mapload.expression 89`, et un identifiant inconnu `?(System 999)`. Rien n'est
invente.

## 3. Decompiler un groupe

`escapists.decompile` rend chaque groupe sous la forme :

```
groupe 1795 · ligne 0 · Code > Schedules
   SI    Var("T_min") == 0
   SI    Var("MinTickover") == 0
   ALORS Var("refreshed_desks") = 0
   ALORS Var("MinTickover") = 1
   ALORS activer groupe "Hour tickover"
```

* le conteneur est la chaine des groupes `NewGroup` ouverts (`Code`,
  `Schedules`, `Hour tickover`...) ;
* les variables nommees s'ecrivent `Var("x")` (lecture numerique) et
  `VarStr("x")` (lecture texte) ;
* les valeurs alterables s'ecrivent `Guard : AlterableValue(3) = 1` ;
* les objets crees sont nommes : `créer "Waypoint - Guard 2" en (0, 0)`
  (parametre `CREATE`, code 9 : position 22 octets, `i16 instance`,
  `i16 object_info`, 4 octets libres) ;
* les actions de groupe citent le nom du conteneur vise.

Identifiants rendus en clair (verifies sur la frame « game ») :

| Condition | Rendu |
| --- | --- |
| `System -3 Compare` | `Var("T_hour") >= 8` |
| `System -12 / -23` | `groupe "X" activé`, `a l'activation d'un groupe` |
| `System -16 OnLoop` | `boucle "grab_map_data"` |
| `Active -42 / -27` | `AlterableValue(3) == -1` |
| `Active -36` | `AlterableString(0) == VarStr("Inven")` |
| `Active -4` | `chevauche "BASE - You"` |
| `Timer -4 Every` | `toutes les 60000 ms` |

| Action | Rendu |
| --- | --- |
| `nvar.mfx 80 / 81 / 88` | `Var("x") = 3`, `Var("Heat") += 1`, `VarStr("SpeakText") = "..."` |
| `Active 31 / 32 / 33` | `AlterableValue(3) = 1` |
| `Active 49` | `AlterableString(0) = "Tower Guard"` |
| `Active 1 / 2 / 3` | `position (x, y)`, `X = ...`, `Y = ...` |
| `Active 24` | `détruire` |
| `Create 0` | `créer "InvisiBlock" en (0, 0)` |
| `System 6 / 7 / 14` | `activer groupe "X"`, `désactiver groupe "X"`, `démarrer boucle "load_x"` |

## 4. Ce que l'execution utilise

`escapists.logic.Interpreter.value` applique la meme grammaire au lieu de
sommer les termes : priorites (`2 * 3 + 1` vaut 7, pas 6), `Plus` qui
concatene, parentheses, `ToString` / `ToNumber`, `GlobalValue` / `GlobalString`
(lus dans `World.global_numbers` / `global_strings`), `Abs`, `Round`,
`StringLength`, `Min` / `Max`, `Find`... Un terme inconnu reste neutre (0) et
est compte dans `Interpreter.unknown_terms`, comme `unknown_conditions` et
`unknown_actions` pour les identifiants.

## 5. Ligne de commande et page web

```bash
cd re/tools
python -m escapists decompile --frame game --grep Guard --limit 20
python -m escapists decompile --frame game --json > game.json
python -m escapists decompile --frame tutorial --grep "vent" --limit 5
```

`serve` expose la meme chose :

* `GET /api/decompile?frame=game&q=Guard&offset=0&limit=40` renvoie
  `{frame, total, matched, groups[]}` ;
* la page **`/code`** cherche dans les 5 473 groupes (champ de recherche,
  bouton « afficher plus »).

## 6. Limites

* Les **expressions d'extension** gardent leur numero : seule la table du
  runtime pour chaque `.mfx` les nommerait (`Mapload.expression 89`).
* Les actions et conditions d'extension non natives restent
  `KcArray.mfx : 95(...)`.
* L'execution ne simule ni les objets graphiques ni le pathfinding
  (`MMKPathPlanner.mfx`), donc les groupes qui en dependent restent hors
  couverture : `coverage()` les compte.
* Les valeurs alterables par instance ne sont pas dans les frames de ce jeu
  (20 octets par instance, sans charge) : elles sont ecrites a l'execution
  par les groupes, ce que le decompileur montre.
