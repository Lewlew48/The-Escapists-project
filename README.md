# The Escapists — jeu de base décompilé

Le jeu complet (`Data/`, les exécutables, la musique) et l'outillage qui le
**décompile** : cartes chiffrées, atlas de tuiles, textes, objets, répliques et
conteneur MMF2 des exécutables. Tout est en Python, bibliothèque standard seule
(Pillow uniquement pour le rendu PNG).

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

### Mécaniques du mode jeu

Modules de `re/tools/escapists/web/js/` (données tirées de `items_`/`data_<lang>.dat`
et des objets posés sur les cartes) :

* `jobs.js` — les 10 emplois du tableau des tâches (entretien, jardinage,
  couture, laverie, menuiserie, métal, manutention, bibliothèque, courrier,
  cuisine) : sources, machines ou atelier (**F** avec la matière en main),
  dépôts, flaques et mauvaises herbes, quota de 10 et paie ;
* `security.js` — camouflage avec **F** (poster ou faux mur sur un mur cassé,
  fausse clôture, fausse grille depuis un bureau ; **E** pour le reprendre),
  trou de tunnel caché sous un bureau, découvertes des gardiens (motifs
  `[Caught]`), ronde nocturne et mannequin (**F** près de ton lit), caméras
  aveuglées par les objets `CamDis`, tireurs des tours en alerte maximale ;
* `social.js` — opinion des détenus (cadeaux via « Donner », faveurs, coups),
  détenus hostiles qui attaquent selon `FightFreq`, déclin quotidien des stats
  non entraînées.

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
`coverage` dans la réponse) : les actions des gardiens et des PNJ, et les
objets graphiques. Deux règles rendent l'horaire fidèle : une condition non
décodée supposée vraie n'active ni ne désactive de conteneur (sinon
« sleeping » ou « Lockdown (new) » basculaient la journée), et une heure où
aucun groupe n'écrit `Lesson` garde la routine précédente (extinction des
feux de 23:00 à 08:00 en MinSec). `coverage()` donne le nombre de
groupes entièrement interprétables.

## Ligne de commande

Depuis `re/tools` :

```bash
python -m escapists maps
python -m escapists render tutorial --zones   # tutorial.png
python -m escapists map alca --json
python -m escapists exe info
```

Tests :

```bash
python -m unittest discover -s re/tests -v
```

## Documentation

Tout le détail des formats (chiffrement Blowfish, cartes, données texte, moteur
MMF2, outillage) est dans **[re/README.md](re/README.md)** et `re/docs/`.
