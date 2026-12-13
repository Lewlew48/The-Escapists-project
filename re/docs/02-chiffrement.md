# 02 — Chiffrement des ressources

## Algorithme

| Parametre | Valeur |
| --- | --- |
| Algorithme | Blowfish |
| Mode | ECB |
| Remplissage | aucun (`NoPadding`), zeros en fin de fichier |
| Cle | `mothking` (8 octets ASCII) |
| Taille de bloc | 8 octets |
| Ordre des mots dans un bloc | **little-endian** |
| Calendrier de cle | standard (big-endian) |

La seule difference avec un Blowfish de reference est la lecture de chaque bloc
de 8 octets comme deux mots de 32 bits little-endian — c'est la variante
« blowfish-compat » utilisee par mcrypt. Un Blowfish standard (ou celui de la
JCE / de `pycryptodome`) avec la meme cle ne rend pas le texte clair.

## Fichiers concernes

| Fichier | Contenu clair |
| --- | --- |
| `Data/Maps/*.map` (18) | texte INI complet de la carte |
| `Data/images/tiles_*.gif` (18) | GIF89a de 64x400 px |

Ne sont **pas** chiffres : `ground_*.gif`, `Data/images/custom/*.gif`,
`Data/*.dat`, `Music/*.ogg`, `settings.cfg`, `3DMGAME.ini`.

## Comment le format a ete identifie

1. Les `.map` font tous un multiple de 8 octets, avec une entropie de 5,5 a 6,9
   bits/octet : ni du texte, ni de la compression.
2. Le test de periodicite donne un pic net a la distance 8 (48 % d'octets
   identiques a `i` et `i+8`, contre ~0,4 % attendu au hasard) : le clair est
   structure par blocs de 8 octets, donc ECB.
3. Des blocs de 16 octets identiques se repetent jusqu'a 1439 fois de suite :
   signature d'un mode ECB sur des donnees repetitives (des tuiles).
4. Le dechiffrement Blowfish ECB avec `mothking` en lecture little-endian des
   mots rend un texte INI valide (`[Info]`, `[Tiles]`, ...) sur les 18 cartes.

L'editeur communautaire EscapistsEditor (MIT) documente la meme cle mais
inverse le tableau d'octets avant un dechiffrement big-endian ; sur cette
version du jeu, cette astuce ne reproduit pas le clair, alors que la lecture
little-endian des mots, si.

## Utilisation

```bash
cd re/tools
python -m escapists decrypt ../Data/Maps/tutorial.map --out /tmp/tutorial.txt
python -m escapists encrypt /tmp/tutorial.txt --out /tmp/tutorial.map
```

En Python :

```python
from escapists import crypto

clair = crypto.decrypt(open("Data/Maps/tutorial.map", "rb").read())
chiffre = crypto.encrypt(clair)
```

Le chiffrement ajoute des zeros jusqu'au multiple de 8 ; au dechiffrement ces
zeros de fin sont retires. Une carte reecrite puis rechargee par le jeu doit
conserver ses sections et son ordre de lignes.
