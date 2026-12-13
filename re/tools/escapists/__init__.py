"""Outillage de reverse engineering pour The Escapists (Python 3.9+).

Modules :

* :mod:`escapists.blowfish` / :mod:`escapists.crypto` — chiffrement Blowfish du jeu ;
* :mod:`escapists.inifile` — dialecte INI du jeu ;
* :mod:`escapists.maps` — cartes ``Data/Maps/*.map`` ;
* :mod:`escapists.gamedata` — ``data_*.dat``, ``items_*.dat``, ``speech_*.dat``, ``val.dat`` ;
* :mod:`escapists.objects` — registre des objets plaçables ;
* :mod:`escapists.render` — rendu PNG d'une carte (Pillow) ;
* :mod:`escapists.exe` — executable MMF2 : PE, conteneur PAMU, chunks ;
* :mod:`escapists.anaconda` — transformation Anaconda des chunks chiffres ;
* :mod:`escapists.mmf2` — banques images/sons/objets, frames, instances, evenements ;
* :mod:`escapists.png` — ecriture PNG minimale, sans dependance ;
* :mod:`escapists.cli` — ligne de commande (``python -m escapists``).
"""

__all__ = ["blowfish", "crypto", "inifile", "maps", "gamedata", "objects",
           "render", "exe", "anaconda", "mmf2", "png"]
