/* Sprites extraits de l'executable (voir escapists/sprites.py).

   Un personnage = un corps (Player_n, Inmate n, Guard) + une tenue dessinee
   par-dessus (Outfit - *). L'animation 0 contient la marche : 2 images par
   direction, directions MMF2 0 = droite, 8 = haut, 16 = gauche, 24 = bas. */

export const DIRS = { right: 0, up: 8, left: 16, down: 24 };

export const PLAYER_LOOKS = 9;
export const INMATE_LOOKS = ["Inmate", "Inmate 2", "Inmate 3", "Inmate 4", "Inmate 5",
  "Inmate 7", "Inmate 8", "Inmate 9", "Inmate 10", "Inmate 11"];

/* Tenue (identifiant d'objet) -> sprite de tenue. */
const OUTFIT_SPRITES = {
  3: "Outfit - Guard", 239: "Outfit - Guard",
  38: "Outfit - Overalls",
  127: "Outfit - POW", 142: "Outfit - POW", 143: "Outfit - POW", 144: "Outfit - POW",
  211: "Outfit - POW",
};

export function outfitSprite(itemId) {
  if (itemId === null || itemId === undefined) return null;
  return OUTFIT_SPRITES[itemId] || "Outfit - Inmate";
}

export function makeSprites(desc, atlas) {
  function drawFrame(ctx, handle, x, y, alpha = 1) {
    const f = desc.frames[handle];
    if (!f) return;
    if (alpha !== 1) ctx.globalAlpha = alpha;
    ctx.drawImage(atlas, f[0], f[1], f[2], f[3], Math.round(x - f[4]), Math.round(y - f[5]), f[2], f[3]);
    if (alpha !== 1) ctx.globalAlpha = 1;
  }

  function framesFor(name, dir, index = 0) {
    const anims = desc.characters[name];
    const anim = anims && (anims[index] || anims[0]);
    if (!anim) return null;
    return anim[DIRS[dir]] || anim[24] || Object.values(anim)[0];
  }

  /* (x, y) = pieds du personnage ; les images font 16 px, point chaud au centre.
     ``anim`` : 0 marche, 6 coup de poing, 8 assomme (au sol). */
  function drawCharacter(ctx, body, outfit, dir, step, x, y, alpha = 1, anim = 0) {
    for (const name of [body, outfit]) {
      if (!name) continue;
      const frames = framesFor(name, dir, anim);
      if (!frames || !frames.length) continue;
      drawFrame(ctx, frames[Math.floor(step) % frames.length], x, y - 8, alpha);
    }
  }

  /* Image d'une animation quelconque (objets du decor, reperes) ; (x, y) =
     position MMF2 de l'objet, le point chaud de l'image y est aligne.
     ``centered`` centre l'image sur (x, y) (fleche tournee). */
  function drawAnim(ctx, name, anim, dir, frame, x, y, centered = false) {
    const anims = desc.characters[name];
    const dirs = anims && (anims[anim] || Object.values(anims)[0]);
    const frames = dirs && (dirs[dir] || Object.values(dirs)[0]);
    if (!frames || !frames.length) return;
    const handle = frames[Math.abs(frame) % frames.length];
    const f = desc.frames[handle];
    if (!f) return;
    if (centered) ctx.drawImage(atlas, f[0], f[1], f[2], f[3], Math.round(x - f[2] / 2), Math.round(y - f[3] / 2), f[2], f[3]);
    else drawFrame(ctx, handle, x, y);
  }

  function drawItem(ctx, id, x, y) {
    const handle = desc.items[id];
    if (handle !== undefined) drawFrame(ctx, handle, x, y);
  }

  /* Style CSS d'une icone d'objet (div de 16*scale px). */
  function iconStyle(id, scale = 2) {
    const f = desc.frames[desc.items[id]];
    if (!f) return "";
    return "background-image:url(" + desc.atlas + ");" +
      "background-size:" + atlas.width * scale + "px " + atlas.height * scale + "px;" +
      "background-position:-" + f[0] * scale + "px -" + f[1] * scale + "px;";
  }

  /* Petit canvas d'apercu d'un personnage (ecran de creation). */
  function portrait(body, outfit, scale = 4) {
    const canvas = document.createElement("canvas");
    canvas.width = 16 * scale;
    canvas.height = 18 * scale;
    const ctx = canvas.getContext("2d");
    ctx.imageSmoothingEnabled = false;
    ctx.scale(scale, scale);
    drawCharacter(ctx, body, outfit, "down", 0, 8, 17);
    return canvas;
  }

  return { drawCharacter, drawAnim, drawItem, iconStyle, portrait };
}
