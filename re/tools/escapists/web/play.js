/* Mode jeu : on marche dans la prison decompilee.

   Tout vient des fichiers du jeu : la carte rendue (murs, sols, mobilier), les
   objets places (portes, lits, tables, gaines), les zones nommees et les
   waypoints qui servent de points de depart aux PNJ. La grille de collision est
   calculee cote serveur a partir de la luminance des tuiles. */

const TILE = 16;
const ZOOM = 2;
const MINUTES_PER_SECOND = 1;
const SPEED = 78;

const canvas = document.getElementById("game");
const ctx = canvas.getContext("2d");
const $ = (id) => document.getElementById(id);

const mapName = (new URLSearchParams(location.search).get("map") || "tutorial").toLowerCase();

const keys = new Set();
const clock = { day: 1, minutes: 7 * 60 };
const stats = { energy: 100, hunger: 100, hygiene: 100 };
const player = { x: 0, y: 0, dir: "down", step: 0 };

let world = null;
let solid = [];
let props = [];
let npcs = [];
let mapImage = null;
let ready = false;
let toastUntil = 0;
let previous = 0;

const LABELS = {
  DOOR_GENERAL: "porte", DOOR_GENERAL_OUTSIDE: "portail",
  DOOR_RED_KEY: "porte à clé rouge", DOOR_ORANGE_KEY: "porte à clé orange",
  DOOR_KITCHEN: "porte de la cuisine", DOOR_LAUNDRY: "porte de la buanderie",
  DOOR_MAILROOM: "porte du courrier", DOOR_METALSHOP: "porte de l'atelier",
  DOOR_JANITOR: "porte du local ménage", DOOR_PRISON_ENTRANCE: "entrée de la prison",
  BED: "lit", FORCED_PRISONER_BED: "lit", GUARD_BED: "lit des gardiens",
  SOLITARY_BED: "lit du mitard", MEDICAL_BED: "lit médical",
  DINING_TABLE: "table de cantine", SERVING_TABLE: "table de service",
  CUTLERY_TABLE: "table des couverts", SHOWER: "douche", TOILET: "toilettes",
  CABLE_TV: "télévision", PRISONER_STASH: "cache du détenu", VENT: "gaine",
  VENT_SLATS: "grille de gaine", PAYPHONE: "téléphone",
  JOB_SELECTION: "bureau des affectations", CABINET: "placard",
  TRAINING_WEIGHT: "haltères", TRAINING_TREADMILL: "tapis de course",
  TRAINING_INTERNET: "poste informatique", LADDER_UP: "échelle",
  LADDER_DOWN: "échelle", OVEN: "four", FREEZER: "congélateur",
};

const BEDS = new Set(["BED", "FORCED_PRISONER_BED", "GUARD_BED", "SOLITARY_BED",
  "MEDICAL_BED"]);
const TABLES = new Set(["DINING_TABLE", "SERVING_TABLE", "CUTLERY_TABLE"]);
const TRAINING = new Set(["TRAINING_WEIGHT", "TRAINING_TREADMILL", "TRAINING_INTERNET"]);

function label(name) {
  const text = LABELS[name] ||
    name.replace(/([a-z0-9])([A-Z])/g, "$1 $2").replace(/_/g, " ").toLowerCase();
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function say(text) {
  $("toast").textContent = text;
  $("toast").classList.add("on");
  toastUntil = performance.now() + 2400;
}

function clamp(value, low, high) {
  return Math.min(high, Math.max(low, value));
}

/* --- monde -------------------------------------------------------------- */

async function boot() {
  const response = await fetch("/api/world?name=" + encodeURIComponent(mapName));
  if (!response.ok) {
    $("prison").textContent = "carte introuvable";
    return;
  }
  world = await response.json();
  solid = world.solid.map((row) => row.split("").map(Number));
  for (const object of world.objects) {
    const prop = { x: object.x, y: object.y, name: object.name, open: false };
    if (object.name.startsWith("DOOR_")) {
      prop.door = true;
      prop.wasSolid = solid[object.y] && solid[object.y][object.x] ? 1 : 0;
    }
    props.push(prop);
  }
  npcs = world.npcs.map((npc) => ({
    kind: npc.kind, x: npc.x, y: npc.y, goal: null, wait: Math.random() * 2,
  }));
  player.x = world.spawn.x;
  player.y = world.spawn.y;
  $("prison").textContent = world.info.MapName || mapName;
  mapImage = new Image();
  mapImage.onload = () => {
    ready = true;
    requestAnimationFrame(loop);
  };
  mapImage.src = world.map_png;
}

/* --- collision ---------------------------------------------------------- */

function tileAt(px, py) {
  const tx = Math.floor(px / TILE);
  const ty = Math.floor(py / TILE);
  if (ty < 0 || ty >= solid.length || tx < 0 || tx >= solid[0].length) return 1;
  return solid[ty][tx];
}

function blocked(x, y) {
  return tileAt(x - 5, y - 6) || tileAt(x + 5, y - 6) ||
    tileAt(x - 5, y - 1) || tileAt(x + 5, y - 1);
}

/* --- interactions ------------------------------------------------------- */

function nearest() {
  let best = null;
  let bestDist = 26;
  const px = player.x;
  const py = player.y - 8;
  for (const prop of props) {
    const dx = prop.x * TILE + TILE / 2 - px;
    const dy = prop.y * TILE + TILE / 2 - py;
    const dist = Math.hypot(dx, dy);
    if (dist < bestDist) {
      bestDist = dist;
      best = prop;
    }
  }
  return best;
}

function verb(prop) {
  if (prop.door) return prop.open ? "fermer la porte" : "ouvrir la porte";
  if (BEDS.has(prop.name)) return "dormir";
  if (TABLES.has(prop.name)) return "manger";
  if (prop.name === "SHOWER") return "se doucher";
  if (prop.name === "CABLE_TV") return "regarder la télé";
  if (prop.name === "PRISONER_STASH") return "fouiller la cache";
  if (prop.name === "PAYPHONE") return "appeler";
  if (TRAINING.has(prop.name)) return "s'entraîner";
  return "examiner";
}

function toggleDoor(door) {
  if (door.open) {
    if (Math.floor(player.x / TILE) === door.x && Math.floor(player.y / TILE) === door.y) {
      say("Vous êtes dans l'embrasure.");
      return;
    }
    door.open = false;
    solid[door.y][door.x] = door.wasSolid;
    say("Porte fermée.");
  } else {
    door.open = true;
    solid[door.y][door.x] = 0;
    say("Porte ouverte.");
  }
}

function sleep() {
  if (stats.energy > 95) {
    say("Vous n'avez pas sommeil.");
    return;
  }
  clock.day += 1;
  clock.minutes = 7 * 60;
  stats.energy = 100;
  say("Vous dormez jusqu'au lendemain 07:00.");
}

function interact() {
  const prop = nearest();
  if (!prop) return;
  if (prop.door) {
    toggleDoor(prop);
    return;
  }
  if (BEDS.has(prop.name)) {
    sleep();
  } else if (TABLES.has(prop.name)) {
    if (stats.hunger > 90) {
      say("Vous n'avez pas faim.");
      return;
    }
    stats.hunger = 100;
    clock.minutes += 30;
    say("Repas pris à la cantine.");
  } else if (prop.name === "SHOWER") {
    stats.hygiene = 100;
    clock.minutes += 10;
    say("Douche prise.");
  } else if (prop.name === "CABLE_TV") {
    stats.energy = Math.min(100, stats.energy + 4);
    clock.minutes += 15;
    say("Quinze minutes devant la télé.");
  } else if (TRAINING.has(prop.name)) {
    stats.energy = Math.max(0, stats.energy - 6);
    clock.minutes += 30;
    say("Séance d'entraînement terminée.");
  } else if (prop.name === "PRISONER_STASH") {
    say("La cache est vide pour l'instant.");
  } else if (prop.name === "VENT" || prop.name === "VENT_SLATS") {
    say("La gaine est trop étroite sans outil.");
  } else if (prop.name === "PAYPHONE") {
    say("Le téléphone avale les pièces.");
  } else if (prop.name === "JOB_SELECTION") {
    say("Le bureau des affectations est fermé.");
  } else {
    say("Vous examinez : " + label(prop.name) + ".");
  }
}

/* --- boucle ------------------------------------------------------------- */

function axis(positive, negative) {
  return (keys.has(positive) ? 1 : 0) - (keys.has(negative) ? 1 : 0);
}

function update(dt) {
  const dx = axis("ArrowRight", "ArrowLeft") + axis("KeyD", "KeyA");
  const dy = axis("ArrowDown", "ArrowUp") + axis("KeyS", "KeyW");
  if (dx || dy) {
    const length = Math.hypot(dx, dy);
    const step = SPEED * (stats.energy <= 0 ? 0.55 : 1) * dt;
    const moveX = (dx / length) * step;
    const moveY = (dy / length) * step;
    if (!blocked(player.x + moveX, player.y)) player.x += moveX;
    if (!blocked(player.x, player.y + moveY)) player.y += moveY;
    player.step += dt * 9;
  }

  clock.minutes += dt * MINUTES_PER_SECOND;
  while (clock.minutes >= 1440) {
    clock.minutes -= 1440;
    clock.day += 1;
  }

  stats.energy = clamp(stats.energy - dt * 0.12, 0, 100);
  stats.hunger = clamp(stats.hunger - dt * 0.08, 0, 100);
  stats.hygiene = clamp(stats.hygiene - dt * 0.05, 0, 100);

  for (const npc of npcs) wander(npc, dt);

  if (toastUntil && performance.now() > toastUntil) {
    $("toast").classList.remove("on");
    toastUntil = 0;
  }
}

function pickGoal(npc) {
  const originX = Math.round(npc.x / TILE);
  const originY = Math.round(npc.y / TILE);
  for (let tries = 0; tries < 24; tries += 1) {
    const x = originX + Math.floor(Math.random() * 13) - 6;
    const y = originY + Math.floor(Math.random() * 13) - 6;
    if (y >= 0 && y < solid.length && x >= 0 && x < solid[0].length && !solid[y][x]) {
      return { x: x * TILE + TILE / 2, y: y * TILE + TILE - 2 };
    }
  }
  return null;
}

function wander(npc, dt) {
  if (npc.wait > 0) {
    npc.wait -= dt;
    return;
  }
  if (!npc.goal) {
    npc.goal = pickGoal(npc);
    if (!npc.goal) {
      npc.wait = 1;
      return;
    }
  }
  const dx = npc.goal.x - npc.x;
  const dy = npc.goal.y - npc.y;
  const dist = Math.hypot(dx, dy);
  if (dist < 2) {
    npc.goal = null;
    npc.wait = 0.8 + Math.random() * 2.6;
    return;
  }
  const step = Math.min(dist, 30 * dt);
  const moveX = (dx / dist) * step;
  const moveY = (dy / dist) * step;
  let moved = false;
  if (!blocked(npc.x + moveX, npc.y)) {
    npc.x += moveX;
    moved = true;
  }
  if (!blocked(npc.x, npc.y + moveY)) {
    npc.y += moveY;
    moved = true;
  }
  if (!moved) {
    npc.goal = null;
    npc.wait = 0.6;
  }
}

/* --- rendu -------------------------------------------------------------- */

function resize() {
  const ratio = window.devicePixelRatio || 1;
  canvas.width = Math.floor(window.innerWidth * ratio);
  canvas.height = Math.floor(window.innerHeight * ratio);
}

function drawPerson(x, y, body, skin, walking) {
  const bob = walking ? Math.sin(walking) * 0.6 : 0;
  ctx.fillStyle = "rgba(0,0,0,.35)";
  ctx.fillRect(x - 5, y - 1, 10, 3);
  ctx.fillStyle = body;
  ctx.fillRect(x - 5, y - 15 + bob, 10, 12);
  ctx.fillStyle = skin;
  ctx.fillRect(x - 4, y - 21 + bob, 8, 7);
  ctx.fillStyle = "#12161a";
  ctx.fillRect(x - 3, y - 19 + bob, 2, 2);
  ctx.fillRect(x + 2, y - 19 + bob, 2, 2);
}

function drawDoor(door) {
  const x = door.x * TILE;
  const y = door.y * TILE;
  if (door.open) {
    ctx.fillStyle = "rgba(0,0,0,.3)";
    ctx.fillRect(x + 2, y + 13, TILE - 4, 3);
    return;
  }
  ctx.fillStyle = "#4a2a12";
  ctx.fillRect(x + 2, y + 2, TILE - 4, TILE - 4);
  ctx.fillStyle = "#a3712f";
  ctx.fillRect(x + 4, y + 4, TILE - 8, TILE - 8);
  ctx.fillStyle = "#f0c060";
  ctx.fillRect(x + TILE - 6, y + TILE / 2 - 1, 2, 2);
}

function draw() {
  const ratio = window.devicePixelRatio || 1;
  const viewW = canvas.width / (ratio * ZOOM);
  const viewH = canvas.height / (ratio * ZOOM);
  const mapW = world.size.width * TILE;
  const mapH = world.size.height * TILE;
  const camX = clamp(player.x - viewW / 2, 0, Math.max(0, mapW - viewW));
  const camY = clamp(player.y - viewH / 2, 0, Math.max(0, mapH - viewH));

  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.fillStyle = "#0b1014";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.setTransform(ratio * ZOOM, 0, 0, ratio * ZOOM,
    -camX * ratio * ZOOM, -camY * ratio * ZOOM);
  ctx.imageSmoothingEnabled = false;
  ctx.drawImage(mapImage, 0, 0);

  for (const prop of props) if (prop.door) drawDoor(prop);
  for (const npc of npcs) {
    drawPerson(npc.x, npc.y, npc.kind === "guard" ? "#2f6fd0" : "#c9721f",
      "#e8b78f", 0);
  }
  drawPerson(player.x, player.y, "#e8a13a", "#f2c49b", player.step);
}

/* --- interface ---------------------------------------------------------- */

function hhmm(minutes) {
  const total = Math.floor(minutes) % 1440;
  return String(Math.floor(total / 60)).padStart(2, "0") + ":" +
    String(total % 60).padStart(2, "0");
}

function currentZone() {
  for (const [name, rect] of Object.entries(world.zones || {})) {
    if (!rect) continue;
    if (player.x >= rect[0] && player.x <= rect[2] &&
        player.y >= rect[1] && player.y <= rect[3]) {
      return label(name);
    }
  }
  return "—";
}

function activity(minutes) {
  if (minutes < 7 * 60) return "Extinction des feux";
  if (minutes < 8 * 60) return "Réveil et petit-déjeuner";
  if (minutes < 9 * 60) return "Rassemblement (roll call)";
  if (minutes < 12 * 60) return "Travail au poste assigné";
  if (minutes < 13 * 60) return "Repas de midi";
  if (minutes < 17 * 60) return "Temps libre : cour, sport, douches";
  if (minutes < 18 * 60) return "Repas du soir";
  if (minutes < 20 * 60) return "Temps libre";
  if (minutes < 22 * 60) return "Retour en cellule";
  return "Extinction des feux";
}

function statRow(name, value) {
  return '<div class="stat"><span>' + name + "</span>" +
    '<div class="bar"><i style="width:' + Math.round(value) + '%"></i></div></div>';
}

function hud() {
  $("day").textContent = "Jour " + clock.day;
  $("time").textContent = hhmm(clock.minutes);
  $("where").textContent = currentZone();
  $("activity").textContent = activity(clock.minutes);
  $("stats").innerHTML = statRow("Forme", stats.energy) +
    statRow("Faim", stats.hunger) + statRow("Hygiène", stats.hygiene);
  const prop = nearest();
  $("prompt").textContent = prop
    ? "E — " + verb(prop) + " (" + label(prop.name) + ")" : "";
}

function loop(now) {
  const dt = previous ? Math.min(0.05, (now - previous) / 1000) : 0;
  previous = now;
  if (ready) {
    update(dt);
    draw();
    hud();
  }
  requestAnimationFrame(loop);
}

/* --- entrées ------------------------------------------------------------ */

window.addEventListener("keydown", (event) => {
  if (["ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Space"].includes(event.code)) {
    event.preventDefault();
  }
  if (event.code === "Escape") {
    location.href = "/";
    return;
  }
  if (event.code === "KeyE" && !event.repeat) {
    interact();
    return;
  }
  keys.add(event.code);
});

for (const button of document.querySelectorAll("#touch button")) {
  const code = button.dataset.key;
  button.addEventListener("pointerdown", (event) => {
    event.preventDefault();
    if (code === "KeyE") {
      interact();
      return;
    }
    keys.add(code);
  });
  const release = () => keys.delete(code);
  button.addEventListener("pointerup", release);
  button.addEventListener("pointerleave", release);
  button.addEventListener("pointercancel", release);
}

window.addEventListener("keyup", (event) => keys.delete(event.code));
window.addEventListener("blur", () => keys.clear());
window.addEventListener("resize", resize);

// Point d'entree des verifications automatiques du builder.
window.__jeu = { player, clock, stats, solid: () => solid, nearest };

resize();
boot();
