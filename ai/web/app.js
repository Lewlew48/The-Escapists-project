/* Évasion IA — rendu du jeu + panneau du cerveau de l'IA. */

const VIEW_W = 25, VIEW_H = 19, SCALE = 40;
const canvas = document.getElementById('game');
const ctx = canvas.getContext('2d');
const visionCanvas = document.getElementById('vision');
const vctx = visionCanvas.getContext('2d');
const chart = document.getElementById('chart');
const cctx = chart.getContext('2d');

let MAP = null, MISSION = null, STATE = null;
let ATLAS = null, GROUND = null, groundPattern = null;
let seenLogIds = new Set(), lastLogId = 0, lastStateTime = 0;

const ACTION_LABELS = {
  wait: 'attendre',
  move_north: '↑ nord', move_south: '↓ sud', move_west: '← ouest', move_east: '→ est',
  left_click_north: 'clic G ↑', left_click_north_east: 'clic G ↗', left_click_east: 'clic G →',
  left_click_south_east: 'clic G ↘', left_click_south: 'clic G ↓', left_click_south_west: 'clic G ↙',
  left_click_west: 'clic G ←', left_click_north_west: 'clic G ↖',
  right_click_north: 'clic D ↑', right_click_north_east: 'clic D ↗', right_click_east: 'clic D →',
  right_click_south_east: 'clic D ↘', right_click_south: 'clic D ↓', right_click_south_west: 'clic D ↙',
  right_click_west: 'clic D ←', right_click_north_west: 'clic D ↖',
  use_tile: 'utiliser la case',
};

async function boot() {
  const [map, mission] = await Promise.all([
    fetch('/api/map').then((r) => r.json()),
    fetch('/api/mission').then((r) => r.json()),
  ]);
  MAP = map;
  MISSION = mission;
  ATLAS = new Image();
  GROUND = new Image();
  ATLAS.src = map.atlas;
  GROUND.src = map.ground;
  await Promise.all([load(ATLAS), load(GROUND)]);
  groundPattern = ctx.createPattern(GROUND, 'repeat');
  buildMissionList();
  document.getElementById('eval-every').textContent = mission.config.eval_every;
  await poll();
  setInterval(poll, 220);
  requestAnimationFrame(loop);
}

function load(img) {
  return new Promise((resolve) => {
    if (img.complete) resolve();
    else { img.onload = resolve; img.onerror = resolve; }
  });
}

async function poll() {
  try {
    const res = await fetch('/api/state');
    STATE = await res.json();
    lastStateTime = performance.now();
    updatePanel();
  } catch (err) {
    const pill = document.getElementById('pill-mode');
    pill.textContent = 'connexion…';
    pill.className = 'pill pill-idle';
  }
}

/* ---------- rendu du jeu ---------- */
function loop() {
  if (STATE) drawGame();
  requestAnimationFrame(loop);
}

function tileAt(tiles, x, y) {
  return tiles[y * MAP.width + x];
}

function drawTile(id, px, py) {
  if (!id || id < 1) return;
  const idx = id - 1;
  const col = Math.floor(idx / 25), row = idx % 25;
  ctx.drawImage(ATLAS, col * 16, row * 16, 16, 16, px, py, SCALE, SCALE);
}

function drawGame() {
  const st = STATE.state;
  const player = st.player;
  const camX = Math.max(0, Math.min(MAP.width - VIEW_W, player[0] - Math.floor(VIEW_W / 2)));
  const camY = Math.max(0, Math.min(MAP.height - VIEW_H, player[1] - Math.floor(VIEW_H / 2)));
  ctx.imageSmoothingEnabled = false;

  if (st.layer === 'vent') {
    // On garde la prison visible en fond, comme si on regardait a travers la gaine.
    if (groundPattern) {
      ctx.save();
      ctx.scale(SCALE / 16, SCALE / 16);
      ctx.translate(-camX * 16, -camY * 16);
      ctx.fillStyle = groundPattern;
      ctx.fillRect(camX * 16, camY * 16, VIEW_W * 16, VIEW_H * 16);
      ctx.restore();
    } else {
      ctx.fillStyle = '#0b1219';
      ctx.fillRect(0, 0, canvas.width, canvas.height);
    }
    ctx.globalAlpha = 0.35;
    for (let y = 0; y < VIEW_H; y++) {
      for (let x = 0; x < VIEW_W; x++) {
        const wx = camX + x, wy = camY + y;
        if (wx >= MAP.width || wy >= MAP.height) continue;
        drawTile(tileAt(MAP.tiles, wx, wy), x * SCALE, y * SCALE);
      }
    }
    ctx.globalAlpha = 1;
    ctx.fillStyle = 'rgba(4,8,12,.5)';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    for (let y = 0; y < VIEW_H; y++) {
      for (let x = 0; x < VIEW_W; x++) {
        const wx = camX + x, wy = camY + y;
        if (wx >= MAP.width || wy >= MAP.height) continue;
        const px = x * SCALE, py = y * SCALE;
        if (tileAt(MAP.vents, wx, wy)) {
          ctx.fillStyle = 'rgba(26,38,50,.85)';
          ctx.fillRect(px, py, SCALE, SCALE);
          ctx.strokeStyle = 'rgba(73,182,255,.28)';
          ctx.lineWidth = 1;
          ctx.strokeRect(px + .5, py + .5, SCALE - 1, SCALE - 1);
        }
      }
    }
  } else if (st.layer === 'under') {
    ctx.fillStyle = '#241608';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    const dug = new Set((st.dug || []).map((c) => c[0] + ',' + c[1]));
    for (let y = 0; y < VIEW_H; y++) {
      for (let x = 0; x < VIEW_W; x++) {
        if (dug.has((camX + x) + ',' + (camY + y))) {
          ctx.fillStyle = '#4a2e14';
          ctx.fillRect(x * SCALE, y * SCALE, SCALE, SCALE);
          ctx.strokeStyle = 'rgba(255,209,102,.15)';
          ctx.strokeRect(x * SCALE + .5, y * SCALE + .5, SCALE - 1, SCALE - 1);
        }
      }
    }
  } else {
    if (groundPattern) {
      ctx.save();
      ctx.scale(SCALE / 16, SCALE / 16);
      ctx.translate(-camX * 16, -camY * 16);
      ctx.fillStyle = groundPattern;
      ctx.fillRect(camX * 16, camY * 16, VIEW_W * 16, VIEW_H * 16);
      ctx.restore();
    } else {
      ctx.fillStyle = '#101820';
      ctx.fillRect(0, 0, canvas.width, canvas.height);
    }
    for (let y = 0; y < VIEW_H; y++) {
      for (let x = 0; x < VIEW_W; x++) {
        const wx = camX + x, wy = camY + y;
        if (wx >= MAP.width || wy >= MAP.height) continue;
        drawTile(tileAt(MAP.tiles, wx, wy), x * SCALE, y * SCALE);
      }
    }
  }

  const toScreen = (wx, wy) => [(wx - camX) * SCALE, (wy - camY) * SCALE];
  const inside = (wx, wy) => wx >= camX - 1 && wx <= camX + VIEW_W && wy >= camY - 1 && wy <= camY + VIEW_H;

  // cloture
  if (st.layer === 'surface') {
    for (const [fx, fy] of MAP.fence) {
      if (!inside(fx, fy)) continue;
      const [px, py] = toScreen(fx, fy);
      ctx.strokeStyle = st.fence.cut ? 'rgba(55,214,122,.5)' : 'rgba(190,205,220,.75)';
      ctx.lineWidth = 2;
      for (let i = 0; i < 4; i++) {
        ctx.beginPath();
        ctx.moveTo(px + i * 10, py);
        ctx.lineTo(px + i * 10 + 10, py + SCALE);
        ctx.moveTo(px + i * 10 + 10, py);
        ctx.lineTo(px + i * 10, py + SCALE);
        ctx.stroke();
      }
    }
  }

  // objets du decor
  if (st.layer === 'surface') {
    for (const [layer, ox, oy, name] of MAP.objects) {
      if (layer !== 1 || !inside(ox, oy)) continue;
      const [px, py] = toScreen(ox, oy);
      if (name.startsWith('DOOR')) {
        ctx.fillStyle = 'rgba(255,159,67,.35)';
        ctx.fillRect(px + 4, py + 4, SCALE - 8, SCALE - 8);
      }
    }
    // bureau
    let desk = null;
    if (st.desk.state === 'placed' && st.desk.pos) desk = st.desk.pos;
    else if (st.desk.state === 'closed' || st.desk.state === 'open') desk = [66, 38];
    if (desk && inside(desk[0], desk[1])) {
      const [px, py] = toScreen(desk[0], desk[1]);
      ctx.fillStyle = st.desk.state === 'open' ? '#ffcf7a' : '#b9793f';
      ctx.fillRect(px + 5, py + 8, SCALE - 10, SCALE - 13);
      ctx.fillStyle = 'rgba(0,0,0,.35)';
      ctx.fillRect(px + 5, py + 8, SCALE - 10, 3);
    }
    // gaine au-dessus de la cellule
    const [vx, vy] = toScreen(64, 37);
    if (inside(64, 37)) {
      ctx.strokeStyle = st.vent.open ? '#49b6ff' : '#6f8092';
      ctx.lineWidth = 2;
      ctx.strokeRect(vx + 5, vy + 5, SCALE - 10, SCALE - 10);
      for (let i = 1; i < 4; i++) {
        ctx.beginPath();
        ctx.moveTo(vx + 5, vy + 5 + i * 7);
        ctx.lineTo(vx + SCALE - 5, vy + 5 + i * 7);
        ctx.stroke();
      }
    }
    // marchand
    if (st.trader && inside(st.trader[0], st.trader[1])) {
      const [px, py] = toScreen(st.trader[0], st.trader[1]);
      ctx.fillStyle = '#ffb84d';
      ctx.beginPath();
      ctx.arc(px + SCALE / 2, py + SCALE / 2, 9, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = '#201205';
      ctx.font = 'bold 10px ui-monospace, monospace';
      ctx.fillText('D', px + SCALE / 2 - 4, py + SCALE / 2 + 4);
    }
  } else if (st.layer === 'vent') {
    for (const [layer, ox, oy, name] of MAP.objects) {
      if (layer !== 2 || !inside(ox, oy)) continue;
      const [px, py] = toScreen(ox, oy);
      if (name === 'PRISONER_STASH') {
        ctx.fillStyle = '#ffd166';
        ctx.fillRect(px + 10, py + 10, SCALE - 20, SCALE - 20);
      } else if (name === 'VENT_SLATS') {
        ctx.strokeStyle = '#49b6ff';
        ctx.strokeRect(px + 6, py + 6, SCALE - 12, SCALE - 12);
      }
    }
  }

  // gardiens + cone de vision
  if (st.layer === 'surface') {
    for (const guard of st.guards) {
      if (!inside(guard.x, guard.y)) continue;
      const [px, py] = toScreen(guard.x, guard.y);
      const cx = px + SCALE / 2, cy = py + SCALE / 2;
      const angle = Math.atan2(guard.dir[1], guard.dir[0]);
      if (!guard.unconscious) {
        ctx.beginPath();
        ctx.moveTo(cx, cy);
        ctx.arc(cx, cy, 3 * SCALE, angle - 0.62, angle + 0.62);
        ctx.closePath();
        ctx.fillStyle = 'rgba(255,93,93,.10)';
        ctx.fill();
      }
      ctx.beginPath();
      ctx.arc(cx, cy, 10, 0, Math.PI * 2);
      ctx.fillStyle = guard.unconscious ? '#5b6b7c' : '#ff5d5d';
      ctx.fill();
      ctx.strokeStyle = 'rgba(0,0,0,.5)';
      ctx.lineWidth = 2;
      ctx.stroke();
    }
  }

  // objectif
  const objective = st.objective;
  if (objective && inside(objective.stand[0], objective.stand[1])) {
    const [px, py] = toScreen(objective.stand[0], objective.stand[1]);
    const pulse = 0.5 + 0.5 * Math.sin(performance.now() / 260);
    ctx.beginPath();
    ctx.arc(px + SCALE / 2, py + SCALE / 2, 14 + pulse * 4, 0, Math.PI * 2);
    ctx.strokeStyle = 'rgba(73,182,255,' + (0.45 + pulse * 0.4) + ')';
    ctx.lineWidth = 2.5;
    ctx.stroke();
  }

  // prisonnier
  const [ppx, ppy] = toScreen(player[0], player[1]);
  ctx.beginPath();
  ctx.arc(ppx + SCALE / 2, ppy + SCALE / 2, 11, 0, Math.PI * 2);
  ctx.fillStyle = st.escaped ? '#ffd166' : '#37d67a';
  ctx.fill();
  ctx.strokeStyle = '#06110a';
  ctx.lineWidth = 3;
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(ppx + SCALE / 2, ppy + SCALE / 2, 4, 0, Math.PI * 2);
  ctx.fillStyle = '#06110a';
  ctx.fill();
}

/* ---------- panneau ---------- */
function updatePanel() {
  const st = STATE.state;
  const pills = document.getElementById('pill-mode');
  if (!STATE.ready) {
    pills.textContent = STATE.init_message || 'préparation…';
    pills.className = 'pill pill-idle';
  } else if (STATE.training) {
    pills.textContent = 'entraînement + démo';
    pills.className = 'pill pill-train';
  } else if (STATE.playing) {
    pills.textContent = 'démo de la meilleure IA';
    pills.className = 'pill pill-live';
  } else {
    pills.textContent = 'pause';
    pills.className = 'pill pill-idle';
  }
  document.getElementById('pill-clock').textContent = st.clock;
  document.getElementById('pill-speed').textContent = '×' + STATE.speed;
  document.getElementById('pill-iteration').textContent = 'itération ' + STATE.iteration;

  document.getElementById('hud-clock').textContent = st.clock;
  const objective = st.objective;
  document.getElementById('objective-title').textContent = objective ? objective.title : 'Évasion terminée';
  document.getElementById('objective-detail').textContent = objective ? objective.detail : '';
  const total = st.objectives_total || 1;
  document.getElementById('progress-bar').style.width = (100 * st.objective_index / total) + '%';
  document.getElementById('mission-progress').textContent = st.objective_index + ' / ' + total;

  const inv = document.getElementById('hud-inventory');
  const items = Object.keys(st.inventory || {});
  inv.innerHTML = items.map((k) => '<span class="chip">' + k + '</span>').join('')
    + (st.disguised ? '<span class="chip">tenue de garde</span>' : '')
    + '<span class="chip">' + st.money + ' $</span>';

  document.getElementById('stage-layer').textContent = st.layer;
  document.getElementById('stage-position').textContent = '(' + st.player[0] + ', ' + st.player[1] + ')';
  document.getElementById('stage-caught').textContent = st.caught + ' arrestation' + (st.caught > 1 ? 's' : '');
  document.getElementById('stage-reward').textContent = 'récompense ' + st.reward;

  const banner = document.getElementById('banner');
  if (st.escaped) {
    banner.classList.remove('hidden');
    banner.textContent = 'ÉVASION RÉUSSIE — ' + st.clock;
  } else if (st.done) {
    banner.classList.remove('hidden');
    banner.textContent = 'Temps écoulé — épisode terminé';
  } else {
    banner.classList.add('hidden');
  }

  const best = STATE.best_eval || {};
  document.getElementById('stat-iteration').textContent = STATE.iteration;
  document.getElementById('stat-episodes').textContent = STATE.episodes;
  document.getElementById('stat-escape').textContent = best.escape_rate !== undefined
    ? Math.round(best.escape_rate * 100) + ' %' : '—';
  document.getElementById('stat-best').textContent = best.best_steps ? best.best_steps + ' pas' : '—';
  document.getElementById('stat-reward').textContent = st.reward;
  const lastMetric = (STATE.metrics || []).slice(-1)[0];
  document.getElementById('stat-loss').textContent = lastMetric
    ? (lastMetric.value_loss ?? '—') + ' / ' + (lastMetric.kl ?? '—') : '—';

  const sel = document.getElementById('selection-list');
  sel.innerHTML = (STATE.selections || []).slice(-3).reverse()
    .map((s) => '<div class="selection ' + s.kind + '">' + s.message + '</div>').join('');

  const bonus = document.getElementById('bonus-row');
  const found = new Set(st.bonus || []);
  bonus.innerHTML = Object.entries(MISSION.mission.bonus)
    .map(([key, text]) => '<span class="chip">' + (found.has(key) ? '✓ ' : '○ ') + text + '</span>')
    .join('');

  updateObjectives(st);
  drawChart();
  drawVision();
  renderLogs(STATE.logs || []);
  updateButtons();
}

function buildMissionList() {
  const list = document.getElementById('objective-list');
  list.innerHTML = MISSION.mission.objectives.map((o, i) =>
    '<li data-i="' + i + '"><span class="num">' + (i + 1) + '</span><span>' + o.title
    + '<span class="step">Étape ' + o.tutorial_step + ' du tutoriel</span></span></li>').join('');
}

function updateObjectives(st) {
  const items = document.querySelectorAll('#objective-list li');
  items.forEach((li, i) => {
    li.className = i < st.objective_index ? 'done' : (i === st.objective_index ? 'current' : '');
  });
}

function updateButtons() {
  const train = document.getElementById('btn-train');
  train.textContent = STATE.training ? 'Pause entraînement' : 'Entraîner';
  train.classList.toggle('btn-on', STATE.training);
  const play = document.getElementById('btn-play');
  play.textContent = STATE.playing ? 'Pause démo' : 'Reprendre la démo';
  const slider = document.getElementById('speed');
  if (document.activeElement !== slider) slider.value = STATE.speed;
  document.getElementById('speed-label').textContent = '×' + Math.round(STATE.speed);
}

function drawChart() {
  const metrics = (STATE.metrics || []).filter((m) => m.reward !== undefined).slice(-80);
  const w = chart.width, h = chart.height;
  cctx.clearRect(0, 0, w, h);
  cctx.fillStyle = '#0b1219';
  cctx.fillRect(0, 0, w, h);
  if (metrics.length < 2) return;
  const values = metrics.map((m) => m.reward);
  const min = Math.min(...values), max = Math.max(...values);
  const span = Math.max(1, max - min);
  cctx.beginPath();
  metrics.forEach((m, i) => {
    const x = (i / (metrics.length - 1)) * (w - 8) + 4;
    const y = h - 6 - ((m.reward - min) / span) * (h - 14);
    if (i === 0) cctx.moveTo(x, y); else cctx.lineTo(x, y);
  });
  cctx.strokeStyle = '#ff9f43';
  cctx.lineWidth = 2;
  cctx.stroke();
  cctx.lineTo(w - 4, h);
  cctx.lineTo(4, h);
  cctx.closePath();
  cctx.fillStyle = 'rgba(255,159,67,.12)';
  cctx.fill();
}

function drawVision() {
  const vision = STATE.vision;
  if (!vision) return;
  const w = visionCanvas.width, h = visionCanvas.height;
  const cw = w / VIEW_W, ch = h / VIEW_H;
  vctx.clearRect(0, 0, w, h);
  for (let y = 0; y < VIEW_H; y++) {
    for (let x = 0; x < VIEW_W; x++) {
      const wall = vision[1][y][x], obj = vision[2][y][x], guard = vision[3][y][x];
      const player = vision[4][y][x], goal = vision[5][y][x], dist = vision[6][y][x] / 2;
      let color = wall > 0.5 ? '#0a0d12' : '#1b2634';
      if (dist > 0.02 && wall < 0.5) {
        const a = Math.min(0.32, dist * 0.32);
        color = 'rgba(73,182,255,' + (0.08 + a) + ')';
      }
      vctx.fillStyle = color;
      vctx.fillRect(x * cw, y * ch, cw - 1, ch - 1);
      if (obj > 0.2) { vctx.fillStyle = '#ff9f43'; vctx.fillRect(x * cw + 2, y * ch + 2, cw - 5, ch - 5); }
      if (guard > 0.5) { vctx.fillStyle = '#ff5d5d'; vctx.fillRect(x * cw + 1, y * ch + 1, cw - 3, ch - 3); }
      if (goal > 0.5) { vctx.strokeStyle = '#49b6ff'; vctx.lineWidth = 2; vctx.strokeRect(x * cw + 1, y * ch + 1, cw - 3, ch - 3); }
      if (player > 0.5) { vctx.fillStyle = '#37d67a'; vctx.fillRect(x * cw + 1, y * ch + 1, cw - 3, ch - 3); }
    }
  }
}

function renderLogs(logs) {
  const list = document.getElementById('log-list');
  const atBottom = list.scrollTop + list.clientHeight >= list.scrollHeight - 40;
  if (!logs.length) return;
  const maxId = logs[logs.length - 1].id;
  if (maxId < lastLogId) { list.innerHTML = ''; seenLogIds.clear(); lastLogId = 0; }
  let added = 0;
  for (const log of logs) {
    if (seenLogIds.has(log.id)) continue;
    seenLogIds.add(log.id);
    lastLogId = Math.max(lastLogId, log.id);
    const row = document.createElement('div');
    let cls = 'log-row';
    if (log.action === 'escape' || (log.event || '').includes('EVASION')) cls += ' escape';
    else if ((log.event || '').includes('Objectif reussi')) cls += ' objective';
    else if ((log.event || '').includes('Repere')) cls += ' bad';
    else if (log.reward > 0.05) cls += ' good';
    row.className = cls;
    const reward = typeof log.reward === 'number' ? (log.reward > 0 ? '+' : '') + log.reward.toFixed(2) : '';
    row.innerHTML = '<span class="t">' + log.clock + '</span>'
      + '<span class="a">' + (ACTION_LABELS[log.action] || log.action) + '</span>'
      + '<span class="e">' + (log.event || '') + '</span>'
      + '<span class="r">' + reward + '</span>';
    list.appendChild(row);
    added++;
  }
  document.getElementById('log-count').textContent = seenLogIds.size;
  while (list.children.length > 300) list.removeChild(list.firstChild);
  if (seenLogIds.size > 4000) {
    seenLogIds = new Set(Array.from(seenLogIds).slice(-1500));
  }
  if (atBottom || added) list.scrollTop = list.scrollHeight;
}

/* ---------- commandes ---------- */
async function control(action, value) {
  const res = await fetch('/api/control', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ action, value }),
  });
  if (res.ok) {
    STATE = await res.json();
    updatePanel();
  }
}

document.getElementById('btn-train').addEventListener('click', () =>
  control(STATE && STATE.training ? 'train_off' : 'train_on'));
document.getElementById('btn-play').addEventListener('click', () =>
  control(STATE && STATE.playing ? 'play_off' : 'play_on'));
document.getElementById('btn-reset').addEventListener('click', () => control('reset_demo'));
document.getElementById('btn-expert').addEventListener('click', () => control('expert_demo'));
document.getElementById('speed').addEventListener('input', (event) => {
  document.getElementById('speed-label').textContent = '×' + event.target.value;
});
document.getElementById('speed').addEventListener('change', (event) =>
  control('speed', Number(event.target.value)));

boot();
