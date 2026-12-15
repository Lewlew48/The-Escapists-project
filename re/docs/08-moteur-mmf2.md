# 08 — Moteur MMF2 : conteneur, banques et evenements

Tout le jeu (images, sons, objets, frames, evenements) est compile **dans**
les executables Multimedia Fusion 2. Ce document decrit les formats lus par
`escapists.exe`, `escapists.anaconda` et `escapists.mmf2`, verifies sur les
trois binaires du depot.

| Executable | Build | Images | Sons | Objets | Frames | Groupes d'evenements |
| --- | --- | --- | --- | --- | --- | --- |
| `TheEscapists.exe` (lanceur) | 284 | 17 | 0 | 13 | 1 | 37 |
| `TheEscapists_eur.exe` (jeu) | 286 | 3 962 | 26 | 774 | 12 | 8 278 |
| `Editor/editor_eur.exe` | 284 | 254 | 0 | 260 | 12 | 1 023 |

## 1. PE et conteneur `PAMU`

L'application compilee occupe la **surcouche** du PE : tout ce qui suit la
derniere section. La surcouche commence par le magic `wwww`, puis un
conteneur `PAMU` :

```
offset  taille  contenu
0       4       "wwww"
4       4       version du runtime (0x0302 = 770)
8       4       inconnu (3)
12      4       build (284 ou 286)
16      ...     suite de chunks
```

Un chunk fait 8 octets d'en-tete puis sa charge utile :

```
id      u16    identifiant (0x2224, 0x3333, 0x6666...)
flags   u16    mode de compression
taille  u32    taille de la charge utile
```

La suite se termine par le chunk `0x7f7f` (« Last Chunk »). Les noms des
identifiants sont ceux de CTFAK ; les principaux :

| Chunk | Nom | Contenu |
| --- | --- | --- |
| `0x2223` | Header | en-tete de l'application |
| `0x2224` / `0x2225` / `0x223b` | Name / Author / Copyright | metadonnees (UTF-16LE) |
| `0x222e` / `0x222f` | App Editor/Target-Filename | chemin du `.mfa`, chemin de sortie |
| `0x2229` | Frame Items | banque d'objets |
| `0x2232` / `0x2233` | Global Values / Strings | variables globales (chiffrees Anaconda) |
| `0x3333` | Frame | une frame (12 occurrences dans le jeu) |
| `0x6666` / `0x6668` | Images / Sounds | banques de ressources |
| `0x7f7f` | Last Chunk | fin du conteneur |

### Modes de compression (`flags`)

| Valeur | Sens |
| --- | --- |
| `0` | charge utile brute |
| `1` | zlib : `taille decompressee (u32)`, `taille compressee (u32)`, flux |
| `2` | LZX : uniquement le chunk `Protection` (`0x2242`), non decode |
| `3` | transformee Anaconda (voir section 2) |

Les chunks de premier niveau sont en clair ou zlib ; seuls les variables
globales sont en Anaconda. Dans les frames, les trois modes coexistent.

## 2. Transformation Anaconda (mode 4)

Clickteam chiffre certains chunks avec un algorithme maison, appele Anaconda
d'apres le projet qui l'a documente. Il n'y a **pas de cle stockee** : la cle
est derivee des metadonnees et du build.

### Derivation de la cle

```
build > 285 : nom + copyright + editeur   (chunks 0x2224, 0x223b, 0x222e)
build <= 285: editeur + nom + copyright
```

Chaque chaine UTF-16LE est compactee (`transform_part`) : les octets nuls sont
supprimes, un caractere `\u00e9` donne deux octets `e9 00`. La concatenation
est tronquee a 128 octets, completee a 256, puis melangee par
`prepare_transform` (paires d'octets, xor avec un LFSR de graine 54, somme de
controle finale). Le resultat est la cle de 256 octets.

### Dechiffrement d'un chunk

```
u32 taille_compressee (chiffre)
flux Anaconda
```

1. retirer les 4 octets d'en-tete ;
2. si `(id & 1)` et `build > 285`, xor du premier octet avec
   `(id & 0xff) ^ (id >> 8)` ;
3. `transform` : RC4-like sur une table de 256 octets initialisee par la cle
   (graine 54) ;
4. lire `taille_compressee` puis decompresser le flux zlib.

Verification : les 12 frames des deux executables se decodent sans erreur, et
la cle de build 286 differe bien de celle de build 284 (ordre des
metadonnees).

## 3. Banque d'images (`0x6666`)

```
u32 nombre
par image :
  u32 handle_stocke        (handle = handle_stocke - 1 depuis le build 284)
  u32 taille_decompressee  (ignoree)
  u32 taille_compressee
  flux zlib de taille_compressee

flux decompresse :
  u32 checksum, u32 references, u32 taille_pixels
  u16 largeur, u16 hauteur
  u8  mode graphique, u8 flags
  u16 inconnu
  i16 hotspot_x, hotspot_y, action_x, action_y
  u8  transparence r, g, b, a
  pixels[taille_pixels]
```

`flags & 0x10` indique un **plan alpha separe**. `flags & 0x08` (LZX/LZ4)
n'apparait pas dans ce jeu. Toutes les images sont en **mode 4** (24 bits).

### Disposition des pixels (mode 4)

* plan couleur : `largeur * 3` octets par rangee, en ordre **BGR** (comme un
  DIB Windows), complete a un nombre **pair** de pixels (donc +3 octets quand
  la largeur est impaire) ;
* plan alpha (si `flags & 0x10`) : `largeur` octets par rangee, rangee alignee
  sur 4 octets (donc +0 a +3 octets) ;
* sans plan alpha, la couleur de transparence sert de masque (canal alpha = 0).

La regle de completion a ete verifiee sur les 4 233 images des trois
executables : `taille_pixels` correspond exactement, sans exception. Attention,
CTFAK complete les rangees couleur a 4 octets, ce qui decale les images de
largeur paire non multiple de 4 : ici la completion est bien *paire*.

L'ordre **BGR** a ete confirme en comparant les images 16x16 de la banque aux
tuiles des atlas `Data/images/tiles_*.gif` (dechiffres) : 8 images sont
identiques **a l'octet pres** aux tuiles de `tiles_TOL.gif` et `tiles_BC.gif`,
et aucune ne le devient apres echange des canaux R et B. C'est une preuve
directe, les atlas etant par ailleurs connus (lus par le jeu et par l'editeur).

Extraction : 3 962 PNG, 5 637 869 pixels, environ 1 seconde.

## 4. Banque de sons (`0x6668`)

```
u32 nombre
par son :
  u32 handle, u32 checksum, u32 references, i32 taille_decompressee
  u32 flags
  u32 reserve
  u32 longueur_nom (en unites UTF-16)
  si flags == 1 : u32 taille_compressee puis flux zlib
  sinon          : corps brut de taille_decompressee octets

corps decompresse :
  nom UTF-16LE sur longueur_nom unites (complete de NUL)
  donnees audio
```

Les 26 sons du jeu : 25 WAV (`RIFF`) et 1 OGG (`OggS`,
`TheEscapists_Canteen`, 690 372 octets). Les flags valent `1` (zlib) ou `33`
(`0x21`, brut) ; le champ taille n'existe **que** dans le cas zlib.

## 5. Banque d'objets (`0x2229`)

```
u32 nombre
par objet : chunks imbriques jusqu'a 0x7f7f
  0x4444 : i16 handle, i16 type
  0x4445 : nom UTF-16LE
```

774 objets dans le jeu (260 dans l'editeur). Le type suit les constantes
MMF2 :

| Type | Objet | Type | Objet |
| --- | --- | --- | --- |
| -7 | Player | 2 | Active |
| -6 | Keyboard | 3 | Text |
| -5 | Create | 4 | Question |
| -4 | Timer | 5 | Score |
| -3 | Game | 6 | Lives |
| -2 | Speaker | 7 | Counter |
| -1 | System | 8 | Rtf |
| 0 | QuickBackdrop | 9 | SubApplication |
| 1 | Backdrop | 32 | Extension |

### Extensions (`0x2234`)

A partir de 32, le type n'est pas une constante MMF2 : c'est
**`32 + handle`** dans la liste des extensions. Cette liste (35 entrees dans
le jeu) a la forme :

```
u16 nombre, u16 prechargees
par extension :
  i16 taille (permet de sauter le remplissage)
  i16 handle
  i32 magic, i32 version_ls, i32 version_ms
  nom UTF-16LE termine par NUL     ("AdvDir.mfx", "Steamworks.mfx"...)
  sous-type UTF-16LE termine par NUL
```

Exemple : `AdvDir.mfx` a le handle 1, donc les objets « Advanced Direction
Object » portent le type 33. Les 35 extensions du jeu incluent notamment
`Steamworks.mfx`, `KcArray.mfx`, `INI++15.mfx`, `fontembed.mfx` et
`MMKPathPlanner.mfx` ; `escapists.mmf2.extension_list` les expose et
`ObjectInfo.type_name` renvoie le nom du fichier `.mfx`.

## 6. Frames (`0x3333`)

Chaque frame est un flux de chunks imbriques :

| Chunk | Contenu |
| --- | --- |
| `0x3334` | `u32 largeur, u32 hauteur, 4 octets fond, u32 flags` |
| `0x3335` | nom UTF-16LE |
| `0x3337` | palette (256 couleurs + 1) |
| `0x3338` | instances : `u32 nombre` puis 20 octets par instance |
| `0x333d` | evenements (section 7) |
| `0x3341` | couches : `u32 nombre`, puis flags, coefficients, fonds, nom |
| `0x3342` | rectangle virtuel |
| `0x3345` | effets de couches |

Instance (20 octets) : `u16 handle, u16 object_info, i32 x, i32 y,
i16 parent_type, i16 parent_handle, i16 couche, i16 instance`.

| # | Frame | Taille | Instances | Couches | Groupes |
| --- | --- | --- | --- | --- | --- |
| 0 | setup | 320x240 | 25 | 1 | 33 |
| 1 | pre-titles | 320x240 | 14 | 1 | 31 |
| 2 | title_screen | 320x240 | 73 | 4 | 145 |
| 3 | names | 320x240 | 25 | 2 | 59 |
| 4 | map select | 320x240 | 60 | 5 | 206 |
| 5 | load | 320x240 | 24 | 1 | 58 |
| 6 | game | 1500x1500 | 607 | 7 | 5 473 |
| 7 | escaped! | 320x240 | 35 | 2 | 69 |
| 8 | Leaderboards | 320x240 | 31 | 1 | 40 |
| 9 | options | 320x240 | 61 | 2 | 121 |
| 10 | npc_rename | 320x240 | 110 | 2 | 144 |
| 11 | tutorial | 1500x1500 | 454 | 7 | 1 899 |

## 7. Evenements (`0x333d`)

Le chunk est une suite d'identifiants ASCII de 4 octets :

```
ER>>  en-tete : i16 max_objects, i16 max_object_info, i16 joueurs,
                17 x i16 (nombre de conditions par type), i16 qualifiers,
                qualifiers x 4 octets
ERes  u32 taille (ignoree)
ERev  u32 taille, puis les groupes jusqu'a la fin de la zone
ERop  u32 options
<<ER  fin
```

Certaines frames n'ont ni `ERes` ni `ERev` : le chunk se reduit a `ER>>` et
`<<ER` (frame 4 de l'editeur). Un lecteur doit donc suivre les identifiants,
pas supposer un enchainement fixe.

### Groupe

```
i16 taille (peut etre negative : ne pas s'en servir pour avancer)
u8  nombre de conditions, u8 nombre d'actions
u16 flags
i16 ligne
i32 restriction, i32 compteur de restriction
```

Les conditions et actions suivent **a la suite** ; c'est leur propre taille qui
donne la position suivante.

### Condition (16 octets) et action (14 octets)

```
u16 taille (compte a partir de ce champ)
i16 type d'objet, i16 numero, u16 object_info, i16 object_info_list
i8  flags, i8 other_flags, u8 nombre de parametres, u8 definition_type
[condition seulement] i16 identifiant
parametres...
```

`numero` est l'identifiant de la condition ou de l'action dans le runtime
(par exemple `Game -1`, `Active 61`). Les noms de ces identifiants ne sont pas
dans le binaire : il faudrait la table du runtime ou du `.mfa`.

Le **type d'objet** suit les memes regles que la banque d'objets : au-dela de
32 c'est une extension, nommee via la liste `0x2234` quand
`parse_events(..., extensions)` la recoit (`object_type_name` vaut alors
`nvar.mfx`, `Steamworks.mfx`...).

### Parametre

```
i16 taille, i16 code, charge utile de taille - 4
```

Les codes lus :

| Code | Type | Contenu |
| --- | --- | --- |
| 3, 4, 10, 11, 12, 17, 26, 31, 43, 57, 58, 60, 61 | short | i16 |
| 5, 25, 29, 34, 48, 56, 67, 70 | int | i32 |
| 41, 64 | string | UTF-16LE termine par NUL |
| 15, 22, 23, 27, 28, 45, 46, 52, 53, 54, 59, 62 | expression | i16 comparaison puis expressions |
| 2, 42 | time | i32 timer, i32 boucles, i16 comparaison |
| 13 | every | i32 delai, i32 compteur |
| 16 | position | parent, flags, x, y, pente, angle, direction, type, liste, couche |
| 19 | zone | x1, y1, x2, y2 |
| 24 | couleur | r, g, b |
| 47, 51 | two_shorts | deux i16 |
| 33 | program | flags, nom de fichier (260 octets), commande |
| 6, 7, 35, 36 | sample | handle, nom UTF-16LE |
| 1 | object_reference | liste, info, type |
| 49, 50 | value | i16 |
| 32 | click | bouton, double |
| 14, 44 | key | u16 |

Une **expression** enchaine des termes jusqu'au terminateur `type = 0,
numero = 0` :

```
i16 type d'objet, i16 numero
si (0, 0) : fin
i16 taille (depuis le debut du terme)
  (0, 0)  : i32 valeur entiere
  (0, 3)  : chaine UTF-16LE
  (0, 23) : f64
  >= 2    : u16 object_info, i16 object_info_list
```

Les comparaisons sont `0 ==`, `1 !=`, `2 <=`, `3 <`, `4 >=`, `5 >`.

Exemple (frame `title_screen`, premier groupe) :

```
si   System -1                         (toujours vrai)
alors Active 2  Mouse  == <expression>
```

## 8. Ce qui n'est pas decode

* **Expressions** : les operateurs, les expressions du System et celles des
  objets sont decodes (`re/docs/09-decompilation.md`) ; restent anonymes les
  expressions propres a une extension (`.mfx`), faute de la table du runtime
  pour chaque extension.
* **Chunk `Protection`** (`0x2242`, LZX) : present mais non decompresse.
* **Mouvements et animations** des objets (`Object Common`, `Object Shapes`),
  non necessaires pour extraire les ressources.
* **Shaders et effets de couches** (`0x2243`, `0x3345`), lus en tant que
  chunks mais pas interpretes.
* **Polices** (`0x6667`) et icone (`0x2235`), presents mais non extraits.
* **Variables globales** (`0x2232`, `0x2233`) : le flux Anaconda se decode,
  le format interne n'est pas documente ici.

## 8. Semantique des identifiants et groupes (execution)

Les **noms** des conditions/actions natives viennent de la table du lecteur
Anaconda (`mmfparser/data/chunkloaders/{conditions,actions}/names.py`, projet
`gfktrin/AnacondaDecompiler`, GPL-3) : ils couvrent **tous** les identifiants
natifs de la frame « game » (0 inconnu). Restent hors table les numeros
d'extensions (`nvar.mfx`, `KcArray.mfx`, `MMKPathPlanner.mfx`...).

Parametres de groupe, verifies sur la frame « game » :

| Code | Type | Format |
| --- | --- | --- |
| 38 | `group` | `u16 flags` (bit 0 : inactif au depart), `u16 id`, nom UTF-16, mot de passe |
| 39 | `group_pointer` | `i32` deplacement relatif, `i16 id` du groupe vise |

433 groupes `NewGroup (-10)` pour 433 `GroupEnd (-11)`, imbriques sur 8 niveaux
au plus ; 100 identifiants sont references, tous resolus. Un groupe
d'evenements ne s'execute que si **tous** ses conteneurs sont actifs.

Execution (`escapists.logic`) : `System -12` (GroupActivated), `-23`
(OnGroupActivation), actions `System 6/7` (activer / desactiver). Les horaires
suivent la chaine reelle `Code > Schedules > Hour tickover > <jeu de routines>` :
le jeu de routines (`MinSec`, `MedSec`, `MaxSec`, `Camp`) est active par les
groupes 1827-1830 selon `MapRoutine`, et chaque periode exige en plus des
conteneurs actifs (appel, repas, temps libre...).
