/* Horaires de la prison.

   Les horaires viennent de l'execution des groupes d'evenements de la frame
   « game » (`re/tools/escapists/logic.py`, route `/api/logic`) : heures,
   texte de la routine, type de periode libre et verrous de portes sont lus
   dans les vrais groupes, pas reconstruits. La table `SCHEDULE` ci-dessous ne
   sert que de repli si l'API est absente. */

export const TILE = 16;

/* Repli : [heure de debut, cle [Routines], zone exigee]. */
export const SCHEDULE = [
  [0, 1, "YourCell"],
  [8 * 60, 2, "Rollcall"],
  [9 * 60, 4, "Canteen"],
  [10 * 60, 7, "job"],
  [12 * 60, 13, "Rollcall"],
  [13 * 60, 6, "Canteen"],
  [14 * 60, 5, null],
  [16 * 60, 8, "Gym"],
  [17 * 60, 9, "Showers"],
  [18 * 60, 10, "Canteen"],
  [19 * 60, 11, null],
  [21 * 60, 12, "Rollcall"],
  [22 * 60, 1, "YourCell"],
];

/* Horaires executes par l'interpreteur (`/api/logic`), ou null. */
let PERIODS = null;

export function setSchedule(payload) {
  if (!payload || !payload.periods || !payload.periods.length) return false;
  PERIODS = payload.periods.map((row) => ({
    start: row.from, end: row.to, key: row.key, zone: row.zone,
    label: row.lesson, cr: row.cr, free: row.free, doors: row.doors,
  }));
  return true;
}

export function scheduleSource() {
  return PERIODS ? "evenements" : "repli";
}

export function routineAt(minutes) {
  const time = Math.floor(minutes) % 1440;
  if (PERIODS) {
    let current = PERIODS[0];
    for (const entry of PERIODS) if (time >= entry.start) current = entry;
    return current;
  }
  let current = SCHEDULE[0];
  for (const entry of SCHEDULE) if (time >= entry[0]) current = entry;
  return { start: current[0], key: current[1], zone: current[2] };
}

export const isLightsOut = (minutes) => routineAt(minutes).key === 1;
export const isMeal = (minutes) => [4, 6, 10].includes(routineAt(minutes).key);
export const isRollcall = (minutes) => [2, 12, 13].includes(routineAt(minutes).key);
export const isWork = (minutes) => routineAt(minutes).key === 7;

/* Emplois : zone de travail, objets du poste et produits. */
export const JOBS = {
  Laundry: { label: 4, zone: "Laundry", source: "JOB_DIRTY_LAUNDRY", raw: 64,
    machine: "WASHING_MACHINE", product: 4, sink: "JOB_CLEAN_LAUNDRY", door: "DOOR_LAUNDRY" },
  Metalshop: { label: 6, zone: "Metalshop", source: "JOB_RAW_METAL", raw: 76,
    machine: "JOB_METAL_TOOLS", product: 77, sink: "JOB_PREPARED_METAL", door: "DOOR_METALSHOP" },
  Mailman: { label: 9, zone: "Deliveries", source: "JOB_MAILROOM_FILE", door: "DOOR_MAILROOM" },
  Kitchen: { label: 10, zone: "Kitchen", door: "DOOR_KITCHEN" },
  Janitor: { label: 1, zone: "Janitor", source: "JOB_CLEANING_SUPPLIES", door: "DOOR_JANITOR" },
};
export const QUOTA = 10;
export const PAY = 5;

/* Portes : cles qui les ouvrent (identifiants d'objets, Info « Unlocks ... »). */
const CELL_KEYS = [0, 87];
const DOOR_KEYS = {
  DOOR_RED_KEY: [1, 86],
  DOOR_ORANGE_KEY: [7, 85],
  DOOR_PRISON_ENTRANCE: [6, 88],
  DOOR_KITCHEN: [43, 58], DOOR_LAUNDRY: [43, 58], DOOR_MAILROOM: [43, 58],
  DOOR_METALSHOP: [43, 58], DOOR_JANITOR: [43, 58],
};

export function canOpen(door, state) {
  const has = (ids) => state.inv.some((slot) => slot && ids.includes(slot.id));
  if (door.name === "DOOR_GENERAL" || door.name === "DOOR_GENERAL_OUTSIDE") {
    return !isLightsOut(state.minutes) || has(CELL_KEYS);
  }
  const keys = DOOR_KEYS[door.name];
  if (!keys) return true;
  if (has(keys)) return true;
  const job = state.job && JOBS[state.job];
  return Boolean(job && job.door === door.name);
}

/* Tuiles de l'atlas (meme disposition dans tous les tilesets) : briques a
   casser, grillages et barreaux a decouper, bloc de beton et vide. */
export const CHIPPABLE = new Set([5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 58, 76, 77, 78, 79,
  80, 82, 83, 84, 85, 87, 88, 89]);
export const CUTTABLE = new Set([18, 20, 21, 22, 23, 24, 25, 56, 91, 92]);
export const REINFORCED = new Set([4, 93]);

/* Objets contenant de la contrebande cote detecteurs. */
export const POUCHES = [125, 184, 227];
export const GUARD_OUTFITS = [3, 239];
export const KEY_ITEMS = [0, 1, 6, 7, 43];

/* Tirages d'objets pour les bureaux, caches et poches des PNJ. */
export function lootTables(items, tileset) {
  const local = (item) => !item.found || item.found === tileset;
  const usable = items.filter((item) => item.name && item.name !== "empty" && local(item));
  const desk = usable.filter((item) => (item.desk || item.npc_carry) && !item.outfit &&
    !KEY_ITEMS.includes(item.id));
  const stash = usable.filter((item) => item.found === tileset);
  const shop = usable.filter((item) => item.buy);
  return {
    desk: desk.map((item) => item.id),
    stash: (stash.length ? stash : desk).map((item) => item.id),
    shop: shop.map((item) => item.id),
    carry: usable.filter((item) => item.npc_carry).map((item) => item.id),
    medical: usable.filter((item) => item.hp).map((item) => item.id),
    food: usable.filter((item) => item.fat).map((item) => item.id),
  };
}

export function pick(list) {
  return list[Math.floor(Math.random() * list.length)];
}

export function pickMany(list, count) {
  const out = [];
  for (let n = 0; n < count && list.length; n += 1) out.push(pick(list));
  return out;
}
