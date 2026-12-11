'use strict';

/**
 * Launcher server for The Escapists.
 *
 * - serves the launch page (public/)
 * - starts/stops the Windows game through Wine on a virtual X display
 * - proxies noVNC (served on :5900 by Xvnc) so the game screen can be played
 *   straight from the browser, on the single public port 3000.
 */

const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const net = require('node:net');
const { spawn, execFile } = require('node:child_process');

const PORT = Number(process.env.PORT || 3000);
const GAME_DIR = process.env.GAME_DIR || '/game';
const GAME_EXE = process.env.GAME_EXE || 'TheEscapists.exe';
const GAME_ARGS = (process.env.GAME_ARGS || '').split(' ').filter(Boolean);
const DESKTOP_NAME = process.env.GAME_DESKTOP || 'Escapists';
// Matches the X screen (launcher/xorg.conf): the game window is 960x720, so
// the stream carries the game and almost nothing else.
const DESKTOP_SIZE = process.env.GAME_DESKTOP_SIZE || '1280x750';
const DISPLAY = process.env.DISPLAY || ':99';
// websockify bridges plain RFB (Xvnc on 5900) to the browser's WebSocket.
const VNC_PORT = Number(process.env.VNC_PORT || 6080);
const NOVNC_DIR = process.env.NOVNC_DIR || '/usr/share/novnc';
const PUBLIC_DIR = path.join(__dirname, 'public');
// IA dédiée au jeu (voir ai/) : enregistrement, imitation, renforcement.
const AI_ROOT = path.join(__dirname, '..');
const AI_DATA = process.env.AI_DATA_DIR || '/game/ai';
const aiLog = [];
let aiTask = null;

function aiPush(line) {
  aiLog.push(line);
  if (aiLog.length > 80) aiLog.shift();
}

function aiStatus() {
  let state = null;
  try {
    state = JSON.parse(fs.readFileSync(path.join(AI_DATA, 'state.json'), 'utf8'));
  } catch (err) {
    state = null;
  }
  return {
    task: aiTask ? { kind: aiTask.kind, startedAt: aiTask.startedAt } : null,
    state,
    log: aiLog.slice(-20),
  };
}

function startAi(kind, args) {
  if (aiTask) return { error: 'Une tâche tourne déjà.', kind: aiTask.kind };
  const child = spawn('python3', ['-m', 'ai.cli', ...args], {
    cwd: AI_ROOT,
    env: { ...process.env, PYTHONPATH: AI_ROOT, PYTHONDONTWRITEBYTECODE: '1' },
    stdio: ['ignore', 'pipe', 'pipe'],
  });
  aiTask = { kind, child, startedAt: Date.now() };
  const collect = (chunk) => String(chunk).split('\n').filter(Boolean).forEach(aiPush);
  child.stdout.on('data', collect);
  child.stderr.on('data', collect);
  child.on('exit', (code) => {
    aiPush(`[${kind}] terminé (code ${code})`);
    aiTask = null;
  });
  return { started: true, kind };
}

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.ico': 'image/x-icon',
  '.woff2': 'font/woff2',
  '.map': 'application/json; charset=utf-8',
};

// Placeholder window shown next to the game (see launcher/companion.py).
const COMPANION_SCRIPT = process.env.COMPANION_SCRIPT || path.join(__dirname, 'companion.py');

let game = null;
let startedAt = null;
let companion = null;
let placer = null;

/**
 * Layout of the streamed screen: Wine sizes its desktop to the whole X screen
 * and centres the game inside it, which would hide the companion window.
 * Shrink the desktop to the game's width and park the game at the top-left, so
 * the game is on the left and the companion window on the right.
 *
 * The game window only appears once the game's own launcher is validated, and
 * Wine re-centres it after it is mapped, so we wait for it and keep re-parking
 * for a few seconds.
 */
function parkWindows() {
  if (placer) return;
  const deadline = Date.now() + 180000;
  let desktopSized = false;
  let parkedUntil = 0;

  const retry = () => {
    if (Date.now() > deadline) {
      placer = null;
      return;
    }
    placer = setTimeout(tick, 1000);
  };

  const parkGame = () => {
    execFile('xdotool', ['search', '--name', '^The Escapists$'], (err, stdout) => {
      const id = (stdout || '').trim().split('\n').filter(Boolean)[0];
      if (!id) {
        retry();
        return;
      }
      if (!parkedUntil) parkedUntil = Date.now() + 10000;
      execFile('xdotool', ['windowmove', id, '0', '15'], () => {
        if (Date.now() < parkedUntil) {
          placer = setTimeout(tick, 700);
          return;
        }
        placer = null;
      });
    });
  };

  const tick = () => {
    execFile('xdotool', ['search', '--name', 'Wine Desktop'], (err, stdout) => {
      const desktop = (stdout || '').trim().split('\n').filter(Boolean)[0];
      if (!desktop) {
        retry();
        return;
      }
      if (desktopSized) {
        parkGame();
        return;
      }
      desktopSized = true;
      execFile('xdotool', ['windowsize', desktop, '960', '750'], () => {
        execFile('xdotool', ['windowmove', desktop, '0', '0'], () => parkGame());
      });
    });
  };

  placer = setTimeout(tick, 1500);
}

function startCompanion() {
  // Kill any leftover from a previous server run so only one window exists.
  execFile('pkill', ['-f', COMPANION_SCRIPT], () => {
    companion = spawn('python3', [COMPANION_SCRIPT], { env: process.env, stdio: ['ignore', 'pipe', 'pipe'] });
    companion.stdout.on('data', (d) => process.stdout.write(`[annexe] ${d}`));
    companion.stderr.on('data', (d) => process.stdout.write(`[annexe] ${d}`));
    companion.on('error', (err) => {
      console.error('[annexe] failed to start:', err.message);
      companion = null;
    });
    companion.on('exit', (code) => {
      console.log(`[annexe] exited (code=${code})`);
      companion = null;
    });
  });
}

function stopCompanion() {
  companion = null;
  execFile('pkill', ['-f', COMPANION_SCRIPT], () => {});
}

/**
 * The real state lives in the X server, not in the child process: `wine explorer`
 * hands the game over to the desktop and exits immediately.
 */
function isRunning() {
  return new Promise((resolve) => {
    execFile('xdotool', ['search', '--name', 'Escapists'], (err, stdout) => {
      resolve(!err && stdout.trim().length > 0);
    });
  });
}

async function launchGame() {
  startCompanion();
  parkWindows();
  if (await isRunning()) return { running: true, startedAt };

  return new Promise((resolve) => {
    // Wine's virtual desktop is required: without it Direct3D frames are drawn
    // offscreen and the VNC stream stays black.
    const args = ['explorer', `/desktop=${DESKTOP_NAME},${DESKTOP_SIZE}`, GAME_EXE, ...GAME_ARGS];
    console.log('[launcher] starting:', 'wine', args.join(' '));

    game = spawn('wine', args, { cwd: GAME_DIR, env: process.env, stdio: ['ignore', 'pipe', 'pipe'] });
    startedAt = Date.now();

    game.stdout.on('data', (d) => process.stdout.write(`[wine] ${d}`));
    game.stderr.on('data', (d) => process.stdout.write(`[wine] ${d}`));
    game.on('error', (err) => {
      console.error('[launcher] failed to start the game:', err.message);
      game = null;
      startedAt = null;
    });
    game.on('exit', (code, signal) => {
      // `wine explorer` normally exits right after opening the desktop: the game
      // itself keeps running, so the state is read back from the X server.
      console.log(`[launcher] wine explorer exited (code=${code} signal=${signal})`);
      game = null;
    });

    // Wait for the desktop window to appear (up to 20s) before the UI connects.
    const deadline = Date.now() + 20000;
    const poll = async () => {
      if (await isRunning()) {
        resolve({ running: true, startedAt });
        return;
      }
      if (Date.now() > deadline) {
        startedAt = null;
        resolve({ running: false });
        return;
      }
      setTimeout(poll, 500);
    };
    setTimeout(poll, 1500);
  });
}

async function stopGame() {
  stopCompanion();
  if (placer) {
    clearTimeout(placer);
    placer = null;
  }
  await new Promise((resolve) => execFile('wineserver', ['-k'], () => resolve()));
  game = null;
  startedAt = null;
  for (let i = 0; i < 20 && (await isRunning()); i += 1) {
    await new Promise((r) => setTimeout(r, 250));
  }
  return { running: await isRunning() };
}

async function restartGame() {
  await stopGame();
  // Let the wineserver finish shutting down before starting a new one.
  await new Promise((r) => setTimeout(r, 1000));
  return launchGame();
}

function sendJson(res, status, body) {
  const payload = JSON.stringify(body);
  res.writeHead(status, { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' });
  res.end(payload);
}

function serveFile(res, filePath) {
  fs.readFile(filePath, (err, data) => {
    if (err) {
      res.writeHead(404, { 'content-type': 'text/plain; charset=utf-8' });
      res.end('Not found');
      return;
    }
    res.writeHead(200, {
      'content-type': MIME[path.extname(filePath).toLowerCase()] || 'application/octet-stream',
      'cache-control': 'no-cache',
    });
    res.end(data);
  });
}

const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://localhost');
  const pathname = decodeURIComponent(url.pathname);

  if (pathname === '/health') {
    res.writeHead(200, { 'content-type': 'text/plain' });
    res.end('ok');
    return;
  }

  if (pathname === '/api/status') {
    isRunning().then((running) => sendJson(res, 200, { running, startedAt: running ? startedAt : null }));
    return;
  }

  if (pathname === '/api/launch' && req.method === 'POST') {
    launchGame().then((state) => sendJson(res, 200, state));
    return;
  }

  if (pathname === '/api/stop' && req.method === 'POST') {
    stopGame().then((state) => sendJson(res, 200, state));
    return;
  }

  if (pathname === '/api/restart' && req.method === 'POST') {
    restartGame().then((state) => sendJson(res, 200, state));
    return;
  }

  // --- IA dédiée au jeu -------------------------------------------------
  if (pathname === '/api/ai/status') {
    sendJson(res, 200, aiStatus());
    return;
  }

  if (pathname === '/api/ai/record/start' && req.method === 'POST') {
    const label = url.searchParams.get('label') || 'tuto';
    sendJson(res, 200, startAi('record', ['record', '--label', label]));
    return;
  }

  if (pathname === '/api/ai/record/stop' && req.method === 'POST') {
    if (!aiTask || aiTask.kind !== 'record') {
      sendJson(res, 409, { error: "aucun enregistrement en cours" });
      return;
    }
    // SIGINT : l'enregistreur sauvegarde l'épisode avant de quitter.
    aiTask.child.kill('SIGINT');
    sendJson(res, 200, { stopping: true });
    return;
  }

  if (pathname === '/api/ai/train' && req.method === 'POST') {
    const updates = url.searchParams.get('updates') || '20';
    const steps = url.searchParams.get('steps') || '128';
    sendJson(res, 200, startAi('train', ['train', '--updates', updates, '--steps', steps]));
    return;
  }

  if (pathname === '/api/ai/play' && req.method === 'POST') {
    const steps = url.searchParams.get('steps') || '300';
    sendJson(res, 200, startAi('play', ['play', '--steps', steps]));
    return;
  }

  if (pathname === '/api/ai/stop' && req.method === 'POST') {
    if (!aiTask) {
      sendJson(res, 200, { stopped: false });
      return;
    }
    aiTask.child.kill(aiTask.kind === 'record' ? 'SIGINT' : 'SIGKILL');
    aiTask = null;
    sendJson(res, 200, { stopped: true });
    return;
  }

  // noVNC client assets
  if (pathname === '/vnc' || pathname === '/vnc/') {
    serveFile(res, path.join(NOVNC_DIR, 'vnc.html'));
    return;
  }
  if (pathname.startsWith('/vnc/')) {
    const rel = pathname.slice('/vnc/'.length);
    const target = path.resolve(NOVNC_DIR, rel);
    if (!target.startsWith(path.resolve(NOVNC_DIR))) {
      res.writeHead(403).end('Forbidden');
      return;
    }
    serveFile(res, target);
    return;
  }

  // launcher UI
  const rel = pathname === '/' ? 'index.html' : pathname.replace(/^\/+/, '');
  const target = path.resolve(PUBLIC_DIR, rel);
  if (!target.startsWith(path.resolve(PUBLIC_DIR))) {
    res.writeHead(403).end('Forbidden');
    return;
  }
  serveFile(res, target);
});

// Raw TCP tunnel for the VNC websocket (noVNC -> Xvnc).
server.on('upgrade', (req, socket, head) => {
  // noVNC may produce a doubled leading slash (it prepends one itself).
  const upgradePath = req.url.replace(/^\/+/, '/');
  if (!upgradePath.startsWith('/vnc/websockify')) {
    socket.destroy();
    return;
  }

  const upstream = net.connect(VNC_PORT, '127.0.0.1', () => {
    let raw = `${req.method} ${req.url} HTTP/1.1\r\n`;
    for (let i = 0; i < req.rawHeaders.length; i += 2) {
      raw += `${req.rawHeaders[i]}: ${req.rawHeaders[i + 1]}\r\n`;
    }
    raw += '\r\n';
    upstream.write(raw);
    if (head && head.length) upstream.write(head);
    upstream.pipe(socket);
    socket.pipe(upstream);
  });

  upstream.on('error', () => socket.destroy());
  socket.on('error', () => upstream.destroy());
  socket.on('close', () => upstream.destroy());
});

server.listen(PORT, '0.0.0.0', () => {
  console.log(`[launcher] listening on http://0.0.0.0:${PORT} (display ${DISPLAY}, game dir ${GAME_DIR})`);
});
