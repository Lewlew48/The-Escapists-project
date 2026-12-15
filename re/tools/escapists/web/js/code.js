/* Page « code décompilé » : groupes d'evenements de la frame « game », lus
   par /api/decompile (decompile.py) et affiches en clair. */

const LIMIT = 40;
const $ = (id) => document.getElementById(id);

let offset = 0;
let query = "";

function line(tag, text) {
  const row = document.createElement("p");
  row.className = "rule";
  const label = document.createElement("b");
  label.textContent = tag;
  row.append(label, document.createTextNode(" " + text));
  return row;
}

function render(group) {
  const item = document.createElement("li");
  item.className = "group";
  const head = document.createElement("p");
  head.className = "group-head";
  head.textContent = "groupe " + group.index + " · ligne " + group.line
    + (group.container ? " · " + group.container : "");
  item.append(head);
  for (const condition of group.conditions) item.append(line("SI", condition));
  for (const action of group.actions) item.append(line("ALORS", action));
  return item;
}

async function load(reset) {
  if (reset) {
    offset = 0;
    $("groups").textContent = "";
  }
  const url = "/api/decompile?frame=game&limit=" + LIMIT
    + "&offset=" + offset + "&q=" + encodeURIComponent(query);
  const response = await fetch(url);
  if (!response.ok) {
    $("count").textContent = "décompilation indisponible";
    return;
  }
  const data = await response.json();
  $("count").textContent = data.matched + " groupe(s) sur " + data.total;
  for (const group of data.groups) $("groups").append(render(group));
  offset += data.groups.length;
  $("more").hidden = offset >= data.matched;
}

let timer = 0;
$("query").addEventListener("input", () => {
  clearTimeout(timer);
  timer = setTimeout(() => {
    query = $("query").value.trim();
    load(true);
  }, 250);
});

$("search").addEventListener("submit", (event) => {
  event.preventDefault();
  query = $("query").value.trim();
  load(true);
});

$("more").addEventListener("click", () => load(false));

load(true);
