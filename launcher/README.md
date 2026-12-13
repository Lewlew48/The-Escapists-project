# Lanceur web

Page servie sur le port 3000 qui démarre le jeu Windows et le diffuse dans le
navigateur : un bouton « Lancer le jeu », puis l'écran du jeu en plein cadre,
clavier et souris compris.

## Fonctionnement

Le jeu est un binaire Windows 32 bits (Multimedia Fusion 2). Il tourne donc dans
un conteneur Linux :

| Brique | Rôle |
| --- | --- |
| `Xorg` + pilote `dummy` (`xorg.conf`) | écran virtuel 1280x750 avec GLX et Composite |
| `companion.py` (Python/Tk) | vision de l'IA, à droite du jeu (image réseau, HUD, état de la tâche) |
| `Wine` 11 (WineHQ) | exécute `TheEscapists.exe` |
| `x11vnc` | expose l'écran virtuel en RFB sur `127.0.0.1:5900` |
| `websockify` | traduit RFB en WebSocket sur `127.0.0.1:6080` |
| `server.js` (Node, sans dépendance) | page web, API de lancement, proxy WebSocket |
| `novnc` (`/vnc/`) | client VNC embarqué dans la page |

Points importants :

- La fenêtre annexe est l'interface de vision de l'IA : elle capture la fenêtre
  du jeu toutes les 0,5 s, y affiche l'image 192 × 144 en couleur donnée au
  réseau, l'heure lue dans le HUD (`ai/hud.py`) et l'état de la tâche, interrogé
  sur `/api/ai/status` (enregistrement, entraînement, jeu). Ses boutons
  « Lancer l'IA » et « Arrêter l'IA » appellent `/api/ai/play` et
  `/api/ai/stop`.
- Le jeu est lancé avec `wine explorer /desktop=Escapists,960x750`, c'est-à-dire
  dans un « bureau virtuel » Wine. Sans lui, Direct3D dessine hors écran et le
  flux VNC reste noir.
- Wine 8 (paquet Debian) ne présente pas les images du jeu : l'image utilise
  `winehq-stable` (Wine 11).
- Seul le port 3000 est public ; le VNC n'écoute qu'en local et passe par le
  proxy de `server.js` sur `/vnc/websockify`.
- Les fichiers du jeu sont copiés au premier démarrage de `/app` vers le volume
  `game-data` (sauvegardes conservées, dépôt intact) ; le préfixe Wine vit dans
  le volume `wine-prefix`.

## Tout lancer d'un coup

Une seule commande démarre l'écran virtuel, le VNC et le serveur web ; ensuite un
seul clic lance le jeu **et** la fenêtre annexe :

```sh
docker compose -f docker-compose.base44.yml up -d --build
# puis, dans l'aperçu : « Lancer le jeu »
```

### Sous Windows, sans Docker ni Wine

Le jeu est un exécutable Windows : sur un PC Windows il n'a besoin ni de
conteneur ni de Wine. Un petit lanceur natif démarre le jeu **et** la fenêtre
annexe, puis place celle-ci juste à droite du jeu :

```bat
local\lancer-le-jeu.bat
:: ou, en ligne de commande
py local\launch.py
```

Prérequis : Python 3 pour Windows (Tkinter est inclus), plus numpy et Pillow
pour la vision :

```bat
py -m pip install numpy pillow
```

Le lanceur utilise `TheEscapists.exe` à la racine du dépôt et
`launcher/companion.py` ; l'annexe reste ouverte quand vous quittez le jeu et
peut être fermée séparément. La vision passe par Win32 (`ai/win32.py`) :
l'annexe capture la fenêtre du jeu, lit le HUD et affiche l'image 192 × 144 en
couleur reçue par le réseau. Sans numpy/Pillow elle s'ouvre quand même et
indique la commande à lancer. Ses boutons « Lancer l'IA » / « Arrêter l'IA »
passent par l'API du lanceur web : en natif, utilisez `py -m ai.cli play`.

Le `.bat` ne sert qu'à démarrer le jeu et l'annexe : le jeu ne le lit pas.
Laissez le jeu en mode fenêtré (option du jeu), sinon il occupe tout l'écran et
masque l'annexe.

Pour enregistrer, entraîner ou faire jouer l'IA en local, installez aussi
PyTorch (`py -m pip install torch`) puis, depuis la racine du dépôt :

```bat
py -m ai.cli record --seconds 120
py -m ai.cli train --updates 20 --steps 128
py -m ai.cli play --steps 300
```

Les données vont dans `ai-data/` (ou `AI_DATA_DIR`).

### Sans Base44, en conteneur (Linux, macOS, Windows)

Rien ne dépend de Base44 : tout (écran virtuel, jeu, fenêtre annexe) tourne
dans le conteneur. Depuis la racine du dépôt, avec Docker installé :

```sh
BASE44_PROJECT_ROOT=$PWD docker compose -f docker-compose.base44.yml up -d --build
# puis http://localhost:3000 → « Lancer le jeu »
```

Le premier lancement construit l'image (téléchargement de Wine, quelques
minutes) ; les suivants sont immédiats. La fenêtre annexe s'ouvre de la même
façon que dans l'aperçu Base44, à droite du jeu.

L'équivalent en ligne de commande :

```sh
curl -X POST http://localhost:3000/api/launch   # jeu + fenêtre annexe
curl -X POST http://localhost:3000/api/restart  # relance les deux
curl -X POST http://localhost:3000/api/stop     # ferme les deux
```

La fenêtre annexe est `launcher/companion.py` (Python 3 + Tkinter). Elle s'ouvre
à droite du jeu (320x750) ; sa position et sa taille se règlent par
`COMPANION_X`, `COMPANION_Y`, `COMPANION_WIDTH` et `COMPANION_HEIGHT`. Éditez ce
fichier puis cliquez sur « Relancer » pour la mettre à jour.

## API

| Route | Effet |
| --- | --- |
| `POST /api/launch` | démarre le jeu (attend l'apparition de la fenêtre) |
| `POST /api/restart` | arrête puis relance |
| `POST /api/stop` | ferme le jeu (`wineserver -k`) |
| `GET /api/status` | `{ running, startedAt }` |
| `GET /health` | sonde de santé du conteneur |
| `GET /api/ai/status` | tâche IA en cours, état, journal |
| `POST /api/ai/record/start` / `record/stop` | enregistrement du tutoriel |
| `POST /api/ai/train` | imitation puis renforcement |
| `POST /api/ai/play` | le modèle joue |
| `POST /api/ai/stop` | stoppe la tâche IA |

## IA dédiée au jeu

Sous l'écran, le panneau « IA du jeu » pilote un système d'apprentissage complet,
sans LLM ni service externe (PyTorch CPU dans le conteneur) :

- **Enregistrer le tuto** : capture l'écran, le HUD et vos touches pendant que
  vous jouez ;
- **Entraîner** : imitation des démonstrations, puis renforcement (PPO) sur le
  jeu réel ;
- **Laisser l'IA jouer** : le meilleur modèle joue tout seul ;
- **Arrêter** : stoppe la tâche en cours.

Actions, récompenses, checkpoints et limites : [`ai/README.md`](../ai/README.md).

## Développement

Lancer la pile :

```sh
docker compose -f docker-compose.base44.yml up -d --build
```

`server.js` et `public/` sont montés depuis le dépôt : `node --watch` redémarre
le serveur à chaque modification. Pour tester le jeu lui-même :

```sh
docker compose -f docker-compose.base44.yml exec game wine --version
docker compose -f docker-compose.base44.yml logs -f game
```

Un premier lancement prend quelques secondes (démarrage de Wine) ; le bouton
reste sur « Démarrage du jeu… » jusqu'à ce que la fenêtre soit prête.
