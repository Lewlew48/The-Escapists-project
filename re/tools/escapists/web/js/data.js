/* Chargement des donnees decompilees servies par escapists.serve :
   monde de la carte, base d'objets et recettes, sprites de l'executable,
   textes d'interface (data_<lang>.dat) et repliques (speech_<lang>.dat). */

async function json(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(url + " : " + response.status);
  return response.json();
}

function image(url) {
  return new Promise((resolve, reject) => {
    const img = new Image();
    img.onload = () => resolve(img);
    img.onerror = () => reject(new Error(url));
    img.src = url;
  });
}

export async function loadAll(mapName, lang = "fre") {
  const [world, items, sprites, texts, speech, logic] = await Promise.all([
    json("/api/world?name=" + encodeURIComponent(mapName)),
    json("/api/items?lang=" + lang),
    json("/api/sprites"),
    json("/api/texts?lang=" + lang),
    json("/api/speech?lang=" + lang),
    json("/api/logic?name=" + encodeURIComponent(mapName)).catch(() => null),
  ]);
  const [atlas, mapImage, ventsImage] = await Promise.all([
    image(sprites.atlas), image(world.map_png), image(world.vents_png)]);
  return { world, items: items.items, recipes: items.recipes, sprites, atlas, mapImage, ventsImage, texts, speech, logic };
}

/* Texte d'une section de data_<lang>.dat ; "#" marque un saut de ligne. */
export function makeText(texts) {
  return (section, key, vars = {}) => {
    let value = (texts[section] && texts[section][String(key)]) || "";
    value = value.replace(/^\d@/, "").replace(/^Give@/, "");
    for (const [name, replacement] of Object.entries(vars)) {
      value = value.split("$" + name).join(replacement);
    }
    return value.replace(/#/g, "\n").trim();
  };
}

/* Replique au hasard dans une section de speech_<lang>.dat. */
export function makeSpeech(speech) {
  return (section) => {
    const block = speech[section];
    if (!block) return "";
    const count = Number(block.Count || 0);
    if (!count) return "";
    return block[String(1 + Math.floor(Math.random() * count))] || "";
  };
}
