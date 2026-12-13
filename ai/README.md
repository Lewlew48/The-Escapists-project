# IA de The Escapists

Système d'apprentissage dédié au jeu, **sans LLM et sans service externe** :
tout tourne dans le conteneur, sur l'écran virtuel où tourne le jeu.

```
écran du jeu ──► capture (192×144 en couleur, 4 images empilées) ─┐
HUD (horloge, menus) ────────────────────────────────┤
                                                     ▼
                                     CNN ──► LSTM ──► π (18 actions)
                                                     └► V (valeur)
                                                     └► HUD prédit (auxiliaire)
```

## Ce que l'IA voit et fait

- **Commandes** : les 18 actions de `ai/config.py` (déplacements ZQSD, action,
  interaction, combat, navigation de menus, inventaire, artisanat, valider,
  annuler, attendre) — envoyées au jeu par `xdotool`.
- **Informations affichées** : l'écran complet, plus le HUD lu sans OCR externe
  (`ai/hud.py` reconnaît les chiffres en comparant les glyphes à la police du
  jeu, `Data/fonts/Escapists.ttf`) : heure du jeu, ouverture de menu, etc.

## Boucle complète

1. **Enregistrer le tutoriel** — vous jouez normalement dans l'aperçu ; le
   lanceur capte les touches réellement pressées (`xinput test-xi2`) avec les
   images et le HUD, et les sauve dans `AI_DATA_DIR/demonstrations/*.npz`.
2. **Imitation** (`ai/bc.py`) — le réseau apprend vos actions sur ces
   démonstrations (entropie croisée + prédiction du HUD comme tâche auxiliaire).
3. **Renforcement** (`ai/ppo.py`) — PPO sur le jeu réel : le modèle joue,
   reçoit une récompense tirée de ce que le jeu affiche et s'améliore :
   - le temps du jeu avance (on survit, on progresse),
   - écrans jamais vus (exploration, découverte des menus d'artisanat),
   - argent gagné,
   - fin de partie (fenêtre du jeu fermée) = évasion détectée.
4. **Rejouer** — `ai play` fait jouer le meilleur modèle ; chaque passe
   améliore le checkpoint `best.pt`.

## Utilisation

Depuis l'interface (panneau « IA du jeu » sous l'écran) :

- **Enregistrer le tuto** : démarre/arrête l'enregistrement (jouez pendant ce
  temps) ;
- **Entraîner** : imitation puis PPO (20 mises à jour de 128 pas) ;
- **Laisser l'IA jouer** : 300 pas avec le meilleur modèle ;
- **Arrêter** : stoppe la tâche en cours.

La fenêtre annexe (« Vision de l'IA », à droite du jeu) montre l'image exacte
donnée au réseau et propose les mêmes commandes : **Lancer l'IA** (le meilleur
modèle joue jusqu'à l'arrêt) et **Arrêter l'IA**.

En ligne de commande, dans le conteneur :

```sh
docker compose -f docker-compose.base44.yml exec game sh -c '
  cd /app && PYTHONPATH=/app python3 -m ai.cli status
  PYTHONPATH=/app python3 -m ai.cli record --seconds 120 --label tuto
  PYTHONPATH=/app python3 -m ai.cli train --updates 50 --steps 128
  PYTHONPATH=/app python3 -m ai.cli play --steps 300
  PYTHONPATH=/app python3 -m ai.cli hud'
```

Hors conteneur (Windows, lanceur natif), la même chose fonctionne sans Docker :
la capture et les touches passent par Win32 (`ai/win32.py`) et les données vont
dans `ai-data/`. Il faut numpy, Pillow et, pour l'entraînement, PyTorch :

```bat
py -m pip install numpy pillow torch
py -m ai.cli hud --save capture.png
py -m ai.cli record --seconds 120
```

## Fichiers

| Fichier | Rôle |
| --- | --- |
| `config.py` | actions, dimensions, récompenses, chemins |
| `screen.py` | capture X11 ou Win32 → tenseurs |
| `control.py` | envoi des commandes (`xdotool` ou Win32) |
| `win32.py` | fenêtre, capture, clavier et souris sous Windows |
| `hud.py` | lecture des chiffres affichés (police du jeu) |
| `recorder.py` | enregistrement des démonstrations (images + touches) |
| `dataset.py` | chargement des épisodes |
| `model.py` | CNN + LSTM + têtes π/valeur/HUD |
| `bc.py` | imitation |
| `ppo.py` | renforcement (PPO), checkpoints, métriques |
| `env.py` | environnement : jeu réel, récompense, fin d'épisode |
| `cli.py` | `record`, `train`, `play`, `status`, `hud` |

Données et modèles : `AI_DATA_DIR` (`/game/ai` par défaut, volume persistant) —
`demonstrations/`, `checkpoints/`, `logs/`, `state.json`.

## Limites assumées

- La récompense est heuristique : elle lit l'écran, pas la mémoire du jeu.
  L'évasion est détectée par la fermeture de la fenêtre du jeu.
- Apprendre à s'échapper réellement demande beaucoup de parties : le pipeline
  tourne sur CPU (4 cœurs, sans GPU), comptez des heures pour voir des
  comportements utiles se stabiliser. Chaque `train` reprend le dernier
  checkpoint, donc l'entraînement s'améliore au fil des sessions.
- La lecture du HUD dépend du contraste de l'écran ; `ai hud --save /tmp/x.png`
  permet de vérifier ce qui est lu et d'ajuster `HUD_THRESHOLD`.
