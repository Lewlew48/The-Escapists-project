/* Securite de la prison : ce que les gardiens remarquent, et comment le cacher.

   * camouflage : poster (99) ou faux bloc de mur (116) sur un mur casse,
     fausse cloture (174) sur un grillage decoupe, fausse grille (117) sur une
     grille d'aeration ouverte ([Hovers] 44 « Fausse grille », 51 « Faux mur ») ;
     un trou de tunnel est cache par un bureau pose dessus ;
   * decouvertes : les gardiens qui voient un trou non cache donnent l'alerte
     avec le motif correspondant de [Caught] (5, 7, 8, 9) ;
   * ronde nocturne : une heure apres l'extinction des feux, cellule vide sans
     mannequin (126) dans le lit = alerte ([Caught] 3) ;
   * cameras (SECURITY_CAMERA) : elles voient comme un gardien ; les objets a
     champ CamDis de items_<lang>.dat (scotch, mousse a raser, dentifrice) les
     aveuglent un temps (CamDis / 50 minutes de jeu, 50 images par seconde) ;
   * tireurs (PRISON_SNIPER) : en alerte maximale, ils tirent sur le joueur
     a portee de leur tour (hors tunnels et gaines). */

import { TILE } from "./rules.js";
import { lineOfSight, tileOf } from "./npc.js";

export const COVERS = { wall: [99, 116], fence: [174], vent: [117] };
export const BED_DUMMY = 126;
const SIGHT = 4;
const CAMERA_RANGE = 6;
const SNIPER_RANGE = 14;
const BED_CHECK_AFTER = 60;

const CAUGHT_FOR = { wall: 8, fence: 5, bars: 6, vent: 7, tunnel: 9 };

export function makeSecurity(env) {
  const { item, text, say, keyOf } = env;
  let sniperTimer = 0;

  const covered = (key) => Boolean(env.state().covered[key]);

  /* Bureau ou autre objet pose sur une case : cache un trou de tunnel. */
  const propOn = (x, y) => env.props().some((prop) => !prop.carried && prop.x === x && prop.y === y &&
    !prop.name.startsWith("DOOR_") && prop.name !== "LIGHT");

  /* Utiliser un objet de camouflage, un mannequin ou un objet CamDis. */
  function useHeld(index) {
    const state = env.state();
    const slot = state.inv[index];
    if (!slot) return false;
    if (slot.id === BED_DUMMY) return placeDummy(index);
    if (item(slot.id).camdis) return blindCamera(index);

    if (COVERS.vent.includes(slot.id)) {
      const vent = state.onDesk && env.ventNear(state.onDesk);
      if (!vent || !state.openVents[vent.key] || covered(vent.key)) return false;
      state.covered[vent.key] = slot.id;
      state.inv[index] = null;
      say(text("Hovers", 44));
      return true;
    }
    const kind = COVERS.wall.includes(slot.id) ? "wall" : COVERS.fence.includes(slot.id) ? "fence" : null;
    if (!kind) return false;
    const target = env.facingTile();
    const key = keyOf(target.x, target.y);
    if (state.broken[key] !== kind || covered(key)) return false;
    state.covered[key] = slot.id;
    state.inv[index] = null;
    say(text("Hovers", kind === "wall" ? 51 : 54));
    return true;
  }

  /* Reprendre un camouflage pose (E sur la case). */
  function coverAt(key) {
    return env.state().covered[key] || null;
  }

  function removeCover(key) {
    const state = env.state();
    const id = state.covered[key];
    if (!id) return;
    if (!env.give(state.inv, id)) return say(text("Misc", 7));
    delete state.covered[key];
    say(item(id).name);
  }

  /* --- mannequin --------------------------------------------------------- */

  function ownBed() {
    return env.props().find((prop) => prop.name === "FORCED_PRISONER_BED" || prop.name === "FORCED_SIDEWAYS_PRISONER_BED");
  }

  function placeDummy(index) {
    const state = env.state();
    const bed = ownBed();
    if (!bed || state.dummy) return false;
    const p = env.state().player;
    if (Math.hypot(bed.x * TILE + 8 - p.x, bed.y * TILE + 8 - p.y) > 28) return false;
    state.inv[index] = null;
    state.dummy = true;
    say(item(BED_DUMMY).name + " ✓");
    return true;
  }

  function takeDummy() {
    const state = env.state();
    if (!state.dummy) return false;
    if (!env.give(state.inv, BED_DUMMY)) { say(text("Misc", 7)); return true; }
    state.dummy = false;
    say(item(BED_DUMMY).name);
    return true;
  }

  /* --- cameras ----------------------------------------------------------- */

  const cameras = () => env.props().filter((prop) => prop.name === "SECURITY_CAMERA");
  const cameraOn = (camera) => (env.state().cameras[camera.uid] || 0) <= env.clock();

  function blindCamera(index) {
    const state = env.state();
    const slot = state.inv[index];
    const me = tileOf(state.player);
    const camera = cameras().find((cam) => Math.abs(cam.x - me.x) + Math.abs(cam.y - me.y) <= 2);
    if (!camera) return false;
    state.cameras[camera.uid] = env.clock() + item(slot.id).camdis / 50;
    env.wear(index);
    say(text("Hovers", 1) + " ✗");
    return true;
  }

  function camerasSee() {
    const state = env.state();
    if (state.underground || state.vents) return false;
    const me = tileOf(state.player);
    return cameras().some((cam) => cameraOn(cam) &&
      Math.hypot(cam.x - me.x, cam.y - me.y) <= CAMERA_RANGE && lineOfSight(env.solid(), cam, me));
  }

  /* --- ce que voient les gardiens ---------------------------------------- */

  function evidence() {
    const state = env.state();
    const list = [];
    for (const [key, kind] of Object.entries(state.broken)) {
      if (!covered(key)) list.push({ key, kind });
    }
    for (const key of Object.keys(state.openVents)) {
      if (!covered(key)) list.push({ key, kind: "vent" });
    }
    for (const key of Object.keys(state.entrances)) {
      const [x, y] = key.split(",").map(Number);
      if (!covered(key) && !propOn(x, y)) list.push({ key, kind: "tunnel" });
    }
    return list;
  }

  /* Un gardien remarque une preuve : elle est rebouchee et l'alerte est donnee. */
  function patrol() {
    const state = env.state();
    for (const proof of evidence()) {
      const [x, y] = proof.key.split(",").map(Number);
      const spotted = env.npcs().some((npc) => {
        if (npc.kind !== "guard" || npc.ko) return false;
        const t = tileOf(npc);
        return Math.abs(t.x - x) + Math.abs(t.y - y) <= SIGHT && lineOfSight(env.solid(), t, { x, y });
      });
      if (!spotted) continue;
      if (proof.kind === "vent") delete state.openVents[proof.key];
      else if (proof.kind === "tunnel") delete state.entrances[proof.key];   // l'entree est rebouchee
      else delete state.broken[proof.key];
      env.raiseHeat(100);
      say(text("Caught", CAUGHT_FOR[proof.kind]));
      return;
    }
  }

  /* --- ronde nocturne ---------------------------------------------------- */

  function bedCheck() {
    const state = env.state();
    const routine = env.routine();
    if (routine.key !== 1) return;
    const elapsed = (Math.floor(state.minutes) - routine.start + 1440) % 1440;
    if (elapsed < BED_CHECK_AFTER) return;
    const night = state.minutes >= routine.start ? state.day : state.day - 1;
    if (state.flags.bedCheck === night) return;
    state.flags.bedCheck = night;
    if (env.inZone("YourCell") && !state.underground && !state.vents) return;
    if (state.dummy) return;
    env.raiseHeat(100);
    say(text("Caught", 3).split(",")[0]);
  }

  /* --- tireurs ----------------------------------------------------------- */

  function snipers(dt) {
    const state = env.state();
    if (state.stats.heat < 99 || state.underground || state.vents) { sniperTimer = 0; return; }
    const me = tileOf(state.player);
    /* Les tours dominent les murs : seule la portee compte. */
    const aiming = env.props().some((prop) => prop.name === "PRISON_SNIPER" &&
      Math.hypot(prop.x - me.x, prop.y - me.y) <= SNIPER_RANGE);
    if (!aiming) { sniperTimer = 0; return; }
    sniperTimer += dt;
    if (sniperTimer < 2) return;
    sniperTimer = 0;
    env.damage(12);
  }

  return {
    useHeld, coverAt, removeCover, takeDummy, camerasSee, patrol, bedCheck, snipers, evidence,
    cameraOn, cameras,
  };
}
