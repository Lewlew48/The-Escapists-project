'use strict';

const lobby = document.getElementById('lobby');
const stage = document.getElementById('stage');
const launchBtn = document.getElementById('launch');
const quitBtn = document.getElementById('quit');
const restartBtn = document.getElementById('restart');
const hint = document.getElementById('hint');
const frame = document.getElementById('screen');
const booting = document.getElementById('booting');

// noVNC builds its socket URL from these values, so they are derived from the
// page the user actually loaded (http locally, https behind the preview proxy).
function vncUrl() {
  const secure = window.location.protocol === 'https:';
  const params = new URLSearchParams({
    autoconnect: 'true',
    encrypt: String(secure),
    host: window.location.hostname,
    port: window.location.port || (secure ? '443' : '80'),
    path: 'vnc/websockify',
    resize: 'scale',
    show_dot: 'false',
    quality: '6',
    compression: '1',
    logging: 'warn',
  });
  return `/vnc/vnc.html?${params.toString()}`;
}

function setHint(text) {
  hint.textContent = text;
}

const CONNECT_TIMEOUT = 12000;
const MAX_RETRIES = 3;
let retries = 0;
let connectWatch = null;

function vncStatus() {
  try {
    const el = frame.contentDocument.querySelector('#noVNC_status');
    return el ? el.textContent.trim() : '';
  } catch (err) {
    return '';
  }
}

// noVNC has no retry for a failed first connection, so a transient error
// ("échec de connexion au serveur") would leave the screen dead. Reload the
// stream a few times until it is connected.
function connectFrame() {
  clearInterval(connectWatch);
  booting.hidden = false;
  frame.src = vncUrl();
  const started = Date.now();
  connectWatch = setInterval(() => {
    if (/Connected/i.test(vncStatus())) {
      clearInterval(connectWatch);
      retries = 0;
      booting.hidden = true;
      return;
    }
    if (Date.now() - started < CONNECT_TIMEOUT) return;
    clearInterval(connectWatch);
    if (retries < MAX_RETRIES) {
      retries += 1;
      connectFrame();
      return;
    }
    booting.hidden = true;
    setHint("L'écran du jeu ne répond pas. Utilisez « Relancer ».");
  }, 1000);
}

function showStage() {
  lobby.hidden = true;
  stage.hidden = false;
  retries = 0;
  connectFrame();
}

function hideStage() {
  clearInterval(connectWatch);
  stage.hidden = true;
  lobby.hidden = false;
  frame.src = 'about:blank';
}

async function launch() {
  launchBtn.disabled = true;
  setHint('Démarrage du jeu…');
  try {
    const res = await fetch('/api/launch', { method: 'POST' });
    const state = await res.json();
    if (!state.running) {
      setHint("Le jeu n'a pas démarré. Réessayez dans un instant.");
      launchBtn.disabled = false;
      return;
    }
    setHint('');
    showStage();
  } catch (err) {
    setHint('Impossible de contacter le lanceur.');
  } finally {
    launchBtn.disabled = false;
  }
}

async function stop() {
  setHint('Fermeture du jeu…');
  try {
    await fetch('/api/stop', { method: 'POST' });
  } finally {
    hideStage();
    setHint('');
  }
}

launchBtn.addEventListener('click', launch);
quitBtn.addEventListener('click', stop);
restartBtn.addEventListener('click', async () => {
  restartBtn.disabled = true;
  booting.hidden = false;
  try {
    const res = await fetch('/api/restart', { method: 'POST' });
    const state = await res.json();
    if (state.running) showStage();
    else setHint("Le jeu n'a pas démarré. Réessayez dans un instant.");
  } catch (err) {
    setHint('Impossible de contacter le lanceur.');
  } finally {
    restartBtn.disabled = false;
  }
});

// Resume the session if the game is already running (page reload).
fetch('/api/status')
  .then((r) => r.json())
  .then((state) => {
    if (state.running) showStage();
  })
  .catch(() => {});
