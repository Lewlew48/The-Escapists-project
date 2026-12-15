/* Inventaire et artisanat.

   Les recettes viennent du champ Craft de items_<lang>.dat (resolues cote
   serveur par escapists/crafting.py) : intelligence requise + ingredients.
   Comme dans le jeu, on fabrique a partir des objets portes sur soi. */

export const POCKETS = 6;
export const DESK_SLOTS = 20;

export function makeItem(id) {
  return { id, dur: 100 };
}

export function freeSlot(inv) {
  return inv.findIndex((slot) => !slot);
}

export function give(inv, id) {
  const index = freeSlot(inv);
  if (index < 0) return false;
  inv[index] = makeItem(id);
  return true;
}

export function countOf(inv, ids) {
  return inv.filter((slot) => slot && ids.includes(slot.id)).length;
}

export function hasAny(inv, ids) {
  return countOf(inv, ids) > 0;
}

/* Detail d'une recette pour l'inventaire donne. */
export function check(recipe, inv, intellect) {
  const missing = recipe.ingredients.map((ing) => Math.max(0, ing.count - countOf(inv, ing.any)));
  return {
    missing,
    hasItems: missing.every((value) => value === 0),
    smartEnough: intellect >= recipe.intellect,
  };
}

export function craft(recipe, inv, intellect) {
  const status = check(recipe, inv, intellect);
  if (!status.hasItems || !status.smartEnough) return status;
  let firstFreed = -1;
  for (const ing of recipe.ingredients) {
    for (let n = 0; n < ing.count; n += 1) {
      const index = inv.findIndex((slot) => slot && ing.any.includes(slot.id));
      inv[index] = null;
      if (firstFreed < 0) firstFreed = index;
    }
  }
  inv[firstFreed] = makeItem(recipe.result);
  return { ...status, crafted: true, slot: firstFreed };
}
