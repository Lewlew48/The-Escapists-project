/* Combat, reconstruit des groupes « Conflict » de la frame game de l'exe
   (groupes 1455 a 1645, voir re/docs/09-combat.md) :

   * mode combat (touche $combat = Espace) : on cible un personnage, l'attaque
     part toute seule des qu'il est a portee (TargDist <= 20) ; la cible est
     perdue si elle tombe, sort de la vue ou s'eloigne au-dela de 100 px ;
   * degats = 1 + force/20 + Weapon de l'arme - (Outfit de la tenue cible - 1) ;
     delai entre deux coups = 55 - force/3 images ; fatigue +2 par coup ;
   * points de vie max = force / 2 ; le joueur en regagne 1 toutes les 3 s ;
   * frapper un detenu : opinion -15, il riposte ; frapper un gardien :
     attention +25 ; un gardien temoin : attention +15 x NPClvl ;
   * a 0 PV un personnage est assomme 800 images puis se releve avec ses PV ;
     un gardien qui se releve apres avoir ete mis KO par le joueur met
     l'attention a 100 ;
   * bagarres entre detenus (« trigger fights ») : un compteur monte de 3 par
     image ; a 4000, toutes les 3 s, un detenu libre s'en prend a un autre
     detenu qu'il voit ; les gardiens qui voient la bagarre interviennent ;
   * objets « KO immediat » (105, 235, 241) : utilises au contact, la cible
     tombe d'un coup (« Insta KO items »). */

const FPS = 60;
export const REACH = 20;
export const SIGHT = 100;
const KO_FRAMES = 800;
const FIGHT_EVERY = 4000;
const INSTA_KO = [105, 235, 241];

/* Distance octogonale de l'exe (0.941246 * max + 0.41 * min). */
export function reach(a, b) {
  const dx = Math.abs(a.x - b.x);
  const dy = Math.abs(a.y - b.y);
  return 0.941246 * Math.max(dx, dy) + 0.41 * Math.min(dx, dy);
}

export const maxHp = (strength) => Math.max(1, Math.floor(strength / 2));
export const swingDelay = (strength) => Math.max(10, 55 - Math.floor(strength / 3)) / FPS;
export function damage(strength, weapon, defence) {
  return Math.max(0, 1 + Math.floor(strength / 20) + (weapon || 0) - ((defence || 1) - 1));
}

export function makeCombat(env) {
  const { item, text, speak, say } = env;
  const floats = [];
  let fightClock = 0;
  let fightTry = 0;

  const level = () => Math.max(1, Number(env.level()) || 1);
  const playerMax = () => maxHp(env.state().stats.strength);

  /* Statistiques d'un PNJ (groupe 551/552 « set_stats ») : force et vitesse
     = Random(25) + 25 x NPClvl, PV = force / 2. */
  function prime(npc) {
    if (npc.strength === undefined) npc.strength = Math.floor(Math.random() * 25) + 25 * level();
    npc.maxHp = maxHp(npc.strength);
    npc.health = Math.min(npc.health ?? npc.maxHp, npc.maxHp);
    npc.swing = 0;
    npc.foe = null;
  }

  /* Valeur Outfit de la tenue des PNJ : 2 pour les gardiens, 1 pour les detenus. */
  const npcDefence = (npc) => item(npc.kind === "guard" ? 3 : 4).outfit || 1;
  const visible = (a, b) => env.lineOfSight(env.solid(), env.tileOf(a), env.tileOf(b));
  const awake = (npc) => npc && !npc.ko && npc.health > 0;

  function popup(at, amount, colour) {
    floats.push({ x: at.x, y: at.y - 20, text: "-" + amount, colour, born: performance.now() });
  }

  /* --- cibles du joueur ---------------------------------------------------- */

  function candidates() {
    const state = env.state();
    const p = state.player;
    if (state.underground || state.vents) return [];
    return env.npcs()
      .filter((npc) => awake(npc) && reach(npc, p) <= SIGHT && visible(npc, p))
      .sort((a, b) => reach(a, p) - reach(b, p));
  }

  function target() {
    const state = env.state();
    const npc = state.target === null || state.target === undefined ? null : env.npcs()[state.target];
    return awake(npc) ? npc : null;
  }

  function aim(npc) {
    env.state().target = npc ? env.npcs().indexOf(npc) : null;
  }

  function toggle() {
    const state = env.state();
    if (state.underground || state.vents) return;
    state.combat = !state.combat;
    if (!state.combat) {
      aim(null);
      say(text("Help", "4_title") + " : off");
      return;
    }
    aim(candidates()[0] || null);
    say(text("Help", "4_title") + (target() ? " → " + label(target()) : ""));
  }

  /* Tab : cible suivante, de la plus proche a la plus lointaine. */
  function cycle() {
    const state = env.state();
    if (!state.combat) return;
    const list = candidates();
    if (!list.length) return aim(null);
    const at = list.indexOf(target());
    aim(list[(at + 1) % list.length]);
  }

  function label(npc) {
    return npc.name || (npc.kind === "guard" ? "Gardien" : "Détenu");
  }

  /* --- coups --------------------------------------------------------------- */

  function knockOut(npc, byPlayer) {
    npc.health = 0;
    npc.ko = env.isTutorial() ? Infinity : KO_FRAMES / FPS;
    npc.hostile = 0;
    npc.foe = null;
    npc.path = null;
    npc.koByPlayer = Boolean(byPlayer);
    if (env.state().target === env.npcs().indexOf(npc)) aim(null);
  }

  function hurtNpc(npc, amount, attacker) {
    npc.health -= amount;
    npc.punched = performance.now();
    popup(npc, amount, "#ffd34d");
    if (npc.health <= 0) knockOut(npc, attacker === "player");
  }

  function playerStrike(npc) {
    const state = env.state();
    const s = state.stats;
    state.swing = swingDelay(s.strength);
    if (env.tired()) return;
    const held = state.weapon ? null : state.inv[state.selected];
    const weapon = state.weapon ? item(state.weapon.id).weapon : held && item(held.id).weapon;
    const amount = damage(s.strength, weapon, npcDefence(npc));
    s.fatigue = Math.min(100, s.fatigue + 2);
    state.punched = performance.now();
    if (state.weapon) {
      state.weapon.dur -= item(state.weapon.id).decay || 0;
      if (state.weapon.dur <= 0) state.weapon = null;
    } else if (weapon) {
      env.wear(state.selected);
    }
    if (npc.kind === "guard") {
      env.raiseHeat(25, speak("Guards_Halt"));
    } else {
      env.social().change(npc, -15);
    }
    npc.bubble = { text: speak("Attacked"), until: performance.now() + 2000 };
    npc.hostile = Math.max(npc.hostile, 30);
    npc.foe = null;
    if (env.guardsSee()) env.raiseHeat(15 * level(), speak("Guards_Halt"));
    hurtNpc(npc, amount, "player");
  }

  function npcStrike(npc, victim) {
    npc.swing = swingDelay(npc.strength);
    npc.punched = performance.now();
    if (victim === "player") {
      const state = env.state();
      if (state.underground || state.vents) return;
      const outfit = state.outfit ? item(state.outfit.id).outfit : 0;
      const amount = damage(npc.strength, 0, outfit || 1);
      if (!amount) return;
      state.stats.health -= (amount / playerMax()) * 100;
      popup(state.player, amount, "#ff5a4d");
      if (state.stats.health <= 0) env.knockedOut();
      return;
    }
    const amount = damage(npc.strength, 0, npcDefence(victim));
    if (!victim.foe && !victim.hostile && victim.kind !== "guard") {
      victim.foe = npc;
      victim.bubble = { text: speak("Attacked"), until: performance.now() + 2000 };
    }
    hurtNpc(victim, amount, npc);
    if (!awake(victim)) npc.foe = null;
  }

  /* Objet « KO immediat » utilise sur le personnage au contact. */
  function useHeld(index) {
    const state = env.state();
    const slot = state.inv[index];
    if (!slot || !INSTA_KO.includes(slot.id)) return false;
    const npc = candidates().find((other) => reach(other, state.player) <= REACH);
    if (!npc) return false;
    state.inv[index] = null;
    state.swing = 30 / FPS;
    npc.bubble = { text: speak("Attacked"), until: performance.now() + 2000 };
    if (npc.kind === "guard" || env.guardsSee()) env.raiseHeat(npc.kind === "guard" ? 25 : 15 * level());
    hurtNpc(npc, npc.health, "player");
    return true;
  }

  /* --- bagarres entre detenus --------------------------------------------- */

  function triggerFights(dt) {
    fightClock = Math.min(FIGHT_EVERY, fightClock + 3 * FPS * dt);
    if (fightClock < FIGHT_EVERY) return;
    fightTry -= dt;
    if (fightTry > 0) return;
    fightTry = 3;
    const inmates = env.npcs().filter((npc) => npc.kind !== "guard" && awake(npc) && !npc.foe && !npc.hostile);
    const npc = inmates[Math.floor(Math.random() * inmates.length)];
    if (!npc) return;
    const other = inmates.find((o) => o !== npc && reach(o, npc) <= SIGHT && visible(o, npc));
    if (!other) return;
    npc.foe = other;
    npc.bubble = { text: speak("Attack!") || speak("Attacked"), until: performance.now() + 2000 };
    fightClock = 0;
  }

  /* Gardiens temoins d'une bagarre : ils s'en prennent a l'agresseur. */
  function police() {
    const npcs = env.npcs();
    for (const guard of npcs) {
      if (guard.kind !== "guard" || !awake(guard) || guard.foe || guard.hostile) continue;
      const culprit = npcs.find((npc) => npc.foe && awake(npc) && npc.kind !== "guard" &&
        reach(npc, guard) <= 7 * 16 && visible(npc, guard));
      if (culprit) {
        guard.foe = culprit;
        guard.bubble = { text: speak("Guards_Halt"), until: performance.now() + 2000 };
      }
    }
  }

  /* --- boucle -------------------------------------------------------------- */

  function update(dt) {
    const state = env.state();
    const s = state.stats;
    state.swing = Math.max(0, (state.swing || 0) - dt);
    if (s.health > 0 && s.health < 100) s.health = Math.min(100, s.health + (100 / playerMax()) * dt / 3);

    for (const npc of env.npcs()) {
      if (npc.maxHp === undefined) prime(npc);
      if (npc.ko > 0) {
        npc.ko -= dt;
        if (npc.ko <= 0) {
          npc.ko = 0;
          npc.health = npc.maxHp;
          if (npc.kind === "guard" && npc.koByPlayer) env.raiseHeat(100, speak("Guards_Heat"));
          npc.koByPlayer = false;
        }
        continue;
      }
      npc.swing = Math.max(0, npc.swing - dt);
      if (npc.foe && (!awake(npc.foe) || reach(npc, npc.foe) > SIGHT * 2)) npc.foe = null;
    }

    if (!env.isTutorial()) {
      triggerFights(dt);
      police();
    }

    if (state.combat) {
      const npc = target();
      if (!npc) {
        aim(null);
      } else if (reach(npc, state.player) > SIGHT || !visible(npc, state.player)) {
        aim(null);
      } else if (reach(npc, state.player) <= REACH && state.swing <= 0) {
        playerStrike(npc);
      }
    }
  }

  /* Appele par updateNpc quand le PNJ est au contact de sa cible. */
  function engage(npc, victim) {
    if (npc.swing > 0 || !awake(npc)) return;
    const at = victim === "player" ? env.state().player : victim;
    if (reach(npc, at) <= REACH) npcStrike(npc, victim);
  }

  /* --- affichage (coordonnees du monde) ----------------------------------- */

  function draw(ctx) {
    const state = env.state();
    const now = performance.now();
    const npc = state.combat ? target() : null;
    if (npc) {
      const blink = Math.floor(now / 250) % 2 ? "#ff3b30" : "#ffb199";
      ctx.strokeStyle = blink;
      ctx.lineWidth = 1;
      const x = Math.round(npc.x) - 9;
      const y = Math.round(npc.y) - 20;
      for (const [cx, cy, sx, sy] of [[x, y, 1, 1], [x + 18, y, -1, 1], [x, y + 22, 1, -1], [x + 18, y + 22, -1, -1]]) {
        ctx.beginPath();
        ctx.moveTo(cx + 4 * sx, cy);
        ctx.lineTo(cx, cy);
        ctx.lineTo(cx, cy + 4 * sy);
        ctx.stroke();
      }
    }
    for (const who of env.npcs()) {
      if (who.ko || who.maxHp === undefined || (who !== npc && who.health >= who.maxHp)) continue;
      const w = 16;
      const x = Math.round(who.x) - w / 2;
      const y = Math.round(who.y) - 24;
      ctx.fillStyle = "rgba(0,0,0,.7)";
      ctx.fillRect(x - 1, y - 1, w + 2, 4);
      ctx.fillStyle = who.health / who.maxHp > 0.35 ? "#5fd35f" : "#ff5a4d";
      ctx.fillRect(x, y, Math.max(0, (w * who.health) / who.maxHp), 2);
    }
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.font = "bold 8px system-ui, sans-serif";
    for (let i = floats.length - 1; i >= 0; i -= 1) {
      const f = floats[i];
      const age = (now - f.born) / 900;
      if (age >= 1) {
        floats.splice(i, 1);
        continue;
      }
      ctx.globalAlpha = 1 - age;
      ctx.fillStyle = "#000";
      ctx.fillText(f.text, f.x + 0.5, f.y - age * 12 + 0.5);
      ctx.fillStyle = f.colour;
      ctx.fillText(f.text, f.x, f.y - age * 12);
      ctx.globalAlpha = 1;
    }
  }

  function status() {
    const state = env.state();
    if (!state.combat) return "";
    const npc = target();
    return "✊ " + text("Help", "4_title") + (npc ? " → " + label(npc) + " (Tab)" : " (Tab : cibler)");
  }

  /* Animation du moment : 6 = coup, 8 = assomme (animations des sprites). */
  function pose(who) {
    if (who.ko) return 8;
    return who.punched && performance.now() - who.punched < 180 ? 6 : 0;
  }

  return { prime, toggle, cycle, update, engage, useHeld, draw, status, pose, target, knockOut, candidates };
}
