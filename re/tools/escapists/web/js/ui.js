/* Interface : barre d'inventaire, panneaux (conteneurs, artisanat, profil,
   boutique, emplois) et ecrans (creation, arrestation, evasion). */

import { check } from "./crafting.js";

const $ = (id) => document.getElementById(id);

export function makeUI(game) {
  const { sprites, itemsById, text } = game;
  let onClose = null;

  function icon(id, extra = "") {
    const item = itemsById[id];
    const cls = "icon" + (item && item.illegal ? " illegal" : "") + extra;
    return '<span class="' + cls + '" style="' + sprites.iconStyle(id) + '"></span>';
  }

  function itemName(id) {
    return (itemsById[id] && itemsById[id].name) || "#" + id;
  }

  function slotHtml(slot, attrs) {
    if (!slot) return '<button class="slot empty" ' + attrs + "></button>";
    const item = itemsById[slot.id] || {};
    const wear = item.decay ? '<i class="wear" style="width:' + Math.round(slot.dur) + '%"></i>' : "";
    return '<button class="slot' + (item.illegal ? " illegal" : "") + '" ' + attrs +
      ' title="' + escapeHtml(itemName(slot.id) + (item.info ? " — " + item.info : "")) + '">' +
      icon(slot.id) + wear + "</button>";
  }

  function escapeHtml(value) {
    return String(value).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  }

  /* --- barre d'inventaire ------------------------------------------------ */

  function renderBar(state) {
    const pockets = state.inv.map((slot, index) =>
      slotHtml(slot, 'data-slot="' + index + '"' + (index === state.selected ? ' aria-pressed="true"' : ""))).join("");
    const outfit = slotHtml(state.outfit, 'data-outfit="1" aria-label="Tenue"');
    const weapon = slotHtml(state.weapon, 'data-weapon="1" aria-label="Arme"');
    $("bar").innerHTML = pockets + '<span class="sep"></span>' + weapon + outfit;
    const selected = state.inv[state.selected];
    $("held").textContent = selected ? itemName(selected.id) : "";
  }

  $("bar").addEventListener("click", (event) => {
    const button = event.target.closest("button");
    if (!button) return;
    if (button.dataset.outfit) game.actions.removeOutfit();
    else if (button.dataset.weapon) game.actions.removeWeapon();
    else game.actions.select(Number(button.dataset.slot));
  });

  /* --- panneaux ---------------------------------------------------------- */

  function open(title, html, close) {
    $("panel-title").textContent = title;
    $("panel-body").innerHTML = html;
    $("panel").hidden = false;
    onClose = close || null;
    game.paused = true;
  }

  function close() {
    if ($("panel").hidden) return false;
    $("panel").hidden = true;
    game.paused = false;
    if (onClose) onClose();
    onClose = null;
    return true;
  }

  $("panel-close").addEventListener("click", close);
  $("panel-close").textContent = text("Misc", 23) || "Fermer";

  /* Conteneur (bureau, cache, poste de travail, poches d'un PNJ). */
  function container(title, items, state, options = {}) {
    const draw = () => {
      const left = items.map((slot, index) => slotHtml(slot, 'data-take="' + index + '"')).join("");
      const right = state.inv.map((slot, index) => slotHtml(slot, 'data-put="' + index + '"')).join("");
      $("panel-body").innerHTML =
        '<p class="hint">' + escapeHtml(options.hint || "Clique sur un objet pour le déplacer.") + "</p>" +
        '<h4>' + escapeHtml(title) + "</h4><div class=\"grid\">" + (left || '<em class="hint">vide</em>') + "</div>" +
        "<h4>" + escapeHtml(text("Misc", 1, { name: state.name })) + '</h4><div class="grid">' + right + "</div>";
    };
    open(title, "", options.onClose);
    draw();
    $("panel-body").onclick = (event) => {
      const button = event.target.closest("button");
      if (!button) return;
      if (button.dataset.take !== undefined) {
        const index = Number(button.dataset.take);
        const slot = items[index];
        if (!slot) return;
        const free = state.inv.findIndex((s) => !s);
        if (free < 0) return game.say(text("Misc", 7));
        if (options.onTake && options.onTake(slot) === false) return;
        state.inv[free] = slot;
        items.splice(index, 1);
      } else if (button.dataset.put !== undefined && options.canPut !== false) {
        const index = Number(button.dataset.put);
        const slot = state.inv[index];
        if (!slot) return;
        if (options.max && items.length >= options.max) return game.say(text("Misc", 7));
        if (options.accept && !options.accept(slot)) return game.say(text("Misc", 5));
        state.inv[index] = null;
        if (!options.consume) items.push(slot);
        if (options.onPut) options.onPut(slot);
      }
      draw();
      renderBar(state);
    };
  }

  function crafting(state, recipes) {
    let onlyReady = true;
    const draw = () => {
      const rows = recipes.map((recipe) => ({ recipe, status: check(recipe, state.inv, state.stats.intellect) }))
        .filter((row) => !onlyReady || row.status.hasItems)
        .sort((a, b) => a.recipe.intellect - b.recipe.intellect);
      const html = rows.map(({ recipe, status }) => {
        const ingredients = recipe.ingredients.map((ing, i) =>
          '<span class="ing' + (status.missing[i] ? " missing" : "") + '" title="' + escapeHtml(ing.label) + '">' +
          icon(ing.any[0]) + (ing.count > 1 ? "×" + ing.count : "") + "</span>").join("+");
        const ready = status.hasItems && status.smartEnough;
        return '<div class="recipe' + (ready ? " ready" : "") + '">' +
          icon(recipe.result) + '<div class="recipe-text"><b>' + escapeHtml(itemName(recipe.result)) + "</b>" +
          '<span class="ings">' + ingredients + "</span>" +
          '<small class="' + (status.smartEnough ? "" : "missing") + '">' +
          escapeHtml(text("Stats", 3)) + " " + recipe.intellect + "</small></div>" +
          '<button data-craft="' + recipe.result + '"' + (ready ? "" : " disabled") + ">" +
          escapeHtml(text("Misc", 3) || "Fabriquer") + "</button></div>";
      }).join("");
      $("panel-body").innerHTML =
        '<label class="hint"><input type="checkbox" id="only-ready"' + (onlyReady ? " checked" : "") +
        "> seulement les recettes dont j'ai les objets</label>" +
        '<div class="recipes">' + (html || '<em class="hint">Aucune recette avec ces objets. ' +
        recipes.length + " recettes dans items_fre.dat.</em>") + "</div>";
      $("only-ready").onchange = (event) => { onlyReady = event.target.checked; draw(); };
    };
    open(text("HUD", 7) || "Bricolage", "");
    draw();
    $("panel-body").onclick = (event) => {
      const button = event.target.closest("button[data-craft]");
      if (!button) return;
      game.actions.craft(Number(button.dataset.craft));
      draw();
    };
  }

  function profile(state, jobName) {
    const s = state.stats;
    const row = (label, value) => "<tr><th>" + escapeHtml(label) + "</th><td>" + value + "</td></tr>";
    open(text("HUD", 5) || "Profil", '<div class="profile"></div><table class="stats">' +
      row(text("Stats", 1), Math.round(s.strength)) + row(text("Stats", 2), Math.round(s.speed)) +
      row(text("Stats", 3), Math.round(s.intellect)) + row(text("HUD", 1), "$" + s.money) +
      row(text("HUD", 3), Math.round(s.health)) + row(text("HUD", 4), Math.round(s.fatigue)) +
      row(text("HUD", 2), Math.round(s.heat) + "%") + row("Emploi", escapeHtml(jobName)) +
      row(text("Routines", 14), state.day) + "</table>" + '<div class="equip"></div>');
    $("panel-body").querySelector(".profile").appendChild(game.portrait());
    /* Equipement (Flip_Into_Weapon / Flip_Into_Outfit) : clic sur un objet des
       poches pour le porter, clic sur l'arme ou la tenue pour la retirer. */
    const drawEquip = () => {
      const pockets = state.inv.map((slot, index) => {
        const it = slot && itemsById[slot.id];
        const usable = it && (it.weapon || it.outfit);
        return slotHtml(slot, 'data-equip="' + index + '"' + (usable ? "" : " disabled"));
      }).join("");
      $("panel-body").querySelector(".equip").innerHTML =
        '<h4>Arme</h4><div class="grid">' + slotHtml(state.weapon, 'data-unequip="weapon"') + "</div>" +
        '<h4>Tenue</h4><div class="grid">' + slotHtml(state.outfit, 'data-unequip="outfit"') + "</div>" +
        "<h4>" + escapeHtml(text("Misc", 1, { name: state.name })) + '</h4><div class="grid">' + pockets + "</div>" +
        '<p class="hint">Clique sur une arme ou une tenue de tes poches pour l\'équiper.</p>';
      const portrait = $("panel-body").querySelector(".profile");
      portrait.innerHTML = "";
      portrait.appendChild(game.portrait());
    };
    drawEquip();
    $("panel-body").onclick = (event) => {
      const button = event.target.closest("button");
      if (!button) return;
      if (button.dataset.equip !== undefined) game.actions.equip(Number(button.dataset.equip));
      else if (button.dataset.unequip === "weapon") game.actions.removeWeapon();
      else if (button.dataset.unequip === "outfit") game.actions.removeOutfit();
      else return;
      drawEquip();
      renderBar(state);
    };
  }

  function choose(title, body, options) {
    open(title, '<p class="letter">' + escapeHtml(body) + '</p><div class="choices">' +
      options.map((option, i) => '<button data-choice="' + i + '"' + (option.disabled ? " disabled" : "") + ">" +
        escapeHtml(option.label) + "</button>").join("") + "</div>");
    $("panel-body").onclick = (event) => {
      const button = event.target.closest("button[data-choice]");
      if (!button) return;
      const option = options[Number(button.dataset.choice)];
      if (option.run() !== false) close();
    };
  }

  function shop(title, offers, state) {
    const draw = () => {
      $("panel-body").innerHTML = '<p class="hint">' + escapeHtml(text("HUD", 1)) + " : $" + state.stats.money + "</p>" +
        '<div class="recipes">' + offers.map((offer, i) => '<div class="recipe">' + icon(offer.id) +
        '<div class="recipe-text"><b>' + escapeHtml(itemName(offer.id)) + "</b><small>$" + offer.price +
        "</small></div><button data-buy=\"" + i + '"' + (state.stats.money < offer.price ? " disabled" : "") +
        ">Acheter</button></div>").join("") + "</div>";
    };
    open(title, "");
    draw();
    $("panel-body").onclick = (event) => {
      const button = event.target.closest("button[data-buy]");
      if (!button) return;
      game.actions.buy(offers, Number(button.dataset.buy));
      draw();
    };
  }

  return { renderBar, open, close, container, crafting, profile, choose, shop, icon, itemName, escapeHtml };
}
