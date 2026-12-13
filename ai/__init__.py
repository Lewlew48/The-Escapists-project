"""Système d'apprentissage pour The Escapists.

Aucun LLM, aucun service externe : tout tourne sur la machine du jeu, dans le
conteneur (X11 : capture d'images + xdotool) ou nativement sous Windows
(capture et touches Win32, voir `ai/win32.py`).
"""

import sys

# Le dépôt est monté en lecture seule dans le conteneur : pas de .pyc.
sys.dont_write_bytecode = True
