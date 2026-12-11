# Lanceur web

Page servie sur le port 3000 qui démarre le jeu Windows et le diffuse dans le
navigateur : un bouton « Lancer le jeu », puis l'écran du jeu en plein cadre,
clavier et souris compris.

## Fonctionnement

Le jeu est un binaire Windows 32 bits (Multimedia Fusion 2). Il tourne donc dans
un conteneur Linux :

| Brique | Rôle |
| --- | --- |
| `Xorg` + pilote `dummy` (`xorg.conf`) | écran virtuel 1280x720 avec GLX et Composite |
| `Wine` 11 (WineHQ) | exécute `TheEscapists.exe` |
| `x11vnc` | expose l'écran virtuel en RFB sur `127.0.0.1:5900` |
| `websockify` | traduit RFB en WebSocket sur `127.0.0.1:6080` |
| `server.js` (Node, sans dépendance) | page web, API de lancement, proxy WebSocket |
| `novnc` (`/vnc/`) | client VNC embarqué dans la page |

Points importants :

- Le jeu est lancé avec `wine explorer /desktop=Escapists,1280x720`, c'est-à-dire
  dans un « bureau virtuel » Wine. Sans lui, Direct3D dessine hors écran et le
  flux VNC reste noir.
- Wine 8 (paquet Debian) ne présente pas les images du jeu : l'image utilise
  `winehq-stable` (Wine 11).
- Seul le port 3000 est public ; le VNC n'écoute qu'en local et passe par le
  proxy de `server.js` sur `/vnc/websockify`.
- Les fichiers du jeu sont copiés au premier démarrage de `/app` vers le volume
  `game-data` (sauvegardes conservées, dépôt intact) ; le préfixe Wine vit dans
  le volume `wine-prefix`.

## API

| Route | Effet |
| --- | --- |
| `POST /api/launch` | démarre le jeu (attend l'apparition de la fenêtre) |
| `POST /api/restart` | arrête puis relance |
| `POST /api/stop` | ferme le jeu (`wineserver -k`) |
| `GET /api/status` | `{ running, startedAt }` |
| `GET /health` | sonde de santé du conteneur |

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
