# Évasion IA — un agent deep learning qui s'évade de The Escapists

Ce dépôt contient **le jeu décompilé** (`Data/`, les exécutables, l'outillage de
reverse engineering dans `re/`) et, par-dessus, un **banc d'entraînement
d'IA** : un agent apprend à s'évader de la prison du tutoriel, en local, sans
LLM et sans aucune connexion extérieure.

Tout est écrit en Python (NumPy pour le réseau, bibliothèque standard pour le
serveur). L'IA voit une image de tuiles, choisit parmi 22 actions (déplacements,
clics gauche/droit sur les tuiles voisines, action sur sa case), et la fenêtre
web de droite montre **toutes ses actions en direct**, sa vision, sa mission et
les métriques d'entraînement.

---

## 1. Démarrage rapide — le jeu de test IA complet

Prérequis : Python 3.10+ et les dépendances de l'IA.

```bash
pip install -r ai/requirements.txt
python -m ai.cli serve
```

Puis ouvrez **http://localhost:3000**.

* La **première** exécution imite le tutoriel (behavior cloning) pendant
  ~10–15 s ; les suivantes rechargent `ai-data/bc.npz` instantanément.
* La page s'ouvre immédiatement : à gauche le jeu, à droite le cerveau de l'IA.
* La démo joue la meilleure IA en boucle à **×10** (1 h de jeu simulé par
  partie, sauf évasion avant). Le curseur de vitesse va de ×1 à ×60.

> **Sur Base44** : le preview attend un serveur sur le port **3000**. La
> configuration d'environnement de cette app est gérée séparément sur la
> branche `Main`. Si le preview reste sur l'écran de chargement, lancez
> `python -m ai.cli serve` (ou demandez la configuration de l'environnement sur
> `Main`). La commande de démarrage à retenir est `python -m ai.cli serve`.

### Ce que vous voyez

| Zone | Contenu |
| --- | --- |
| Jeu (gauche) | La carte réelle du tutoriel (murs, sols, herbe, eau), les objets, le gardien et son cône de vision, la prisonnière/l'IA, l'objectif clignotant, l'horloge et l'inventaire. |
| Pilotage (droite) | **Entraîner** (PPO en arrière-plan), **Pause démo**, **Rejouer**, **Démo du tutoriel**, curseur de vitesse. |
| Journal des actions | Chaque action de l'IA : heure de jeu, action (↑, clic G →…), résultat, récompense. Les objectifs et l'évasion sont surlignés. |
| Mission | Les 10 objectifs du parcours, l'étape du tutoriel correspondante, les bonus (tenue de garde, pelle, tunnel). |
| Entraînement | Itérations, épisodes, taux d'évasion, meilleur temps, récompense, perte de valeur, KL, courbe des récompenses, et le journal des sélections. |
| Ce que voit l'IA | La grille 25 × 19 × 7 canaux réellement donnée au réseau. |

---

## 2. Comment l'IA apprend (sans LLM)

### Les données : tout vient des ressources décompilées

| Ressource | Utilisation |
| --- | --- |
| `Data/Maps/tutorial.map` | Géométrie réelle : cellule, couloir, porte de la cour, **clôture**, réseau de **gaines** (964 cases reliées), objets, zones. |
| `Data/images/tiles_perks.gif` | Atlas 4 × 25 tuiles de 16 px, déchiffré à la volée et affiché dans le jeu. |
| `Data/images/ground_perks.gif` | Sol de la prison. |
| `re/data/objects.json` | Registre des 103 objets plaçables (bureau, gaine, lit, cache…). |
| `Data/data_eng.dat` (section `Tut`) | Les 18 étapes du tutoriel anglais, reprises dans la mission et dans la politique experte. |
| `re/tools/escapists` | Déchiffrement Blowfish, lecture des cartes, des textes et des objets. |

### Le parcours (les 10 objectifs)

Le tutoriel est transformé en une chaîne d'objectifs, avec les coordonnées
réelles de la carte :

1. Ouvrir le bureau → tournevis + pince.
2. Déplacer le bureau sous la gaine `(64,38)`.
3. Monter sur le bureau.
4. Visser/dévisser la gaine (3 clics).
5. Entrer dans la gaine.
6. Ramper dans le réseau de gaines jusqu'à la grille du couloir `(75,41)`.
7. Descendre dans le couloir.
8. Rejoindre la porte de la cour `(79,50)`.
9. Couper la clôture `(80,50)` (3 clics).
10. Franchir et courir vers l'est → **évasion**.

Les portes de cellule sont verrouillées : la **seule** sortie est la gaine.
Un gardien patrouille le couloir avec un cône de vision ; se faire repérer
renvoie en cellule (+2 min, pénalité). Les bonus du tutoriel (acheter la tenue
de garde à Durden, fouiller la cache, creuser un tunnel avec la pelle) sont
facultatifs et rapportent des points.

### L'observation

* **Image** : fenêtre de 25 × 19 tuiles centrée sur l'IA, 7 canaux —
  sol praticable, murs, objets interactifs, gardiens, IA, objectif, et un
  **gradient de distance** vers l'objectif (pour se repérer dans les gaines).
* **Scalaires** (16) : avancement de l'objectif, temps restant, inventaire,
  bureau ouvert/déplacé, gaine ouverte, couche (surface/gaine/souterrain),
  déguisement, combat, danger, progression de découpe.

### Les actions (22)

4 déplacements (haut, bas, gauche, droite), **8 clics gauches** sur les tuiles
voisines (y compris les diagonales), **8 clics droits**, et 1 action sur sa
propre case (descendre par la grille, ressortir du tunnel…). Les clics droits
servent à soulever/poser le bureau, prendre la pelle, commercer, creuser.

### Le réseau

Un CNN acteur-critique écrit **à la main en NumPy** :

```
7 canaux (+ 16 scalaires diffusés) → conv 3×3 (12 filtres, pas 2)
→ ReLU → conv 3×3 (24 filtres) → ReLU → 128 dense → 22 logits + 1 valeur
```

~400 000 paramètres, entraînable sur un CPU. `ai/nn.py` contient la
convolution (`im2col`), les couches denses, ReLU, softmax et Adam ;
`ai/model.py` assemble le réseau et sa rétropropagation.

### L'entraînement en deux temps

1. **Imitation du tutoriel** (`ai/bc.py`) : une politique experte
   (`ai/expert.py`) joue le parcours, le CNN apprend à reproduire ses actions.
   Puis **DAgger** : l'IA joue, on étiquette ses propres états avec l'action de
   l'expert, et on recommence. C'est ce qui lui donne tout de suite le bon
   comportement (évasion en 131 pas).
2. **Renforcement PPO** (`ai/ppo.py`) : l'IA améliore sa politique avec les
   récompenses (progression, objectifs, évasion, temps restant, pénalités).
   Un **ancrage KL** vers la politique d'imitation évite qu'elle oublie le
   parcours en explorant.

### La sélection toutes les 100 itérations

Toutes les `EVAL_EVERY = 100` itérations, la politique est évaluée sur
plusieurs parties. On garde la meilleure selon :

1. le **taux d'évasion**,
2. le **moins de pas** pour s'évader,
3. sinon l'objectif le plus avancé,
4. puis la récompense moyenne.

Le meilleur modèle est sauvegardé (`ai-data/best.npz`), la démo joue
immédiatement cette version, et **l'entraînement repart de ses poids**
(élitisme). Le journal des sélections l'affiche dans la fenêtre de droite.

### Le temps

1 pas = 5 secondes de jeu ; une partie dure **1 heure de jeu** (720 pas), sauf
évasion avant. À ×10, une partie dure ~6 minutes en temps réel ; à ×60, ~1
minute. L'entraînement, lui, tourne à pleine vitesse en arrière-plan.

---

## 3. Ligne de commande

Depuis la racine du dépôt :

```bash
python -m ai.cli serve                    # fenêtre web sur le port 3000
python -m ai.cli expert --episodes 3      # vérifie que le parcours est gagnable
python -m ai.cli train --iterations 100   # imitation puis 100 itérations PPO
python -m ai.cli play --episodes 5        # fait jouer la meilleure IA
python -m ai.cli bench --episodes 10      # mesure le taux d'évasion
python -m ai.cli status                   # fichiers et modèles présents
```

Exemple de sortie de l'expert :

```json
{"escaped": true, "steps": 131, "time": 655, "reward": 22.78,
 "objective": 10, "caught": 0}
```

Les données et modèles vont dans `ai-data/` (ignoré par Git) :
`bc.npz`, `best.npz`, `bc.json`.

### Tests

```bash
python -m unittest discover -s ai/tests -t . -v
```

Les tests couvrent la carte (dimensions, gaines, clôture, porte verrouillée),
le simulateur (observation, limite de temps, évasion de l'expert) et le réseau
(formes, **vérification numérique des gradients**, sauvegarde/rechargement).

---

## 4. Mode « vrai jeu » (Windows natif ou Wine)

Le simulateur est le banc d'entraînement **vérifié**. Le module `ai/live.py`
est le pont vers le jeu réel ; il demande le vrai jeu Windows (ou Wine + X11
avec `xdotool` et ImageMagick) et Pillow.

```bash
# 1. met la langue en anglais, lance le jeu, valide PLAY,
#    attend la seconde fenêtre (celle du jeu) et la met au premier plan
python -m ai.cli live --launch

# 2. capture la fenêtre, localise la grille 16 px et affiche le joueur détecté
python -m ai.cli live --calibrate --save capture.png

# 3. fait jouer la meilleure IA dans le vrai jeu (expérimental)
python -m ai.cli live --play --steps 500 --keys azerty
```

Points importants :

* **La langue est forcée en anglais** : `settings.cfg` passe à `Lang=eng` (et
  `3DMGAME.ini` à `Language=english`) avant le lancement.
* **Le launcher se ferme** quand on valide PLAY : le module attend la
  **seconde** fenêtre (grande, ≥ 800 × 600), pas la petite du launcher.
* **Touches** : le jeu est en AZERTY (écran REMAP KEYS fourni) — `Z` haut,
  `S` bas, `Q` gauche, `D` droite, `A` action 1, `E` action 2, `Espace`
  combat. `--keys qwerty` bascule sur W/A/S/D.
* **Vision** : capture de toute la zone cliente, localisation de la grille par
  comparaison avec la carte décompilée (phase 0–15 px + décalage caméra),
  clics sur les centres des tuiles voisines.
* **Limite honnête** : ce mode n'est pas couvert par les tests automatiques de
  ce dépôt (il faut le vrai jeu). L'observation du mode live est une
  adaptation de l'image réelle ; la politique est entraînée dans le
  simulateur, donc le transfert direct est **expérimental**. Le mode
  simulateur, lui, est vérifié de bout en bout (évasion en 131 pas).

---

## 5. Architecture des fichiers

| Fichier | Rôle |
| --- | --- |
| `ai/config.py` | Carte, actions, temps, récompenses, hyperparamètres. |
| `ai/gamemap.py` | Lecture de `tutorial.map`, graphe surface + gaines, distances. |
| `ai/course.py` | Objectifs du tutoriel, coordonnées réelles, textes. |
| `ai/sim.py` | Le jeu de test : joueur, gardien, inventaire, clics, récompenses. |
| `ai/vision.py` | Observation 7 canaux + 16 scalaires. |
| `ai/nn.py` | Convolution, dense, ReLU, Adam en NumPy. |
| `ai/model.py` | CNN acteur-critique et rétropropagation. |
| `ai/expert.py` | Politique experte (le « professeur »). |
| `ai/bc.py` | Imitation + DAgger. |
| `ai/ppo.py` | PPO, GAE, évaluation. |
| `ai/trainer.py` | Boucles d'entraînement/démo, sélection toutes les 100 itérations. |
| `ai/server.py` | Serveur HTTP local (page, états JSON, atlas déchiffré). |
| `ai/web/` | La fenêtre : jeu à gauche, cerveau de l'IA à droite. |
| `ai/live.py` | Pont optionnel vers le vrai jeu (capture, touches, clics). |
| `ai/cli.py` | Commandes `serve`, `expert`, `train`, `play`, `bench`, `status`, `live`. |
| `ai/tests/` | Tests du simulateur et du réseau. |

Le dossier `re/` contient l'outillage de reverse engineering d'origine
(cartes, textes, atlas, exécutables MMF2) ; `ai/` ne fait que le consommer.

---

## 6. Dépannage

| Symptôme | Solution |
| --- | --- |
| `ModuleNotFoundError: numpy` | `pip install -r ai/requirements.txt` |
| Le preview Base44 reste sur l'écran de chargement | Le serveur doit écouter sur le port 3000 : `python -m ai.cli serve`. La configuration d'environnement est gérée sur `Main`. |
| Premier lancement lent (~15 s) | C'est l'imitation du tutoriel ; ensuite `ai-data/bc.npz` est réutilisé. |
| Le port 3000 est occupé | `python -m ai.cli serve --port 3001` (le preview Base44 attend 3000). |
| Pas de tuiles dans le jeu | Vérifier `Data/images/tiles_perks.gif` et `ground_perks.gif`. |
| La démo tourne mais pas l'entraînement | Cliquer **Entraîner** ; la sélection n'apparaît qu'après 100 itérations (~1 min). |
| Le mode `live` ne trouve pas la fenêtre | Lancer le jeu d'abord (`--launch`), vérifier le titre « Escapists » et la taille ≥ 800 × 600. |

---

## 7. Notes

* **Aucun LLM, aucune connexion extérieure** : le réseau, l'entraînement, le
  serveur et le rendu tournent en local.
* L'IA apprend sur une **copie jouable** du tutoriel construite à partir des
  données décompilées ; elle ne modifie ni les fichiers du jeu ni ses sauvegardes.
* Le jeu est un jeu solo : l'agent ne fait que jouer sa propre partie.
