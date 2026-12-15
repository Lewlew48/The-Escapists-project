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
