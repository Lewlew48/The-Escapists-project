/* Didacticiel : rejoue la frame « tutorial » de l'executable.

   Tout vient de l'exe (frame 11, groupes 282 a 659) et de data_<lang>.dat :
   - carte Data\Maps\tutorial.map avec tiles_tutorial.gif / ground_tutorial.gif ;
   - compteur popup_num : chaque etape affiche [Tut] strNum = popup_num + 2 et
     avance sur la condition relevee dans les evenements (ci-dessous) ;
   - Durden : detenu dont le lit est en (720,432), place en (776,472), vend
     l'objet 48 (savon) ; gardiens « TUT - Guard LEFT/RIGHT » en (656,512) et
     (832,512) ; trou de sortie deja creuse en (808,264) avec la pelle (objet 5)
     au sous-sol ; Cash 10, Fatigue 20 au depart ;
   - « Door - Outside » ne s'ouvre qu'avec la tenue de gardien (groupe 318),
     les portes de cellule restent fermees.
   Le bureau du joueur contient le tournevis (24) et la chaussette (74) que
   l'etape 2 exige (« InvString » contient _24_ et _74_). */

import { makeItem } from "./crafting.js";

const TILE = 16;

export const TUTORIAL = {
  cash: 10,
  fatigue: 20,
  desk: [24, 74],
  deskTarget: { x: 1024 / TILE, y: 608 / TILE },        // groupe 594
  durden: { x: 776, y: 478, bed: { x: 720 / TILE, y: 432 / TILE }, sells: 48 },
  guards: [{ x: 664, y: 526 }, { x: 840, y: 526 }],        // groupe 303
  exitHole: { x: 808 / TILE | 0, y: 264 / TILE | 0 },       // groupes 305 et 1096
  shovel: 5,
  outsideDoors: [{ x: 57, y: 32 }, { x: 57, y: 33 }],      // barreaux « Door - Outside »
  durdenCell: { x: 744, y: 440 },                           // groupe 604 (Dest Arrow)
  exitArrow: { x: 808, y: 254 },                            // groupe 641 (TutArrow)
};

const has = (state, id) => state.inv.some((slot) => slot && slot.id === id);

/* Etapes : popup_num -> condition pour passer a la suivante. */
const STEPS = {
  2: (s) => has(s, 24) && has(s, 74),
  3: (s, t) => t.deskInPlace(),
  4: (s, t) => Boolean(s.onDesk) && t.deskInPlace(),
  5: (s) => Boolean(s.flags.unscrewing),
  6: (s) => Boolean(s.flags.leftVents),
  7: (s) => has(s, 48),
  8: (s) => has(s, 103),
  9: (s) => Boolean(s.weapon && s.weapon.id === 103),
  10: (s, t) => t.guardDown(),
  11: (s) => has(s, 3),
  12: (s) => Boolean(s.outfit && s.outfit.id === 3),
  13: (s) => s.underground,
  14: (s) => Boolean(s.flags.digging),
  15: (s) => Boolean(s.flags.digging) && !s.underground,
};

export function makeTutorial(game) {
  const { text } = game;
  let shown = 0;
  let deskProp = null;

  function keysText(value) {
    return value.split("$up").join("Z / ↑").split("$left").join("Q / ←")
      .split("$down").join("S / ↓").split("$right").join("D / →")
      .split("$combat").join("Espace");
  }

  function tut(key) {
    return keysText(text("Tut", key));
  }

  function setup(state, props) {
    state.stats.money = TUTORIAL.cash;
    state.stats.fatigue = TUTORIAL.fatigue;
    state.minutes = 8 * 60;
    state.popup = 1;
    state.job = null;
    deskProp = props.find((prop) => prop.name === "FORCED_PRISONER_DESK");
    if (deskProp) state.containers[deskProp.uid] = TUTORIAL.desk.map(makeItem);
    const { x, y } = TUTORIAL.exitHole;
    state.entrances[x + "," + y] = 1;
    state.tunnels[x + "," + y] = 1;
    state.tunnels[x + "," + (y + 1)] = 1;
    // Groupe 306 : la pelle est posee au sous-sol juste au nord du trou (808,248).
    state.ground.push({ ...makeItem(TUTORIAL.shovel), x: x * TILE + 8, y: y * TILE + 2, under: true });
  }

  function npcs() {
    const guards = TUTORIAL.guards.map((spot) => ({
      kind: "guard", x: spot.x, y: spot.y, dir: "down", step: 0, body: "Guard", outfit: null,
      health: 100, ko: 0, hostile: 0, hit: 0, path: null, wait: Infinity, repath: 0, still: true,
      pockets: [makeItem(3)], offers: [], bubble: null,
    }));
    const durden = {
      kind: "inmate", name: "Durden", x: TUTORIAL.durden.x, y: TUTORIAL.durden.y, dir: "down", step: 0,
      body: "Inmate 3", outfit: "Outfit - Inmate", health: 100, ko: 0, hostile: 0, hit: 0, path: null,
      wait: Infinity, repath: 0, still: true, pockets: [], merchant: true,
      offers: [{ id: TUTORIAL.durden.sells, price: 5 }], bubble: null,
    };
    return [durden, ...guards];
  }

  const helpers = (state, npcList) => ({
    deskInPlace: () => Boolean(deskProp && !deskProp.carried &&
      deskProp.x === TUTORIAL.deskTarget.x && deskProp.y === TUTORIAL.deskTarget.y),
    guardDown: () => npcList.some((npc) => npc.kind === "guard" && npc.ko),
  });

  /* Appele a chaque image : fait avancer popup_num et met a jour l'encart. */
  function update(state, npcList) {
    if (state.popup === 1) {
      if (shown !== 1) {
        shown = 1;
        game.ui.choose(tut(2), tut(3), [{ label: "OK", run: () => { state.popup = 2; return true; } }]);
      }
      return;
    }
    const step = STEPS[state.popup];
    if (step && step(state, helpers(state, npcList))) state.popup += 1;
    if (state.popup === 5 && !state.onDesk && !state.flags.unscrewing) state.popup = 4;  // groupe 599
    if (shown === state.popup) return;
    shown = state.popup;
    if (state.popup >= 16) {
      hideTip();
      game.ui.choose(tut(1), tut(18), [{ label: text("Title_Play", 3) || "Retour", run: () => { location.href = "/"; } }]);
      game.finished = true;
      return;
    }
    showTip(tut(state.popup + 2));
  }

  function showTip(message) {
    const box = document.getElementById("tut");
    box.querySelector("p").textContent = message;
    box.hidden = false;
    box.classList.remove("flash");
    void box.offsetWidth;
    box.classList.add("flash");
  }

  function hideTip() {
    document.getElementById("tut").hidden = true;
  }

  /* Reperes du didacticiel dessines dans le monde (coordonnees carte). */
  function marks(state, npcList) {
    const p = state.popup;
    const out = { arrow: null, ghost: null, dest: null };
    if (p === 2 && deskProp) out.arrow = { x: deskProp.x * TILE + 8, y: deskProp.y * TILE };
    if (p === 3) {
      out.ghost = { x: TUTORIAL.deskTarget.x * TILE, y: TUTORIAL.deskTarget.y * TILE };
      if (!deskProp.carried) out.arrow = { x: deskProp.x * TILE + 8, y: deskProp.y * TILE };
    }
    if (p === 4 && deskProp) out.arrow = { x: deskProp.x * TILE + 8, y: deskProp.y * TILE };
    if (p === 5) out.arrow = { x: TUTORIAL.deskTarget.x * TILE + 8, y: (TUTORIAL.deskTarget.y - 1) * TILE };
    if (p === 6) out.dest = TUTORIAL.durdenCell;
    if (p === 7) out.arrow = { x: TUTORIAL.durden.x, y: TUTORIAL.durden.y - 20 };
    if (p === 10 || p === 11) {
      const guard = npcList.find((npc) => npc.kind === "guard" && (p === 11 ? npc.ko : !npc.ko));
      if (guard) out.arrow = { x: guard.x, y: guard.y - 20 };
    }
    if (p === 13) out.dest = TUTORIAL.exitArrow;
    return out;
  }

  return { setup, npcs, update, marks, hideTip };
}
