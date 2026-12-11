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

function showStage() {
  lobby.hidden = true;
  stage.hidden = false;
  booting.hidden = false;
  frame.src = vncUrl();
  setTimeout(() => {
    booting.hidden = true;
  }, 6000);
}

function hideStage() {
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
