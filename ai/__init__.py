"""Banc d'entrainement d'une IA de The Escapists (deep learning, sans LLM).

Tout tourne en local : aucune API, aucun modele de langage, aucun service
externe. Le paquet contient :

* ``gamemap`` : lecture des ressources decompilees (carte, tuiles, objets) ;
* ``course``  : le parcours du tutoriel transforme en mission d'evasion ;
* ``sim``     : le jeu de test (grille, gardiens, inventaire, recompenses) ;
* ``nn`` / ``model`` : un CNN + tete acteur-critique ecrit en NumPy ;
* ``bc`` / ``ppo``   : imitation du tutoriel puis renforcement (PPO) ;
* ``trainer`` : selection du meilleur modele toutes les 100 iterations ;
* ``server``  : la fenetre web (jeu a gauche, cerveau de l'IA a droite) ;
* ``live``    : branchement optionnel sur le vrai jeu Windows/Wine.

Les modules d'apprentissage n'importent NumPy qu'au moment de leur usage :
l'outillage de lecture de carte reste en bibliotheque standard.
"""

import sys

# Le depot peut etre monte en lecture seule : pas de .pyc.
sys.dont_write_bytecode = True
