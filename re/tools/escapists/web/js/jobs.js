/* Emplois : les dix postes du tableau des taches.

   Noms des postes : [Jobs], descriptions : [Job_Descrip], tableau :
   [Job Board] de data_<lang>.dat. Les cartes activent les postes dans leur
   section [Jobs] (« 1 » ou « 0 ») et posent les objets du poste (sources,
   machines, conteneurs de depot). Chaque poste suit un des trois schemas :

   * fabrication : prendre la matiere premiere a la source, la transformer
     (machine, ou objet utilise en main dans l'atelier) puis la deposer ;
   * livraison : porter un objet de la source au conteneur de depot ;
   * taches : nettoyer les taches (Janitor), desherber (Gardening), consulter
     le dossier du bureau de tri (Mailman). */

export const QUOTA = 10;
export const PAY = 5;

export const JOBS = {
  Janitor: { label: 1, zone: "Janitor", door: "DOOR_JANITOR", task: "spill", tool: [35, 37, 80], action: 9 },
  Gardening: { label: 2, zone: "Gardening", door: "DOOR_GARDENING", task: "weed", action: 8 },
  Tailor: { label: 3, zone: "Tailorshop", door: "DOOR_TAILORSHOP", source: "JOB_FABRIC_CHEST", raw: [137],
    product: 4, sinks: ["JOB_CLOTHING_STORAGE"] },
  Laundry: { label: 4, zone: "Laundry", door: "DOOR_LAUNDRY", source: "JOB_DIRTY_LAUNDRY", raw: [64],
    machine: "WASHING_MACHINE", product: 4, sinks: ["JOB_CLEAN_LAUNDRY"] },
  Woodshop: { label: 5, zone: "Woodshop", door: "DOOR_WOODSHOP", source: "JOB_RAW_WOOD", raw: [12],
    product: 75, sinks: ["JOB_PREPARED_WOOD"] },
  Metalshop: { label: 6, zone: "Metalshop", door: "DOOR_METALSHOP", source: "JOB_RAW_METAL", raw: [76],
    machine: "JOB_METAL_TOOLS", product: 77, sinks: ["JOB_PREPARED_METAL"] },
  Deliveries: { label: 7, zone: "Deliveries", door: "DOOR_DELIVERIES", source: "JOB_DELIVERIES_TRUCK",
    raw: [138, 139, 140], sinks: ["JOB_DELIVERIES_RED_BOX", "JOB_DELIVERIES_BLUE_BOX"] },
  Library: { label: 8, zone: "Library", door: "DOOR_LIBRARIAN", source: "JOB_BOOK_CHEST", raw: [50],
    sinks: ["TRAINING_BOOKSHELF"] },
  Mailman: { label: 9, zone: "Deliveries", door: "DOOR_MAILROOM", task: "file", file: "JOB_MAILROOM_FILE", action: 7 },
  Kitchen: { label: 10, zone: "Kitchen", door: "DOOR_KITCHEN", source: "FREEZER", raw: [65],
    machine: "OVEN", product: 66, sinks: ["SERVING_TABLE"] },
};

/* Sources en libre acces (on peut s'y servir hors service, au risque d'etre vu). */
export const STOCK = {
  JOB_DIRTY_LAUNDRY: 64, JOB_RAW_METAL: 76, JOB_RAW_WOOD: 12, JOB_FABRIC_CHEST: 137,
  JOB_BOOK_CHEST: 50, JOB_DELIVERIES_TRUCK: 138,
};

/* Zones ou apparaissent les taches de l'agent d'entretien. */
const SPILL_ZONES = /^(Canteen|Showers|Gym|Rollcall|Safe\d*|Cells\d*)$/;

/* env : acces au moteur de main.js (etat courant, monde, textes, utilitaires). */
export function makeJobs(env) {
  const { item, text, say, give, makeItem } = env;

  const job = () => (env.state().job ? JOBS[env.state().job] : null);
  const working = () => Boolean(job()) && env.isWork();

  function available(world) {
    return Object.keys(JOBS).filter((name) => world.jobs && world.jobs[name] === "1");
  }

  function done(actionKey) {
    const state = env.state();
    state.jobCount += 1;
    state.stats.money += PAY;
    state.stats.fatigue = Math.min(100, state.stats.fatigue + 3);
    say((actionKey ? text("Action", actionKey) + " " : "") + text("Misc", 12) + " " +
      state.jobCount + "/" + QUOTA + " · +$" + PAY);
  }

  const findHeld = (ids) => env.state().inv.findIndex((slot) => slot && ids.includes(slot.id));

  /* Debut du service : taches au sol pour l'entretien et le jardinage. */
  function startShift(world, randomTile) {
    const state = env.state();
    state.tasks = [];
    const current = job();
    if (!current || !current.task || current.task === "file") return;
    const zones = current.task === "weed"
      ? ["Gardening"]
      : Object.keys(world.zones).filter((name) => SPILL_ZONES.test(name) && world.zones[name]);
    if (!zones.length) return;
    for (let n = 0, tries = 0; n < QUOTA && tries < QUOTA * 10; tries += 1) {
      const tile = randomTile(world.zones[zones[tries % zones.length]]);
      if (!tile || state.tasks.some((task) => task.x === tile.x && task.y === tile.y)) continue;
      state.tasks.push({ kind: current.task, x: tile.x, y: tile.y });
      n += 1;
    }
  }

  function endShift() {
    env.state().tasks = [];
  }

  /* Interagir avec un objet du poste. Rend true si l'objet a ete traite. */
  function useProp(prop) {
    const state = env.state();
    const current = job();
    const onDuty = working();

    if (onDuty && current.task === "file" && prop.name === current.file) {
      if (env.tired()) return true;
      env.cooldown(1);
      done(current.action);
      return true;
    }
    if (onDuty && current.source === prop.name && !STOCK[prop.name]) {
      const id = current.raw[0];
      if (!give(state.inv, id)) say(text("Misc", 7));
      else say(item(id).name);
      return true;
    }
    if (STOCK[prop.name]) {
      const id = prop.name === "JOB_DELIVERIES_TRUCK" ? env.pick([138, 139, 140]) : STOCK[prop.name];
      if (!give(state.inv, id)) say(text("Misc", 7));
      else {
        if (!(onDuty && current.source === prop.name)) env.suspicious(20);
        say(item(id).name);
      }
      return true;
    }
    if (!onDuty) return false;
    if (current.machine === prop.name) {
      const index = findHeld(current.raw);
      if (index < 0) { say(text("Misc", 5)); return true; }
      if (env.tired()) return true;
      state.inv[index] = makeItem(current.product);
      state.stats.fatigue = Math.min(100, state.stats.fatigue + 4);
      env.cooldown(0.8);
      say(item(current.product).name);
      return true;
    }
    if (current.sinks && current.sinks.includes(prop.name)) {
      const wanted = current.product ? [current.product] : current.raw;
      const index = findHeld(wanted);
      if (index < 0) return false;          // le conteneur garde son usage normal
      state.inv[index] = null;
      done();
      return true;
    }
    return false;
  }

  /* Utiliser l'objet en main dans l'atelier (couture, menuiserie). */
  function useHeld(index) {
    const current = job();
    const state = env.state();
    const slot = state.inv[index];
    if (!working() || current.machine || !current.product || !slot || !current.raw.includes(slot.id)) return false;
    if (!env.inZone(current.zone)) return false;
    if (env.tired()) return true;
    state.inv[index] = makeItem(current.product);
    state.stats.fatigue = Math.min(100, state.stats.fatigue + 4);
    env.cooldown(0.8);
    say(item(current.product).name);
    return true;
  }

  /* Tache au sol (tache a nettoyer, mauvaise herbe). */
  function doTask(task) {
    const state = env.state();
    const current = job();
    if (!working() || !current.task || task.kind !== current.task) { say(text("Misc", 5)); return; }
    if (current.tool && findHeld(current.tool) < 0) { say(text("Misc", 5)); return; }
    if (env.tired()) return;
    state.tasks.splice(state.tasks.indexOf(task), 1);
    env.cooldown(0.8);
    done(current.action);
  }

  function taskLabel(task) {
    return text("Action", task.kind === "weed" ? 8 : 9).replace("...", "");
  }

  return { available, startShift, endShift, useProp, useHeld, doTask, taskLabel, job, working };
}
