"""Système d'apprentissage pour The Escapists.

Aucun LLM, aucun service externe : tout tourne dans le conteneur, sur l'écran
virtuel du jeu (capture d'images + xdotool pour les commandes).
"""

import sys

# Le dépôt est monté en lecture seule dans le conteneur : pas de .pyc.
sys.dont_write_bytecode = True
