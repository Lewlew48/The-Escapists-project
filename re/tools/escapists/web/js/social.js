/* Relations avec les detenus et entretien des stats.

   * opinion (0 a 100) de chaque detenu envers le joueur : les cadeaux la
     montent (champ Gift de items_<lang>.dat, bouton [Profile] 2 « Donner »),
     les coups et les faveurs non rendues la font baisser, une faveur rendue la
     monte ; un detenu tres hostile finit par attaquer (FightFreq de la carte) ;
   * declin quotidien : force, vitesse et intelligence baissent chaque jour
     ou elles n'ont pas ete entrainees. */

export const OPINION_START = 50;
const GIFT_POINTS = 5;
const HOSTILE_BELOW = 20;
const DECAY = 2;

export function makeSocial(env) {
  const { item, text, say } = env;

  const clamp = (value) => Math.max(0, Math.min(100, value));

  function change(npc, amount) {
    if (npc.kind === "guard") return;
    npc.opinion = clamp((npc.opinion ?? OPINION_START) + amount);
  }

  function giftable() {
    return env.state().inv
      .map((slot, index) => ({ slot, index }))
      .filter(({ slot }) => slot && item(slot.id).gift);
  }

  /* Options du dialogue « Donner » : un bouton par objet offrable des poches. */
  function giftOptions(npc) {
    return giftable().map(({ slot, index }) => ({
      label: text("Profile", 2) + " : " + item(slot.id).name + " (+" + item(slot.id).gift * GIFT_POINTS + ")",
      run: () => {
        env.state().inv[index] = null;
        change(npc, item(slot.id).gift * GIFT_POINTS);
        npc.bubble = { text: "♥", until: performance.now() + 1500 };
      },
    }));
  }

  function label(npc) {
    return "Opinion " + Math.round(npc.opinion ?? OPINION_START) + "/100";
  }

  /* Detenus hostiles : de temps en temps ils cherchent la bagarre. */
  function tempers(npcs, dt, fightFreq) {
    const chance = (Number(fightFreq) || 2) * 0.004 * dt;
    for (const npc of npcs) {
      if (npc.kind === "guard" || npc.ko || npc.hostile > 0) continue;
      if ((npc.opinion ?? OPINION_START) >= HOSTILE_BELOW) continue;
      if (Math.random() < chance) {
        npc.hostile = 20;
        npc.bubble = { text: env.speak("Attacked") || "!", until: performance.now() + 2000 };
      }
    }
  }

  /* Changement de jour : les stats non entrainees la veille baissent. */
  function newDay(previousDay) {
    const state = env.state();
    state.trained = state.trained || {};
    for (const stat of ["strength", "speed", "intellect"]) {
      if (state.trained[stat] === previousDay) continue;
      state.stats[stat] = Math.max(0, state.stats[stat] - DECAY);
    }
  }

  function trained(stat) {
    const state = env.state();
    state.trained = state.trained || {};
    state.trained[stat] = state.day;
  }

  return { change, giftOptions, giftable, label, tempers, newDay, trained };
}
