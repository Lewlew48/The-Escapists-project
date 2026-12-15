# The Escapists — jeu de base décompilé

Le jeu complet (`Data/`, les exécutables, la musique) et l'outillage qui le
**décompile** : cartes chiffrées, atlas de tuiles, textes, objets, répliques,
conteneur MMF2 des exécutables et groupes d'événements rendus en clair. Tout
est en Python, bibliothèque standard seule (Pillow uniquement pour le rendu
PNG).

Ce dépôt ne contient plus de banc d'entraînement d'IA : le travail sur le deep
learning a été retiré, il reste le jeu de base et sa décompilation.

## Aperçu : le jeu décompilé dans le navigateur

```bash
pip install -r re/requirements.txt   # Pillow, pour le rendu des cartes
cd re/tools
python -m escapists serve --port 3000
```

La page affiche les 18 cartes réelles du jeu, rendues depuis `Data/Maps/*.map`
(déchiffrées) et les atlas de tuiles de `Data/images`, avec les couches murs,
gaines, toit et sous-sol, les zones et les objets décodés.

### Jouer : `/jeu?map=<carte>`

Contrôles au clavier :

* **ZQSD / flèches** pour marcher, **E** interagir, **F** utiliser l'objet en
  main, **Espace** frapper, **1-6** choisir un emplacement, **X** poser,
  **R** porter ou poser un bureau, **C** bricolage, **I** profil.

### Les horaires viennent des événements du jeu

`re/tools/escapists/logic.py` **interprète** les groupes d'événements de la
frame « game » (5 473 groupes) au lieu de rejouer une table écrite à la main :

* conditions `System -3` (comparer deux valeurs), `System -16` (déclencheur
  nommé), blocs **OU** (`System -24`), actions `nvar 80/81/88` (variables
  nommées) et `System 14` (déclencher un événement) ;
* expressions : constantes, variables nommées, `INI_DATA` (`data_<lang>.dat`).

La routine d'une journée est obtenue en exécutant les groupes qui comparent
`T_hour` : heures, texte de la routine, période libre/travail et verrous de
portes sortent du binaire, et la page `/jeu` les charge via `/api/logic`. Ce
que l'interpréteur ne décode pas encore est **signalé** (`ignored`,
`coverage` dans la réponse) : les expressions et actions propres aux
extensions, et les objets graphiques. `coverage()` donne le nombre de groupes
entièrement interprétables.

### Le code du jeu : `/code`

`re/tools/escapists/decompile.py` rend chaque groupe d'événements en texte,
avec la grammaire des expressions du runtime (opérateurs `Plus` / `Minus`,
`AlterableValue`, `GlobalString`, variables nommées, arguments imbriqués) :

```
groupe 1795 · ligne 0 · Code > Schedules
   SI    Var("T_min") == 0
   SI    Var("MinTickover") == 0
   ALORS Var("refreshed_desks") = 0
   ALORS Var("MinTickover") = 1
   ALORS activer groupe "Hour tickover"
```

La page **`/code`** cherche dans les 5 473 groupes de la frame « game »
(`/api/decompile`) ; ce qui n'est pas dans la table du runtime est signalé
(`?(System 999)`, `Mapload.expression 89`), jamais inventé. Le détail de la
grammaire est dans **[re/docs/09-decompilation.md](re/docs/09-decompilation.md)**.

## Ligne de commande

Depuis `re/tools` :

```bash
python -m escapists maps
python -m escapists render tutorial --zones   # tutorial.png
python -m escapists map alca --json
python -m escapists exe info
python -m escapists decompile --grep Guard --limit 20   # code en clair
```

Tests :

```bash
python -m unittest discover -s re/tests -v
```

## Documentation

Tout le détail des formats (chiffrement Blowfish, cartes, données texte, moteur
MMF2, outillage) est dans **[re/README.md](re/README.md)** et `re/docs/`.
