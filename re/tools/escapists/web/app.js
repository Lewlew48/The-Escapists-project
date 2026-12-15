const LAYERS = [
  ["Tiles", "Murs"],
  ["Vents", "Gaines"],
  ["Roof", "Toit"],
  ["Underground", "Sous-sol"],
];

const state = { name: "tutorial", layer: "Tiles", zones: false };

const $ = (id) => document.getElementById(id);

async function api(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(path);
  return response.json();
}

function escapeHtml(text) {
  const map = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" };
  return String(text).replace(/[&<>"]/g, (ch) => map[ch]);
}

function refreshImage() {
  $("spinner").classList.add("on");
  $("map-image").src = "/map.png?name=" + encodeURIComponent(state.name) +
    "&layer=" + state.layer + "&zones=" + (state.zones ? 1 : 0);
}

function setLayer(layer) {
  state.layer = layer;
  document.querySelectorAll("#layers .chip").forEach((chip) => {
    chip.classList.toggle("chip-on", chip.dataset.layer === layer);
  });
  refreshImage();
}

async function selectMap(name) {
  state.name = name;
  $("play").href = "/jeu?map=" + encodeURIComponent(name);
  document.querySelectorAll("#map-list .map").forEach((button) => {
    button.classList.toggle("map-on", button.dataset.name === name);
  });
  const data = await api("/api/map?name=" + encodeURIComponent(name));
  const info = data.info || {};
  $("stage-title").textContent = info.MapName || name;
  const rows = [
    ["Fichier", (data.file || "").split("/").pop()],
    ["Nom", info.MapName || ""],
    ["Taille", data.size.width + " × " + data.size.height + " tuiles"],
    ["Tileset", info.Tileset || ""],
    ["Sol", info.Floor || info.Tileset || ""],
    ["Musique", info.Music || ""],
    ["Objets", data.objects.length],
    ["Zones", Object.keys(data.zones || {}).length],
  ];
  $("info").innerHTML = rows.map(([key, value]) =>
    "<dt>" + key + "</dt><dd>" + escapeHtml(value) + "</dd>").join("");
  $("objects").innerHTML = Object.entries(data.object_counts || {}).slice(0, 14)
    .map(([name, count]) =>
      "<li><span>" + escapeHtml(name) + "</span><b>" + count + "</b></li>").join("");
  refreshImage();
}

function buildLayers() {
  const host = $("layers");
  host.innerHTML = "";
  for (const [value, label] of LAYERS) {
    const button = document.createElement("button");
    button.className = "chip" + (value === state.layer ? " chip-on" : "");
    button.dataset.layer = value;
    button.textContent = label;
    button.onclick = () => setLayer(value);
    host.appendChild(button);
  }
}

async function buildMaps() {
  const maps = await api("/api/maps");
  const host = $("map-list");
  host.innerHTML = "";
  for (const map of maps) {
    const name = map.file.replace(/\.map$/i, "");
    const button = document.createElement("button");
    button.className = "map" + (name === state.name ? " map-on" : "");
    button.dataset.name = name;
    button.innerHTML = "<span>" + escapeHtml(map.name || name) + "</span>" +
      "<small>" + map.width + "×" + map.height + " · " + map.objects + " obj.</small>";
    button.onclick = () => selectMap(name);
    host.appendChild(button);
  }
}

function init() {
  buildLayers();
  $("map-image").onload = () => $("spinner").classList.remove("on");
  $("zones").onchange = (event) => {
    state.zones = event.target.checked;
    refreshImage();
  };
  buildMaps().then(() => selectMap(state.name));
}

init();
