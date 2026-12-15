/* Mode jeu : The Escapists rejoue a partir des fichiers decompiles.

   Carte, objets places, zones, emplois : Data/Maps/<carte>.map.
   Objets, recettes : Data/items_<lang>.dat. Textes : data_/speech_<lang>.dat.
   Personnages et icones : banque d'images et animations de l'executable.
   La logique d'evenements de l'exe (8 278 groupes) n'est pas interpretee :
   les regles de rules.js en sont une reconstruction. */

import { loadAll, makeSpeech, makeText } from "./data.js";
import { makeSprites, outfitSprite, INMATE_LOOKS, PLAYER_LOOKS } from "./sprites.js";
import { POCKETS, DESK_SLOTS, craft, give, hasAny, makeItem } from "./crafting.js";
import * as R from "./rules.js";
import { bfs, follow, lineOfSight, npcZone, randomTileIn, tileOf } from "./npc.js";
import { makeUI } from "./ui.js";
import { makeTutorial, TUTORIAL } from "./tutorial.js";

const TILE = R.TILE;
const ZOOM = 2;
const DIG_WORK = 100;
const BRACE_EVERY = 4;
const SAVE_PREFIX = "escapists-save-";

const canvas = document.getElementById("game");
const ctx = canvas.getContext("2d");
const $ = (id) => document.getElementById(id);
const mapName = (new URLSearchParams(location.search).get("map") || "tutorial").toLowerCase();

const keys = new Set();
const game = { paused: true, actions: {}, say };

let D, world, solid, vents, props, doors, loot, itemsById, text, speak, sprites, ui;
let tut = null;          // didacticiel (frame « tutorial » de l'exe) ou null
let climb = 0;           // temps passe a pousser contre un bureau avant d'y monter
let climbed = false;     // on vient de monter : relacher la direction avant de redescendre
let state = null;
let npcs = [];
let work = {};
let seen = false;
let cooldown = 0;
let toastUntil = 0;
let previous = 0;
let lastRoutine = null;
let lastDetector = null;
let ended = false;

/* --- outils ---------------------------------------------------------------- */

function say(message) {
  if (!message) return;
  $("toast").textContent = message;
  $("toast").classList.add("on");
  toastUntil = performance.now() + 2600;
}

const clamp = (value, low, high) => Math.min(high, Math.max(low, value));
const keyOf = (x, y) => x + "," + y;
const item = (id) => itemsById[id] || {};
const playerTile = () => tileOf(state.player);

function label(name) {
  const text_ = name.replace(/_/g, " ").toLowerCase();
  return text_.charAt(0).toUpperCase() + text_.slice(1);
}

function inZone(name, entity = state.player) {
  const rect = world.zones[name];
  return Boolean(rect && entity.x >= rect[0] && entity.x <= rect[2] && entity.y >= rect[1] && entity.y <= rect[3]);
}

function propsNamed(name) {
  return props.filter((prop) => prop.name === name);
}

function nextTo(prop) {
  for (const [dx, dy] of [[0, 1], [1, 0], [-1, 0], [0, -1], [1, 1], [-1, 1]]) {
    if (!solidAt(prop.x + dx, prop.y + dy)) {
      return { x: (prop.x + dx) * TILE + TILE / 2, y: (prop.y + dy) * TILE + TILE - 2 };
    }
  }
  return { x: prop.x * TILE + TILE / 2, y: prop.y * TILE + TILE - 2 };
}

/* --- collision ------------------------------------------------------------- */

const MOVABLE = new Set(["PERSONAL_DESK", "FORCED_PRISONER_DESK"]);

function deskAt(tx, ty) {
  return props.find((prop) => MOVABLE.has(prop.name) && !prop.carried && prop.x === tx && prop.y === ty);
}

function canOpenDoor(door) {
  if (tut) return door.name === "TUT_DOOR_OUTSIDE" && Boolean(state.outfit && state.outfit.id === 3);
  return R.canOpen(door, state);
}

function solidAt(tx, ty) {
  if (ty < 0 || ty >= solid.length || tx < 0 || tx >= solid[0].length) return 1;
  if (state && state.underground) return state.tunnels[keyOf(tx, ty)] ? 0 : 1;
  if (state && state.vents) return vents[ty] && vents[ty][tx] === "1" ? 0 : 1;
  const door = doors.get(keyOf(tx, ty));
  if (door) return canOpenDoor(door) ? 0 : 1;
  if (state && deskAt(tx, ty)) return 1;
  if (state && state.broken[keyOf(tx, ty)]) return 0;
  return solid[ty][tx];
}

function npcPass(x, y) {
  if (y < 0 || y >= solid.length || x < 0 || x >= solid[0].length) return false;
  return !solid[y][x] || doors.has(keyOf(x, y)) || Boolean(state.broken[keyOf(x, y)]);
}

function blocked(x, y) {
  const at = (px, py) => solidAt(Math.floor(px / TILE), Math.floor(py / TILE));
  return at(x - 5, y - 6) || at(x + 5, y - 6) || at(x - 5, y - 1) || at(x + 5, y - 1);
}

/* --- partie ---------------------------------------------------------------- */

function newGame(name, look) {
  const job = world.jobs && R.JOBS[world.jobs.StartingJob] ? world.jobs.StartingJob : null;
  state = {
    version: 1, map: mapName, name, look, day: 1, minutes: 8 * 60,
    player: { x: world.spawn.x, y: world.spawn.y, dir: "down", step: 0 },
    stats: { health: 100, fatigue: 0, strength: 40, speed: 40, intellect: 40, money: 50, heat: 0 },
    inv: new Array(POCKETS).fill(null), selected: 0, outfit: makeItem(4),
    containers: {}, broken: {}, tunnels: {}, entrances: {}, ground: [],
    job, jobCount: 0, underground: false, unbraced: 0, favour: null, refilled: 0,
    weapon: null, vents: false, onDesk: null, carrying: null, openVents: {}, moved: {}, flags: {},
  };
  refill();
  if (tut) tut.setup(state, props);
}

/* Champs ajoutes apres les premieres sauvegardes. */
function upgrade(saved) {
  return { weapon: null, vents: false, onDesk: null, carrying: null, openVents: {}, moved: {}, flags: {}, ...saved };
}

/* Position courante des bureaux deplaces (state.moved, par identifiant). */
function placeProps() {
  for (const prop of props) {
    const at = state.moved[prop.uid];
    prop.x = at ? at[0] : prop.home[0];
    prop.y = at ? at[1] : prop.home[1];
    prop.carried = state.carrying === prop.uid;
  }
}

function refill() {
  for (const prop of props) {
    const key = prop.uid;
    if (prop.name === "PERSONAL_DESK") {
      state.containers[key] = R.pickMany(loot.desk, Math.floor(Math.random() * 4)).map(makeItem);
    } else if (prop.name === "PRISONER_STASH") {
      state.containers[key] = R.pickMany(loot.stash, 1 + Math.floor(Math.random() * 3)).map(makeItem);
    } else if (prop.name === "MEDICAL_SUPPLIES") {
      state.containers[key] = R.pickMany(loot.medical, 3).map(makeItem);
    } else if (prop.name === "FREEZER") {
      state.containers[key] = R.pickMany(loot.food, 3).map(makeItem);
    } else if (prop.name === "JOB_CLEANING_SUPPLIES") {
      state.containers[key] = [35, 37, 80].map(makeItem);
    } else if (prop.name === "FORCED_PRISONER_DESK" && !state.containers[key]) {
      state.containers[key] = [];
    }
  }
  state.refilled = state.day;
}

function spawnNpcs() {
  if (tut) {
    npcs = tut.npcs();
    return;
  }
  const cells = Object.keys(world.zones).filter((name) => name.startsWith("Cells") && world.zones[name]);
  npcs = world.npcs.map((spawn, index) => {
    const guard = spawn.kind === "guard";
    return {
      kind: spawn.kind, x: spawn.x, y: spawn.y, dir: "down", step: 0,
      body: guard ? "Guard" : INMATE_LOOKS[index % INMATE_LOOKS.length],
      outfit: guard ? null : "Outfit - Inmate",
      health: 100, ko: 0, hostile: 0, hit: 0, path: null, wait: Math.random() * 3, repath: 0,
      cell: cells[index % Math.max(1, cells.length)],
      pockets: guard
        ? [makeItem(R.pick(R.KEY_ITEMS)), ...(Math.random() < 0.5 ? [makeItem(3)] : [])]
        : R.pickMany(loot.carry, Math.floor(Math.random() * 3)).map(makeItem),
      offers: guard ? [] : R.pickMany(loot.shop, 2).map((id) => ({ id, price: item(id).buy })),
      bubble: null,
    };
  });
}

function save() {
  if (tut) return;
  try {
    localStorage.setItem(SAVE_PREFIX + mapName, JSON.stringify(state));
  } catch (error) {
    /* stockage indisponible : la partie continue sans sauvegarde */
  }
}

function loadSave() {
  if (tut) return null;
  try {
    const raw = localStorage.getItem(SAVE_PREFIX + mapName);
    return raw ? JSON.parse(raw) : null;
  } catch (error) {
    return null;
  }
}

/* --- regles ---------------------------------------------------------------- */

function guardsSee() {
  const me = playerTile();
  if (state.underground || state.vents) return false;
  return npcs.some((npc) => npc.kind === "guard" && !npc.ko &&
    Math.hypot(npc.x - state.player.x, npc.y - state.player.y) < 7 * TILE &&
    lineOfSight(solid, tileOf(npc), me));
}

function raiseHeat(amount, line) {
  if (tut) return;
  const before = state.stats.heat;
  state.stats.heat = clamp(state.stats.heat + amount, 0, 100);
  if (line && before < 99 && state.stats.heat >= 99) bubbleNearestGuard(speak("Guards_Heat") || line);
}

function bubbleNearestGuard(line) {
  let best = null;
  for (const npc of npcs) {
    if (npc.kind !== "guard" || npc.ko) continue;
    const dist = Math.hypot(npc.x - state.player.x, npc.y - state.player.y);
    if (!best || dist < best.dist) best = { npc, dist };
  }
  if (best && line) best.npc.bubble = { text: line, until: performance.now() + 2600 };
}

function requiredZone() {
  const routine = R.routineAt(state.minutes);
  if (routine.zone === "job") return state.job ? R.JOBS[state.job].zone : null;
  return routine.zone;
}

function onRoutineChange(before, now) {
  say(text("Routines", now.key));
  if (R.isRollcall(state.minutes)) bubbleNearestGuard(speak("Rollcall_Commence_MinSec"));
  if (before && [2, 12, 13].includes(before.key) && Math.random() < 0.3) {
    const desk = propsNamed("FORCED_PRISONER_DESK")[0];
    const items = desk && state.containers[desk.uid];
    if (items && items.some((slot) => item(slot.id).illegal)) {
      state.containers[desk.uid] = items.filter((slot) => !item(slot.id).illegal);
      raiseHeat(30);
      say(text("Caught", 14));
    }
  }
  if (before && before.key === 7 && state.job) {
    if (state.jobCount < R.QUOTA) {
      say(text("Job Board", 18).split("\n")[0]);
      state.job = null;
    }
  }
}

function caught(reason) {
  const solitary = propsNamed("SOLITARY_BED")[0] || propsNamed("FORCED_PRISONER_BED")[0];
  state.inv = state.inv.map((slot) => (slot && item(slot.id).illegal ? null : slot));
  if (state.outfit && R.GUARD_OUTFITS.includes(state.outfit.id)) state.outfit = makeItem(4);
  Object.assign(state.player, nextTo(solitary));
  state.underground = false;
  state.day += 1;
  state.minutes = 8 * 60;
  state.stats.heat = 0;
  state.stats.health = Math.max(state.stats.health, 50);
  for (const npc of npcs) npc.hostile = 0;
  ui.choose(ZONE_NAMES.SHU, text("Caught", 1, {
    name: state.name, crime: text("Caught", reason).replace(/\n/g, " "),
  }), [{ label: "OK", run: () => true }]);
}

function knockedOut() {
  if (tut) {
    state.stats.health = 30;
    return;
  }
  const bed = propsNamed("MEDICAL_BED")[0] || propsNamed("FORCED_PRISONER_BED")[0];
  state.inv = state.inv.map((slot) => (slot && item(slot.id).illegal ? null : slot));
  state.stats.money = Math.floor(state.stats.money * 0.9);
  state.stats.health = 60;
  state.minutes += 120;
  Object.assign(state.player, nextTo(bed));
  for (const npc of npcs) npc.hostile = 0;
  say(text("Popups", 7));
}

function escaped() {
  ended = true;
  localStorage.removeItem(SAVE_PREFIX + mapName);
  const score = Math.max(0, 5000 - state.day * 250 + state.stats.money * 2);
  ui.choose(text("Escaped", 1) || "Évasion réussie",
    text("Escaped", 6) + " : " + state.day + "\n" + text("Escaped", 7) + " : " + score,
    [{ label: text("Escaped", 8) || "Continuer", run: () => { location.href = "/"; } }]);
}

/* --- actions --------------------------------------------------------------- */

/* Grille d'aeration au-dessus ou a cote d'une case (bureau sur lequel on est monte). */
function ventNear(at) {
  for (const vent of world.vent_objects) {
    if (Math.abs(vent.x - at.x) + Math.abs(vent.y - at.y) <= 1) return { ...vent, key: keyOf(vent.x, vent.y) };
  }
  return null;
}

function facingTile() {
  const t = playerTile();
  const d = { up: [0, -1], down: [0, 1], left: [-1, 0], right: [1, 0] }[state.player.dir];
  return { x: t.x + d[0], y: t.y + d[1] };
}

function tired() {
  if (state.stats.fatigue >= 100) {
    say(text("Misc", 6));
    return true;
  }
  return false;
}

function wear(slotIndex) {
  const slot = state.inv[slotIndex];
  slot.dur -= item(slot.id).decay || 5;
  if (slot.dur <= 0) {
    say(item(slot.id).name + " ✗");
    state.inv[slotIndex] = null;
  }
}

/* Coup d'outil sur une case : creuser, casser un mur, decouper une cloture. */
function toolWork(slotIndex, power, key, actionKey, done) {
  if (tired()) return;
  work[key] = (work[key] || 0) + power + state.stats.strength / 8;
  state.stats.fatigue = clamp(state.stats.fatigue + 4, 0, 100);
  cooldown = 0.45;
  wear(slotIndex);
  if (seen) raiseHeat(35, speak("Guards_Heat"));
  if (work[key] >= DIG_WORK) {
    delete work[key];
    done();
  } else {
    say(text("Action", actionKey) + " " + Math.round(work[key]) + "%");
  }
}

function useSelected() {
  const index = state.selected;
  const slot = state.inv[index];
  if (!slot || cooldown > 0) return;
  const it = item(slot.id);

  if (it.outfit) {
    state.inv[index] = state.outfit;
    state.outfit = slot;
    say(it.name);
    return;
  }
  if (it.fat || it.hp) {
    state.stats.health = clamp(state.stats.health + (it.hp || 0) * 4 + (it.fat || 0), 0, 100);
    state.stats.fatigue = clamp(state.stats.fatigue - (it.fat || 0), 0, 100);
    state.inv[index] = null;
    say(it.fat ? text("Misc", 19, { fat: it.fat }) : text("Misc", 20, { hp: it.hp * 4 }));
    return;
  }
  if (slot.id === 50 || slot.id === 15) {
    if (tired()) return;
    state.stats.intellect = clamp(state.stats.intellect + 1, 0, 100);
    state.stats.fatigue = clamp(state.stats.fatigue + 3, 0, 100);
    cooldown = 1;
    say(text("Action", 6) + " — " + text("Stats", 3) + " " + state.stats.intellect);
    return;
  }

  if (it.weapon && !it.chipping && !it.cutting && !it.digging) {
    state.inv[index] = state.weapon;
    state.weapon = slot;
    say(it.name);
    return;
  }

  /* Grille d'aeration : depuis un bureau, avec un objet « Unscrewing » (tournevis). */
  const vent = state.onDesk && ventNear(state.onDesk);
  if (vent && !state.openVents[vent.key]) {
    if (!it.unscrewing) return say(text("Misc", 5));
    state.flags.unscrewing = true;
    toolWork(index, it.unscrewing * 8, "v" + vent.key, 3, () => {
      state.openVents[vent.key] = 1;
      say(text("Hovers", 43));
    });
    return;
  }

  const target = facingTile();
  const key = keyOf(target.x, target.y);

  if (state.underground) {
    if (!it.digging) return say(text("Misc", 5));
    state.flags.digging = true;
    if (state.tunnels[key]) return say(text("Misc", 10));
    if (state.unbraced >= BRACE_EVERY) {
      const brace = state.inv.findIndex((s) => s && s.id === 72);
      if (brace < 0) return say(text("Misc", 11));
      state.inv[brace] = null;
      state.unbraced = 0;
    }
    toolWork(index, it.digging * 10, "u" + key, 2, () => {
      state.tunnels[key] = 1;
      state.unbraced += 1;
    });
    return;
  }

  const tile = world.tiles[target.y] && world.tiles[target.y][target.x];
  if (state.broken[key]) return say(text("Misc", 5));
  if (R.REINFORCED.has(tile)) return say(text("Hovers", 52));
  if (solid[target.y] && solid[target.y][target.x] && R.CHIPPABLE.has(tile) && it.chipping) {
    toolWork(index, it.chipping * 9, key, 2, () => { state.broken[key] = "wall"; say(text("Hovers", 53)); });
    return;
  }
  if (R.CUTTABLE.has(tile) && it.cutting) {
    toolWork(index, it.cutting * 12, key, 4, () => { state.broken[key] = "fence"; say(text("Hovers", 54)); });
    return;
  }
  if (it.digging && !solidAt(target.x, target.y) && !doors.has(key)) {
    toolWork(index, it.digging * 9, "d" + key, 2, () => {
      state.entrances[key] = 1;
      state.tunnels[key] = 1;
      say(text("Hovers", 59));
    });
    return;
  }
  say(text("Misc", 5));
}

function attack() {
  if (cooldown > 0 || state.underground || state.vents || state.onDesk || tired()) return;
  const target = npcs.find((npc) => !npc.ko && Math.hypot(npc.x - state.player.x, npc.y - state.player.y) < 22);
  cooldown = 0.45;
  state.stats.fatigue = clamp(state.stats.fatigue + 2, 0, 100);
  if (!target) return;
  /* Arme equipee (emplacement Weapon du profil), sinon objet en main. */
  const held = state.weapon ? null : state.inv[state.selected];
  const weapon = state.weapon ? item(state.weapon.id).weapon : held && item(held.id).weapon;
  target.health -= 6 + state.stats.strength / 8 + (weapon || 0) * 6;
  target.hostile = 40;
  if (state.weapon) {
    state.weapon.dur -= item(state.weapon.id).decay || 0;
    if (state.weapon.dur <= 0) state.weapon = null;
  } else if (weapon) {
    wear(state.selected);
  }
  target.bubble = { text: speak("Attacked"), until: performance.now() + 2000 };
  if (target.kind === "guard") raiseHeat(100, speak("Guards_Halt"));
  if (target.health <= 0) {
    target.ko = tut ? Infinity : 90;
    target.hostile = 0;
    target.path = null;
  }
}

/* Porter / poser un bureau (clic droit dans le jeu, groupes Build_Desk). */
function carryableDesk() {
  const t = playerTile();
  const f = facingTile();
  for (const at of [f, t, { x: t.x + 1, y: t.y }, { x: t.x - 1, y: t.y }, { x: t.x, y: t.y + 1 }, { x: t.x, y: t.y - 1 }]) {
    const desk = deskAt(at.x, at.y);
    if (desk) return desk;
  }
  return null;
}

function carry() {
  if (state.underground || state.vents || state.onDesk || cooldown > 0) return;
  if (state.carrying) {
    const desk = props.find((prop) => prop.uid === state.carrying);
    const f = facingTile();
    const key = keyOf(f.x, f.y);
    if (solidAt(f.x, f.y) || doors.has(key) || props.some((prop) => !prop.carried && prop.x === f.x && prop.y === f.y &&
        !prop.name.startsWith("DOOR_") && prop.name !== "LIGHT")) {
      return say(text("Misc", 10));
    }
    state.carrying = null;
    state.moved[desk.uid] = [f.x, f.y];
    placeProps();
    cooldown = 0.25;
    return;
  }
  const desk = carryableDesk();
  if (!desk) return;
  state.carrying = desk.uid;
  placeProps();
  cooldown = 0.25;
}

function dropSelected() {
  const slot = state.inv[state.selected];
  if (!slot) return;
  state.inv[state.selected] = null;
  state.ground.push({ ...slot, x: state.player.x, y: state.player.y - 4, under: state.underground });
}

/* --- interactions ---------------------------------------------------------- */

const CONTAINERS = new Set(["PERSONAL_DESK", "PRISONER_STASH", "MEDICAL_SUPPLIES", "FREEZER",
  "JOB_CLEANING_SUPPLIES", "FORCED_PRISONER_DESK"]);
const SOURCES = { JOB_DIRTY_LAUNDRY: 64, JOB_RAW_METAL: 76, JOB_RAW_WOOD: 12 };
const HOVERS = {
  PERSONAL_DESK: 2, FORCED_PRISONER_BED: 6, FORCED_PRISONER_DESK: 7, JOB_DIRTY_LAUNDRY: 8,
  JOB_CLEAN_LAUNDRY: 9, JOB_CLEANING_SUPPLIES: 10, CONTRABAND_DETECTOR: 11, SERVING_TABLE: 12,
  DINING_TABLE: 12, CUTLERY_TABLE: 13, OVEN: 14, FREEZER: 16, MEDICAL_BED: 17,
  MEDICAL_SUPPLIES: 18, CABINET: 19, TRAINING_WEIGHT: 20, TRAINING_TREADMILL: 24,
  JOB_RAW_WOOD: 28, JOB_RAW_METAL: 30, JOB_PREPARED_METAL: 31, PRISONER_STASH: 34,
  WASHING_MACHINE: 35, SUN_LOUNGER: 36, TRAINING_INTERNET: 39, JOB_MAILROOM_FILE: 40,
  JOB_SELECTION: 45, CABLE_TV: 46, SOLITARY_BED: 47, PAYPHONE: 48, CHAIR: 50,
  LADDER_UP: 4, LADDER_DOWN: 5, SECURITY_CAMERA: 1, JOB_METAL_TOOLS: 42,
};

function propLabel(name) {
  if (name === "PERSONAL_DESK") return text("Hovers", 2, { inmates: "détenu" });
  return (HOVERS[name] && text("Hovers", HOVERS[name])) || label(name);
}

function targets() {
  const px = state.player.x;
  const py = state.player.y - 6;
  const list = [];
  if (state.vents) {
    for (const vent of world.vent_objects) {
      const dist = Math.hypot(vent.x * TILE + 8 - px, vent.y * TILE + 8 - py);
      if (dist < 14) list.push({ kind: "ventExit", ref: vent, dist, label: text("Hovers", 43) + " ↓" });
    }
    list.sort((a, b) => a.dist - b.dist);
    return list[0] || null;
  }
  if (state.onDesk) {
    const vent = ventNear(state.onDesk);
    if (!vent) return null;
    if (state.openVents[vent.key]) return { kind: "ventEnter", ref: vent, dist: 0, label: text("Hovers", 43) + " ↑" };
    return { kind: "info", dist: 0, label: text("Hovers", 57) + " (F)" };
  }
  for (const g of state.ground) {
    if (Boolean(g.under) === state.underground && Math.hypot(g.x - px, g.y - py) < 16) {
      list.push({ kind: "ground", ref: g, dist: 0, label: item(g.id).name });
    }
  }
  const here = keyOf(playerTile().x, playerTile().y);
  if (state.entrances[here]) {
    list.push({ kind: "hole", dist: 1, label: state.underground ? text("Hovers", 60) : text("Hovers", 5) });
  } else if (state.underground) {
    list.push({ kind: "digup", dist: 50, label: text("Hovers", 60) });
  }
  if (!state.underground) {
    for (const npc of npcs) {
      const dist = Math.hypot(npc.x - px, npc.y - 8 - py);
      if (dist < 22) list.push({ kind: "npc", ref: npc, dist: dist - 10, label: npc.name || (npc.kind === "guard" ? "Gardien" : "Détenu") });
    }
    for (const prop of props) {
      if (prop.name.startsWith("DOOR_") || prop.name.startsWith("TUT_") || prop.name === "LIGHT") continue;
      const dist = Math.hypot(prop.x * TILE + TILE / 2 - px, prop.y * TILE + TILE / 2 - py);
      if (dist < 24) list.push({ kind: "prop", ref: prop, dist: dist + 4, label: propLabel(prop.name) });
    }
  }
  list.sort((a, b) => a.dist - b.dist);
  return list[0] || null;
}

function interact() {
  const target = targets();
  if (!target || cooldown > 0) return;
  if (target.kind === "info") return;
  if (target.kind === "ventEnter") {
    Object.assign(state.player, { x: target.ref.x * TILE + 8, y: target.ref.y * TILE + TILE - 2 });
    state.onDesk = null;
    state.vents = true;
    state.flags.ventIn = target.ref.key;
    cooldown = 0.3;
    return;
  }
  if (target.kind === "ventExit") return leaveVents(target.ref);
  if (target.kind === "ground") {
    if (!give(state.inv, target.ref.id)) return say(text("Misc", 7));
    state.inv[state.inv.findIndex((s) => s && s.id === target.ref.id && s.dur === 100)].dur = target.ref.dur;
    state.ground.splice(state.ground.indexOf(target.ref), 1);
    return;
  }
  if (target.kind === "hole") {
    state.underground = !state.underground;
    say(target.label);
    return;
  }
  if (target.kind === "digup") return digUp();
  if (target.kind === "npc") return talk(target.ref);
  usePropObject(target.ref);
}

/* Sortir des gaines par une grille : on la retire et on descend dessous. */
function leaveVents(vent) {
  state.openVents[keyOf(vent.x, vent.y)] = 1;
  state.vents = false;
  let spot = { x: vent.x, y: vent.y };
  if (solidAt(spot.x, spot.y)) {
    spot = [[0, 1], [1, 0], [-1, 0], [0, -1], [1, 1], [-1, 1]].map(([dx, dy]) => ({ x: vent.x + dx, y: vent.y + dy }))
      .find((at) => !solidAt(at.x, at.y)) || spot;
  }
  Object.assign(state.player, { x: spot.x * TILE + 8, y: spot.y * TILE + TILE - 2, dir: "down" });
  if (keyOf(vent.x, vent.y) !== state.flags.ventIn) state.flags.leftVents = true;
  cooldown = 0.3;
}

function digUp() {
  const index = state.selected;
  const slot = state.inv[index];
  if (!slot || !item(slot.id).digging) return say(text("Misc", 5));
  const t = playerTile();
  const key = keyOf(t.x, t.y);
  const ground = solid[t.y] && !solid[t.y][t.x];
  toolWork(index, item(slot.id).digging * 9, "up" + key, 2, () => {
    if (!ground) return say(text("Misc", 10));
    state.entrances[key] = 1;
    state.underground = false;
  });
}

function talk(npc) {
  if (npc.ko) {
    ui.container(npc.kind === "guard" ? "Gardien" : "Détenu", npc.pockets, state, { canPut: false });
    return;
  }
  if (npc.kind === "guard") {
    npc.bubble = { text: speak("Guard_Talk"), until: performance.now() + 2600 };
    return;
  }
  if (npc.merchant) {
    ui.shop(npc.name, npc.offers, state);
    return;
  }
  const options = [];
  if (npc.offers.length) {
    options.push({ label: "Acheter", run: () => { ui.shop("Détenu", npc.offers, state); return false; } });
  }
  const favour = state.favour;
  if (favour && favour.npc === npcs.indexOf(npc)) {
    const has = state.inv.findIndex((s) => s && s.id === favour.item);
    options.push({
      label: text("Favour_Box", 6) + " ($" + favour.reward + ")", disabled: has < 0,
      run: () => { state.inv[has] = null; state.stats.money += favour.reward; state.favour = null; say("+$" + favour.reward); },
    });
  } else if (!favour) {
    const wanted = R.pick(loot.desk);
    const reward = 10 + Math.floor(Math.random() * 4) * 10;
    options.push({
      label: text("Favour_Box", 1) + " : " + item(wanted).name + " ($" + reward + ")",
      run: () => {
        state.favour = { npc: npcs.indexOf(npc), item: wanted, reward };
        say(text("Missions_Give", 1 + Math.floor(Math.random() * 3), { item: item(wanted).name }));
      },
    });
  }
  options.push({ label: text("Misc", 23) || "Fermer", run: () => true });
  ui.choose("Détenu", speak("Banter"), options);
}

function usePropObject(prop) {
  const name = prop.name;
  const key = prop.uid;
  const s = state.stats;
  const job = state.job && R.JOBS[state.job];
  const working = job && R.isWork(state.minutes);

  if (CONTAINERS.has(name)) {
    const own = name === "FORCED_PRISONER_DESK";
    const items = state.containers[key] || (state.containers[key] = []);
    ui.container(propLabel(name), items, state, {
      canPut: own || name === "PERSONAL_DESK",
      max: DESK_SLOTS,
      hint: own ? text("Popups", 2) : undefined,
      onTake: () => { if (!own && seen) raiseHeat(15); },
    });
    return;
  }
  if (SOURCES[name]) {
    if (!give(state.inv, SOURCES[name])) return say(text("Misc", 7));
    if (!working && seen) raiseHeat(20);
    say(item(SOURCES[name]).name);
    return;
  }
  if (job && name === job.machine) {
    const index = state.inv.findIndex((slot) => slot && slot.id === job.raw);
    if (index < 0) return say(text("Misc", 5));
    if (tired()) return;
    state.inv[index] = makeItem(job.product);
    s.fatigue = clamp(s.fatigue + 4, 0, 100);
    cooldown = 0.8;
    say(item(job.product).name);
    return;
  }
  if (name === "WASHING_MACHINE" || name === "JOB_METAL_TOOLS") return say(text("Misc", 5));
  if (name === "JOB_CLEAN_LAUNDRY" || name === "JOB_PREPARED_METAL") {
    const product = name === "JOB_CLEAN_LAUNDRY" ? 4 : 77;
    const index = state.inv.findIndex((slot) => slot && slot.id === product);
    if (index < 0) return say(text("Misc", 5));
    state.inv[index] = null;
    if (working && job.product === product) {
      state.jobCount += 1;
      s.money += R.PAY;
      say(text("Misc", 12) + " " + state.jobCount + "/" + R.QUOTA + " · +$" + R.PAY);
    }
    return;
  }
  if (name === "JOB_MAILROOM_FILE") {
    if (state.job !== "Mailman" || !R.isWork(state.minutes)) return say(text("Misc", 5));
    state.jobCount += 1;
    s.money += R.PAY;
    cooldown = 1;
    say(text("Action", 7) + " " + state.jobCount + "/" + R.QUOTA);
    return;
  }
  if (name === "JOB_SELECTION") return jobBoard();
  if (name === "FORCED_PRISONER_BED") {
    if (!R.isLightsOut(state.minutes)) return say(text("Popups", 11));
    if (state.minutes >= 12 * 60) state.day += 1;
    state.minutes = 8 * 60 - 1;
    s.fatigue = 0;
    s.health = 100;
    save();
    say(text("Routines", 2) + " — " + text("Routines", 14) + " " + state.day);
    return;
  }
  if (name === "DINING_TABLE" || name === "SERVING_TABLE") {
    if (!R.isMeal(state.minutes) || state.ate === state.day * 100 + R.routineAt(state.minutes).key) {
      return say(text("Misc", 5));
    }
    state.ate = state.day * 100 + R.routineAt(state.minutes).key;
    s.health = clamp(s.health + 25, 0, 100);
    s.fatigue = clamp(s.fatigue - 15, 0, 100);
    say(text("Misc", 20, { hp: 25 }));
    return;
  }
  if (name === "CUTLERY_TABLE") {
    if (!R.isMeal(state.minutes)) return say(text("Misc", 5));
    const id = R.pick([23, 27, 28]);
    if (!give(state.inv, id)) return say(text("Misc", 7));
    say(item(id).name);
    return;
  }
  if (name === "SHOWER") {
    s.fatigue = clamp(s.fatigue - 25, 0, 100);
    cooldown = 1;
    return say(text("Misc", 19, { fat: 25 }));
  }
  if (["CABLE_TV", "CHAIR", "SUN_LOUNGER", "VISITATION_PLAYER_SEAT"].includes(name)) {
    s.fatigue = clamp(s.fatigue - 15, 0, 100);
    cooldown = 1;
    return say(text("Misc", 19, { fat: 15 }));
  }
  const training = { TRAINING_WEIGHT: "strength", TRAINING_TREADMILL: "speed", TRAINING_INTERNET: "intellect" }[name];
  if (training) {
    if (tired()) return;
    s[training] = clamp(s[training] + 1, 0, 100);
    s.fatigue = clamp(s.fatigue + (training === "intellect" ? 5 : 8), 0, 100);
    cooldown = 1;
    const statKey = { strength: 1, speed: 2, intellect: 3 }[training];
    return say(text("Stats", statKey) + " " + s[training]);
  }
  if (["BED", "GUARD_BED", "MEDICAL_BED", "SOLITARY_BED"].includes(name)) return say(text("Misc", 5));
  if (["LADDER_UP", "LADDER_DOWN"].includes(name)) return say(text("Misc", 10));
  say(propLabel(name));
}

function jobBoard() {
  const available = Object.keys(R.JOBS).filter((name) => world.jobs[name] === "1" ||
    (name === "Mailman" && world.jobs.Mailman === "1"));
  const options = available.map((name) => ({
    label: text("Jobs", R.JOBS[name].label) + (state.job === name ? " ✓" : ""),
    run: () => {
      state.job = name;
      state.jobCount = 0;
      say(text("Job Board", 7).split("\n")[0]);
    },
  }));
  if (state.job) options.push({ label: text("Job Board", 2), run: () => { state.job = null; } });
  options.push({ label: text("Misc", 23) || "Fermer", run: () => true });
  ui.choose(text("Hovers", 45), state.job ? text("Job_Descrip", state.job) : text("Job Board", 1), options);
}

game.actions = {
  select(index) {
    state.selected = index;
    ui.renderBar(state);
  },
  removeWeapon() {
    if (!state.weapon) return;
    if (!give(state.inv, state.weapon.id)) return say(text("Misc", 7));
    state.inv[state.inv.findIndex((s) => s && s.id === state.weapon.id && s.dur === 100)].dur = state.weapon.dur;
    state.weapon = null;
  },
  equip(index) {
    const slot = state.inv[index];
    if (!slot) return;
    const it = item(slot.id);
    if (it.outfit) {
      state.inv[index] = state.outfit;
      state.outfit = slot;
    } else if (it.weapon) {
      state.inv[index] = state.weapon;
      state.weapon = slot;
    }
    ui.renderBar(state);
  },
  removeOutfit() {
    if (!state.outfit) return;
    if (!give(state.inv, state.outfit.id)) return say(text("Misc", 7));
    state.outfit = null;
  },
  craft(resultId) {
    const recipe = D.recipes.find((r) => r.result === resultId);
    const result = craft(recipe, state.inv, state.stats.intellect);
    if (!result.smartEnough) return say(text("Misc", 4, { int: recipe.intellect - state.stats.intellect }));
    if (result.crafted) say(item(resultId).name + " ✓");
    ui.renderBar(state);
  },
  buy(offers, index) {
    const offer = offers[index];
    if (state.stats.money < offer.price) return;
    if (!give(state.inv, offer.id)) return say(text("Misc", 7));
    state.stats.money -= offer.price;
    offers.splice(index, 1);
    ui.renderBar(state);
  },
};

/* --- boucle ---------------------------------------------------------------- */

function axis(positive, negative) {
  return (keys.has(positive) ? 1 : 0) - (keys.has(negative) ? 1 : 0);
}

function updateNpc(npc, dt) {
  if (npc.ko > 0) {
    npc.ko -= dt;
    if (npc.ko <= 0) { npc.ko = 0; npc.health = 100; }
    return;
  }
  const dist = Math.hypot(npc.x - state.player.x, npc.y - state.player.y);
  const chasing = !state.underground && ((npc.kind === "guard" && state.stats.heat >= 99) || npc.hostile > 0);
  if (npc.hostile > 0) npc.hostile -= dt;
  if (chasing) {
    npc.repath -= dt;
    if (npc.repath <= 0 || !npc.path) {
      npc.path = bfs(solid, tileOf(npc), playerTile(), npcPass) || [];
      npc.repath = 0.5;
    }
    follow(npc, npc.kind === "guard" ? 70 : 58, dt);
    if (dist < 14) {
      if (npc.kind === "guard" && state.stats.heat >= 99) return caught(R.isLightsOut(state.minutes) ? 3 : 20);
      npc.hit -= dt;
      if (npc.hit <= 0) {
        npc.hit = 0.8;
        state.stats.health -= 7;
        if (state.stats.health <= 0) knockedOut();
      }
    }
    return;
  }
  if (npc.wait > 0) { npc.wait -= dt; return; }
  if (!npc.path || !npc.path.length) {
    const goal = randomTileIn(npcZone(npc, state.minutes, world.zones), npcPass);
    npc.path = goal ? bfs(solid, tileOf(npc), goal, npcPass) : null;
    if (!npc.path) { npc.wait = 2; return; }
  }
  if (follow(npc, npc.kind === "guard" ? 36 : 32, dt)) {
    npc.path = null;
    npc.wait = 2 + Math.random() * 6;
  }
}

/* Deplacement du joueur : murs, bureaux (on y monte en poussant contre), gaines. */
/* Marche vers une case cliquee : on suit le chemin calcule a la souris. */
function followWalk(dt) {
  const p = state.player;
  if (!state.walk || !state.walk.length) return false;
  if (state.onDesk || state.vents || state.underground) {
    state.walk = null;
    return false;
  }
  const next = state.walk[0];
  const tx = next.x * TILE + TILE / 2;
  const ty = next.y * TILE + TILE - 2;
  const dx = tx - p.x;
  const dy = ty - p.y;
  const dist = Math.hypot(dx, dy);
  p.dir = Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? "right" : "left") : (dy > 0 ? "down" : "up");
  p.step += dt * 7;
  const step = (58 + state.stats.speed * 0.5) * (state.stats.fatigue >= 100 ? 0.6 : 1) * dt;
  if (dist <= step) {
    Object.assign(p, { x: tx, y: ty });
    state.walk.shift();
  } else {
    p.x += (dx / dist) * step;
    p.y += (dy / dist) * step;
  }
  return true;
}

function move(dt) {
  const s = state.stats;
  const p = state.player;
  const dx = axis("ArrowRight", "ArrowLeft") + axis("KeyD", "KeyA");
  const dy = axis("ArrowDown", "ArrowUp") + axis("KeyS", "KeyW");
  if (!dx && !dy) {
    climb = 0;
    climbed = false;
    if (followWalk(dt)) return;
    return;
  }
  state.walk = null;
  p.dir = Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? "right" : "left") : (dy > 0 ? "down" : "up");
  p.step += dt * 7;

  if (state.onDesk) {
    if (climbed) return;
    climb += dt;
    if (climb < 0.2) return;
    const f = facingTile();
    if (solidAt(f.x, f.y)) return;
    state.onDesk = null;
    climb = 0;
    Object.assign(p, { x: f.x * TILE + 8, y: f.y * TILE + TILE - 2 });
    return;
  }

  const length = Math.hypot(dx, dy);
  const step = (58 + s.speed * 0.5) * (s.fatigue >= 100 ? 0.6 : 1) * dt;
  const moveX = (dx / length) * step;
  const moveY = (dy / length) * step;
  const freeX = !blocked(p.x + moveX, p.y);
  const freeY = !blocked(p.x, p.y + moveY);
  if (freeX) p.x += moveX;
  if (freeY) p.y += moveY;

  const desk = !state.underground && !state.vents && !state.carrying && (!freeX || !freeY) && deskAt(facingTile().x, facingTile().y);
  if (!desk) {
    climb = 0;
    return;
  }
  climb += dt;
  if (climb < 0.3) return;
  climb = 0;
  climbed = true;
  state.onDesk = { x: desk.x, y: desk.y, uid: desk.uid };
  Object.assign(p, { x: desk.x * TILE + 8, y: desk.y * TILE + TILE - 2 });
}

function update(dt) {
  if (game.paused || ended) return;
  const s = state.stats;
  const p = state.player;

  if (tut) {
    move(dt);
    cooldown = Math.max(0, cooldown - dt);
    s.health = clamp(s.health + dt * 0.03, 0, 100);
    for (const npc of npcs) updateNpc(npc, dt);
    tut.update(state, npcs);
    if (toastUntil && performance.now() > toastUntil) {
      $("toast").classList.remove("on");
      toastUntil = 0;
    }
    return;
  }

  state.minutes += dt;
  if (state.minutes >= 1440) {
    state.minutes -= 1440;
    state.day += 1;
  }
  if (state.refilled !== state.day) {
    refill();
    state.jobCount = 0;
  }
  const routine = R.routineAt(state.minutes);
  if (!lastRoutine || lastRoutine.key !== routine.key || lastRoutine.start !== routine.start) {
    if (lastRoutine) onRoutineChange(lastRoutine, routine);
    lastRoutine = routine;
  }

  move(dt);

  seen = guardsSee();
  s.health = clamp(s.health + dt * 0.03, 0, 100);
  s.fatigue = clamp(s.fatigue - dt * 0.02, 0, 100);
  cooldown = Math.max(0, cooldown - dt);

  /* Absence a la routine exigee. */
  const zone = requiredZone();
  const disguised = state.outfit && R.GUARD_OUTFITS.includes(state.outfit.id) && s.heat < 70;
  let suspicious = false;
  if (zone && world.zones[zone] && state.minutes - routine.start > 10 && !inZone(zone) && !disguised) {
    raiseHeat(dt * (seen ? 3 : 1.2), speak("Guards_Move"));
    suspicious = true;
  }
  const held = state.inv[state.selected];
  if (held && seen && item(held.id).weapon && item(held.id).illegal) {
    raiseHeat(dt * 8, speak("DropIt"));
    suspicious = true;
  }
  if (!suspicious && !seen) s.heat = clamp(s.heat - dt * 0.6, 0, 100);

  /* Detecteurs de contrebande. */
  const here = playerTile();
  const detector = !state.underground && props.find((prop) => prop.name === "CONTRABAND_DETECTOR" && prop.x === here.x && prop.y === here.y);
  if (detector && detector !== lastDetector) {
    const contraband = state.inv.some((slot) => slot && item(slot.id).illegal);
    if (contraband && !hasAny(state.inv, R.POUCHES)) {
      raiseHeat(60, speak("Guards_Halt"));
      say(text("Hovers", 11) + " !");
    }
  }
  lastDetector = detector || null;

  /* Les gardiens reperent les trous et clotures decoupees. */
  for (const [key, kind] of Object.entries(state.broken)) {
    const [x, y] = key.split(",").map(Number);
    for (const npc of npcs) {
      if (npc.kind !== "guard" || npc.ko) continue;
      const t = tileOf(npc);
      if (Math.abs(t.x - x) + Math.abs(t.y - y) <= 4 && lineOfSight(solid, t, { x, y })) {
        delete state.broken[key];
        raiseHeat(100);
        say(text("Caught", kind === "fence" ? 5 : 8));
        break;
      }
    }
  }

  for (const npc of npcs) updateNpc(npc, dt);

  const perimeter = world.perimeter;
  if (!state.underground && !state.vents && (here.x < perimeter[0] || here.x > perimeter[2] || here.y < perimeter[1] || here.y > perimeter[3])) {
    escaped();
  }

  if (toastUntil && performance.now() > toastUntil) {
    $("toast").classList.remove("on");
    toastUntil = 0;
  }
}

/* --- rendu ----------------------------------------------------------------- */

function resize() {
  const ratio = window.devicePixelRatio || 1;
  canvas.width = Math.floor(window.innerWidth * ratio);
  canvas.height = Math.floor(window.innerHeight * ratio);
}

const DOOR_COLORS = {
  DOOR_RED_KEY: "#c0392b", DOOR_ORANGE_KEY: "#e67e22", DOOR_PRISON_ENTRANCE: "#8e44ad",
  DOOR_KITCHEN: "#27ae60", DOOR_LAUNDRY: "#27ae60", DOOR_MAILROOM: "#27ae60",
  DOOR_METALSHOP: "#27ae60", DOOR_JANITOR: "#27ae60",
};

function drawDoor(door) {
  const x = door.x * TILE;
  const y = door.y * TILE;
  const near = Math.hypot(x + 8 - state.player.x, y + 8 - state.player.y) < 20;
  const open = canOpenDoor(door);
  if (open && near) {
    ctx.fillStyle = "rgba(0,0,0,.3)";
    ctx.fillRect(x + 2, y + 13, TILE - 4, 3);
    return;
  }
  const sprite = { DOOR_GENERAL: "Door - Cell", DOOR_GENERAL_OUTSIDE: "Door - Cell", TUT_DOOR_OUTSIDE: "Door - Outside" }[door.name];
  if (sprite) {
    sprites.drawAnim(ctx, sprite, 0, open ? 16 : 0, 0, x, y);
    return;
  }
  ctx.fillStyle = "#3a2410";
  ctx.fillRect(x + 1, y + 1, TILE - 2, TILE - 2);
  ctx.fillStyle = DOOR_COLORS[door.name] || "#d4b106";
  ctx.fillRect(x + 3, y + 3, TILE - 6, TILE - 6);
  ctx.fillStyle = open ? "#f0e6c8" : "#1a1a1a";
  ctx.fillRect(x + TILE - 6, y + TILE / 2 - 1, 2, 2);
}

function drawBubble(npc, camX, camY, scale) {
  if (!npc.bubble || performance.now() > npc.bubble.until || !npc.bubble.text) return;
  const sx = (npc.x - camX) * scale;
  const sy = (npc.y - 22 - camY) * scale;
  ctx.font = Math.round(11 * (window.devicePixelRatio || 1)) + "px system-ui, sans-serif";
  const w = ctx.measureText(npc.bubble.text).width + 12;
  const h = 18 * (window.devicePixelRatio || 1);
  ctx.fillStyle = "rgba(255,255,255,.94)";
  ctx.fillRect(sx - w / 2, sy - h, w, h);
  ctx.fillStyle = "#111";
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(npc.bubble.text, sx, sy - h / 2);
}

function draw() {
  const ratio = window.devicePixelRatio || 1;
  const scale = ratio * ZOOM;
  const viewW = canvas.width / scale;
  const viewH = canvas.height / scale;
  const mapW = world.size.width * TILE;
  const mapH = world.size.height * TILE;
  const p = state.player;
  const camX = clamp(p.x - viewW / 2, 0, Math.max(0, mapW - viewW));
  const camY = clamp(p.y - viewH / 2, 0, Math.max(0, mapH - viewH));

  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.fillStyle = "#0b1014";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.setTransform(scale, 0, 0, scale, -camX * scale, -camY * scale);
  ctx.imageSmoothingEnabled = false;

  const view = [Math.floor(camX / TILE), Math.floor(camY / TILE), Math.ceil((camX + viewW) / TILE), Math.ceil((camY + viewH) / TILE)];
  const now = performance.now();

  if (state.underground) {
    ctx.fillStyle = "#2b1d12";
    ctx.fillRect(0, 0, mapW, mapH);
    for (const key of Object.keys(state.tunnels)) {
      const [x, y] = key.split(",").map(Number);
      ctx.fillStyle = state.entrances[key] ? "#9c7a52" : "#6b4c2e";
      ctx.fillRect(x * TILE, y * TILE, TILE, TILE);
    }
  } else {
    ctx.drawImage(state.vents || state.onDesk ? D.ventsImage : D.mapImage, 0, 0);
    for (const [key, kind] of Object.entries(state.broken)) {
      const [x, y] = key.split(",").map(Number);
      ctx.fillStyle = kind === "fence" ? "rgba(70,110,40,.85)" : "#1b120b";
      ctx.fillRect(x * TILE + 2, y * TILE + 2, TILE - 4, TILE - 4);
    }
    for (const key of Object.keys(state.entrances)) {
      const [x, y] = key.split(",").map(Number);
      sprites.drawAnim(ctx, "Dig Hole", 0, 0, 0, x * TILE + 8, y * TILE + 8);
    }
    drawProps();
    for (const vent of world.vent_objects) {
      const open = state.openVents[keyOf(vent.x, vent.y)];
      sprites.drawAnim(ctx, "Vent Cover", open ? 1 : 0, 0, 0, vent.x * TILE, vent.y * TILE);
    }
    /* Couche superieure (sur un bureau ou dans les gaines) : parois des gaines
       sombres ; dans les gaines, tout le reste est dans l'ombre. */
    if (state.vents || state.onDesk) {
      for (let y = view[1]; y <= view[3]; y += 1) {
        const row = vents[y];
        if (!row) continue;
        for (let x = view[0]; x <= view[2]; x += 1) {
          if (row[x] === "2") ctx.fillStyle = "rgba(28,30,34,.9)";
          else if (row[x] === "0" && state.vents) ctx.fillStyle = "rgba(0,0,0,.72)";
          else continue;
          ctx.fillRect(x * TILE, y * TILE, TILE, TILE);
        }
      }
    }
  }

  for (const [key, value] of Object.entries(work)) {
    const match = key.match(/^(?:d|u|up|v)?(-?\d+),(-?\d+)$/);
    if (!match) continue;
    ctx.fillStyle = "rgba(0,0,0," + (0.15 + value / 250) + ")";
    ctx.fillRect(Number(match[1]) * TILE + 4, Number(match[2]) * TILE + 4, TILE - 8, TILE - 8);
  }

  for (const g of state.ground) if (Boolean(g.under) === state.underground) sprites.drawItem(ctx, g.id, g.x, g.y);

  const marks = tut ? tut.marks(state, npcs) : null;
  if (marks && marks.ghost && Math.floor(now / 400) % 2) {
    sprites.drawAnim(ctx, "TutArrow 2", 2, 0, Math.floor(now / 400), marks.ghost.x, marks.ghost.y);
  }

  const people = state.underground || state.vents ? [] : npcs.slice();
  people.push({ player: true, y: p.y });
  people.sort((a, b) => a.y - b.y);
  for (const who of people) {
    if (who.player) {
      const lift = state.onDesk ? 6 : 0;
      sprites.drawCharacter(ctx, "Player_" + state.look, outfitSprite(state.outfit && state.outfit.id),
        p.dir, keys.size ? p.step : 0, p.x, p.y - lift);
      if (state.carrying) sprites.drawAnim(ctx, "Desks", 0, 24, 0, p.x - 8, p.y - 30);
    } else {
      sprites.drawCharacter(ctx, who.body, who.outfit, who.dir, who.path && who.path.length ? who.step : 0,
        who.x, who.y, who.ko ? 0.45 : 1);
      if (who.merchant && who.offers.length && Math.floor(now / 350) % 2) drawBag(who.x, who.y - 26);
    }
  }

  if (marks && marks.arrow) {
    const bob = Math.round(Math.sin(now / 150) * 2);
    sprites.drawAnim(ctx, "TutArrow", 0, 24, Math.floor(now / 120), marks.arrow.x, marks.arrow.y - 10 + bob);
  }
  if (marks && marks.dest && Math.hypot(marks.dest.x - p.x, marks.dest.y - p.y) > 50) {
    const angle = Math.atan2(marks.dest.y - p.y, marks.dest.x - p.x);
    ctx.save();
    ctx.translate(p.x + Math.cos(angle) * 22, p.y - 8 + Math.sin(angle) * 22);
    ctx.rotate(angle);
    sprites.drawAnim(ctx, "Dest Arrow", 0, 0, Math.floor(now / 120), 0, 0, true);
    ctx.restore();
  }

  ctx.setTransform(1, 0, 0, 1, 0, 0);
  if (!tut && R.isLightsOut(state.minutes) && !state.underground) {
    ctx.fillStyle = "rgba(5,10,35,.42)";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
  }
  /* Sous terre il fait noir : halo autour du joueur (Underground_Lighting). */
  if (state.underground) {
    const cx = (p.x - camX) * scale;
    const cy = (p.y - 8 - camY) * scale;
    const glow = ctx.createRadialGradient(cx, cy, 20 * scale, cx, cy, 70 * scale);
    glow.addColorStop(0, "rgba(0,0,0,0)");
    glow.addColorStop(1, "rgba(0,0,0,.92)");
    ctx.fillStyle = glow;
    ctx.fillRect(0, 0, canvas.width, canvas.height);
  }
  if (!state.underground && !state.vents) for (const npc of npcs) drawBubble(npc, camX, camY, scale);
}

/* Objets poses de la carte, avec leurs sprites de l'executable. */
const PROP_SPRITES = {
  PERSONAL_DESK: ["Desks", 0, 24], FORCED_PRISONER_DESK: ["Desks", 0, 24],
  FORCED_PRISONER_BED: ["Bed - Player", 0, 24], BED: ["Bed - NPC", 1, 24],
  TOILET: ["Toilet 2", 0, 24],
};

function drawProps() {
  for (const prop of props) {
    if (prop.carried) continue;
    if (prop.name.startsWith("DOOR_") && doors.has(keyOf(prop.x, prop.y))) {
      drawDoor(prop);
      continue;
    }
    const sprite = PROP_SPRITES[prop.name];
    if (sprite) sprites.drawAnim(ctx, sprite[0], sprite[1], sprite[2], 0, prop.x * TILE, prop.y * TILE);
  }
}

/* Sac jaune clignotant : le detenu a des objets a vendre. */
function drawBag(x, y) {
  ctx.fillStyle = "#1a1206";
  ctx.fillRect(x - 4, y - 4, 9, 8);
  ctx.fillStyle = "#f2c230";
  ctx.fillRect(x - 3, y - 3, 7, 6);
  ctx.fillRect(x - 1, y - 5, 3, 2);
}

/* --- interface ------------------------------------------------------------- */

function hhmm(minutes) {
  const total = Math.floor(minutes) % 1440;
  return String(Math.floor(total / 60)).padStart(2, "0") + ":" + String(total % 60).padStart(2, "0");
}

const ZONE_NAMES = {
  YourCell: "Ta cellule", Rollcall: "Appel", Canteen: "Cantine", Kitchen: "Cuisine",
  Gym: "Salle de sport", Showers: "Douches", Laundry: "Laverie", Woodshop: "Menuiserie",
  Metalshop: "Atelier métal", Tailorshop: "Couture", Deliveries: "Courrier", Janitor: "Entretien",
  Gardening: "Jardin", SHU: "Isolement", Library: "Bibliothèque",
};

function currentZone() {
  if (state.underground) return text("Action", 2).replace("...", "");
  if (state.vents) return text("Hovers", 43);
  if (inZone("YourCell") && tut) return ZONE_NAMES.YourCell;
  for (const name of Object.keys(world.zones)) {
    if (!inZone(name)) continue;
    if (name.startsWith("Cells")) return "Cellules";
    if (name.startsWith("Safe")) return "Cour";
    return ZONE_NAMES[name] || label(name);
  }
  return "—";
}

function bar(name, value, cls = "") {
  return '<div class="stat ' + cls + '"><span>' + name + "</span>" +
    '<div class="bar"><i style="width:' + Math.round(value) + '%"></i></div></div>';
}

let barKey = "";

function hud() {
  const s = state.stats;
  $("day").textContent = tut ? text("Title_Play", 18) : text("Routines", 14) + " " + state.day;
  $("time").textContent = hhmm(state.minutes);
  $("where").textContent = currentZone();
  const routine = R.routineAt(state.minutes);
  const quota = state.job && R.isWork(state.minutes) ? " · " + text("Misc", 12) + " " + state.jobCount + "/" + R.QUOTA : "";
  $("activity").textContent = tut ? "" : text("Routines", routine.key) + quota;
  $("stats").innerHTML =
    '<div class="money">' + text("HUD", 1) + " <b>$" + s.money + "</b></div>" +
    bar(text("HUD", 2), s.heat, "heat") + bar(text("HUD", 3), s.health, "health") +
    bar(text("HUD", 4), s.fatigue, "fatigue") +
    '<div class="mini">' + text("Stats", 1).slice(0, 3) + " " + Math.round(s.strength) + " · " +
    text("Stats", 2).slice(0, 3) + " " + Math.round(s.speed) + " · " + text("Stats", 3).slice(0, 3) + " " +
    Math.round(s.intellect) + "</div>";
  const key = JSON.stringify([state.inv, state.outfit, state.weapon, state.selected]);
  if (key !== barKey) {
    barKey = key;
    ui.renderBar(state);
  }
  const target = targets();
  const desk = state.carrying ? "R — poser le bureau" : !state.onDesk && !state.vents && !state.underground && carryableDesk() ? "R — porter le bureau" : "";
  $("prompt").textContent = [target ? "E — " + target.label : "", desk].filter(Boolean).join(" · ");
}

function loop(now) {
  const dt = previous ? Math.min(0.05, (now - previous) / 1000) : 0;
  previous = now;
  update(dt);
  draw();
  hud();
  requestAnimationFrame(loop);
}

/* --- ecran de depart ------------------------------------------------------- */

function startScreen() {
  if (tut) return tutorialScreen();
  const saved = loadSave();
  let look = saved ? saved.look : 0;
  $("prison-name").textContent = world.info.MapName || mapName;
  $("warden").textContent = world.info.Warden ? "Directeur " + world.info.Warden : "";
  const looks = $("looks");
  looks.innerHTML = "";
  for (let n = 0; n < PLAYER_LOOKS; n += 1) {
    const button = document.createElement("button");
    button.type = "button";
    button.setAttribute("aria-pressed", n === look ? "true" : "false");
    button.setAttribute("aria-label", "Apparence " + (n + 1));
    button.appendChild(sprites.portrait("Player_" + n, "Outfit - Inmate", 3));
    button.onclick = () => {
      look = n;
      for (const other of looks.children) other.setAttribute("aria-pressed", "false");
      button.setAttribute("aria-pressed", "true");
    };
    looks.appendChild(button);
  }
  const name = $("player-name");
  const letter = () => (world.info.Intro || "").split("$name").join(name.value || "Détenu")
    .split("$mapname").join(world.info.MapName || mapName).replace(/#/g, "\n\n");
  $("letter").textContent = letter();
  name.oninput = () => { $("letter").textContent = letter(); };
  $("continue").hidden = !saved;
  const begin = () => {
    $("start").hidden = true;
    spawnNpcs();
    game.paused = false;
    ui.renderBar(state);
    say(text("Routines", R.routineAt(state.minutes).key));
  };
  $("continue").onclick = () => { state = upgrade(saved); placeProps(); begin(); };
  $("new-game").onclick = () => { newGame(name.value.trim() || "Détenu", look); placeProps(); begin(); };
}

/* Didacticiel : comme « Didacticiel » sur l'ecran titre, pas de lettre du directeur. */
function tutorialScreen() {
  $("prison-name").textContent = text("Tut", 1);
  $("warden").textContent = "";
  $("letter").textContent = "";
  $("continue").hidden = true;
  $("new-game").textContent = text("Title_Play", 15) || "Démarrer";
  let look = 0;
  const looks = $("looks");
  looks.innerHTML = "";
  for (let n = 0; n < PLAYER_LOOKS; n += 1) {
    const button = document.createElement("button");
    button.type = "button";
    button.setAttribute("aria-pressed", n === look ? "true" : "false");
    button.setAttribute("aria-label", "Apparence " + (n + 1));
    button.appendChild(sprites.portrait("Player_" + n, "Outfit - Inmate", 3));
    button.onclick = () => {
      look = n;
      for (const other of looks.children) other.setAttribute("aria-pressed", "false");
      button.setAttribute("aria-pressed", "true");
    };
    looks.appendChild(button);
  }
  $("new-game").onclick = () => {
    newGame($("player-name").value.trim() || "Détenu", look);
    placeProps();
    $("start").hidden = true;
    spawnNpcs();
    game.paused = false;
    ui.renderBar(state);
  };
}

game.portrait = () => sprites.portrait("Player_" + state.look, outfitSprite(state.outfit && state.outfit.id), 4);

/* --- entrees --------------------------------------------------------------- */

const ACTIONS = {
  KeyE: interact,
  KeyF: useSelected,
  Space: attack,
  KeyX: dropSelected,
  KeyR: carry,
  KeyC: () => ui.crafting(state, D.recipes),
  KeyI: () => ui.profile(state, state.job ? text("Jobs", R.JOBS[state.job].label) : text("Jobs", 11)),
};

function act(code) {
  if (!state || ended) return;
  if (!$("start").hidden) return;
  if (code === "Escape") {
    if (!ui.close()) location.href = "/";
    return;
  }
  if (game.paused) return;
  if (/^Digit[1-6]$/.test(code)) return game.actions.select(Number(code.slice(5)) - 1);
  if (ACTIONS[code]) ACTIONS[code]();
}

window.addEventListener("keydown", (event) => {
  if (event.target.tagName === "INPUT") return;
  if (["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Space"].includes(event.code)) event.preventDefault();
  if (event.repeat && ACTIONS[event.code]) return;
  if (ACTIONS[event.code] || event.code === "Escape" || /^Digit/.test(event.code)) {
    act(event.code);
    return;
  }
  keys.add(event.code);
});
window.addEventListener("keyup", (event) => keys.delete(event.code));
window.addEventListener("blur", () => keys.clear());
window.addEventListener("resize", resize);

for (const button of document.querySelectorAll("#touch button")) {
  const code = button.dataset.key;
  button.addEventListener("pointerdown", (event) => {
    event.preventDefault();
    if (code.startsWith("Arrow")) keys.add(code);
    else act(code);
  });
  const release = () => keys.delete(code);
  button.addEventListener("pointerup", release);
  button.addEventListener("pointerleave", release);
  button.addEventListener("pointercancel", release);
}

/* --- souris ---------------------------------------------------------------- */

/* Camera du rendu : meme cadrage que `draw`, pour retrouver la case cliquee. */
function camera() {
  const ratio = window.devicePixelRatio || 1;
  const scale = ratio * ZOOM;
  const viewW = canvas.width / scale;
  const viewH = canvas.height / scale;
  const mapW = world.size.width * TILE;
  const mapH = world.size.height * TILE;
  return {
    viewW, viewH,
    x: clamp(state.player.x - viewW / 2, 0, Math.max(0, mapW - viewW)),
    y: clamp(state.player.y - viewH / 2, 0, Math.max(0, mapH - viewH)),
  };
}

function tileUnder(event) {
  const rect = canvas.getBoundingClientRect();
  const cam = camera();
  const x = cam.x + ((event.clientX - rect.left) * cam.viewW) / rect.width;
  const y = cam.y + ((event.clientY - rect.top) * cam.viewH) / rect.height;
  return { x: Math.floor(x / TILE), y: Math.floor(y / TILE) };
}

function faceToward(tile) {
  const t = playerTile();
  const dx = tile.x - t.x;
  const dy = tile.y - t.y;
  if (!dx && !dy) return;
  state.player.dir = Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? "right" : "left") : (dy > 0 ? "down" : "up");
}

/* Case voisine : le clic agit comme E / F, sinon le joueur y marche. */
function inReach(tile) {
  const t = playerTile();
  return Math.max(Math.abs(tile.x - t.x), Math.abs(tile.y - t.y)) <= 1;
}

function walkTo(tile) {
  const goal = solidAt(tile.x, tile.y)
    ? [[0, 1], [1, 0], [-1, 0], [0, -1], [1, 1], [-1, 1], [1, -1], [-1, -1]]
      .map(([dx, dy]) => ({ x: tile.x + dx, y: tile.y + dy }))
      .find((at) => !solidAt(at.x, at.y))
    : tile;
  if (!goal) return say(text("Misc", 10));
  const path = bfs(solid, playerTile(), goal, (x, y) => !solidAt(x, y));
  if (!path || !path.length) return say(text("Misc", 10));
  state.walk = path;
}

function mouseReady(event) {
  return Boolean(state) && !ended && !game.paused && $("start").hidden && event.target === canvas;
}

canvas.addEventListener("click", (event) => {
  if (!mouseReady(event)) return;
  const tile = tileUnder(event);
  if (!inReach(tile)) return walkTo(tile);
  faceToward(tile);
  interact();
});

canvas.addEventListener("contextmenu", (event) => {
  event.preventDefault();
  if (!mouseReady(event)) return;
  const tile = tileUnder(event);
  if (!inReach(tile)) return walkTo(tile);
  faceToward(tile);
  if (deskAt(tile.x, tile.y)) carry();
  else useSelected();
});

/* --- demarrage ------------------------------------------------------------- */

async function boot() {
  try {
    D = await loadAll(mapName);
  } catch (error) {
    $("prison").textContent = "carte introuvable";
    return;
  }
  world = D.world;
  R.setSchedule(D.logic);
  solid = world.solid.map((row) => row.split("").map(Number));
  itemsById = Object.fromEntries(D.items.map((it) => [it.id, it]));
  text = makeText(D.texts);
  speak = makeSpeech(D.speech);
  sprites = makeSprites(D.sprites, D.atlas);
  Object.assign(game, { sprites, itemsById, text });
  ui = makeUI(game);
  vents = world.vents || [];
  props = world.objects.map((object) => ({ ...object, uid: keyOf(object.x, object.y), home: [object.x, object.y] }));
  if (world.tutorial) {
    game.ui = ui;
    tut = makeTutorial(game);
    for (const at of TUTORIAL.outsideDoors) {
      props.push({ x: at.x, y: at.y, name: "TUT_DOOR_OUTSIDE", uid: keyOf(at.x, at.y), home: [at.x, at.y] });
    }
  }
  doors = new Map(props.filter((prop) => prop.name.startsWith("DOOR_") || prop.name === "TUT_DOOR_OUTSIDE")
    .map((prop) => [keyOf(prop.x, prop.y), prop]));
  loot = R.lootTables(D.items, world.info.Tileset || "perks");
  $("prison").textContent = world.info.MapName || mapName;
  state = null;
  newGame("Détenu", 0);
  startScreen();
  resize();
  requestAnimationFrame(loop);
}

// Point d'entree des verifications automatiques du builder.
window.__jeu = {
  get state() { return state; }, get npcs() { return npcs; }, get props() { return props; },
  recipes: () => D.recipes, interact, useSelected, targets, act, carry, attack,
};

boot();
