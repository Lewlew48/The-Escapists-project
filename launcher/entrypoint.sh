#!/bin/sh
set -e

GAME_DIR="${GAME_DIR:-/game}"
export GAME_DIR

# 1. The game lives in the repository (binaries + data files). Copy it once to a
#    writable volume so saves and settings survive restarts and the repo stays clean.
if [ ! -f "$GAME_DIR/TheEscapists.exe" ]; then
  echo "[launcher] copying game files to $GAME_DIR"
  mkdir -p "$GAME_DIR"
  rsync -a --exclude .git --exclude launcher --exclude node_modules /app/ "$GAME_DIR"/
fi

# 2. Virtual X display: a real Xorg server with the dummy driver, so Wine gets
#    GLX + Composite and Direct3D frames actually reach the framebuffer.
if ! xdpyinfo -display "$DISPLAY" >/dev/null 2>&1; then
  # A container restart leaves the previous X server's lock and socket behind,
  # which makes the new Xorg refuse to start ("Server is already active").
  rm -f "/tmp/.X${DISPLAY#:}-lock" "/tmp/.X11-unix/X${DISPLAY#:}"
  echo "[launcher] starting Xorg on $DISPLAY"
  Xorg "$DISPLAY" -noreset -nolisten tcp -config /app/launcher/xorg.conf \
       +extension GLX +extension Composite +extension RANDR >/var/log/xorg.log 2>&1 &
  i=0
  until xdpyinfo -display "$DISPLAY" >/dev/null 2>&1; do
    i=$((i + 1))
    if [ "$i" -gt 60 ]; then
      echo "[launcher] Xorg failed to start"
      cat /var/log/xorg.log
      exit 1
    fi
    sleep 0.5
  done
fi

# 3. VNC server for the virtual display (localhost only, proxied by server.js).
if ! pgrep -x x11vnc >/dev/null 2>&1; then
  echo "[launcher] starting x11vnc"
  # XDAMAGE is on: x11vnc then sends only the tiles that changed, which is what
  # keeps the stream fluid; -wait/-defer batch updates instead of polling slowly.
  x11vnc -display "$DISPLAY" -forever -shared -nopw -rfbport 5900 -localhost \
         -repeat -wait 5 -defer 5 -quiet >/var/log/x11vnc.log 2>&1 &
fi

# 4. WebSocket bridge: the browser speaks WebSocket, x11vnc speaks plain RFB.
if ! pgrep -f 'websockify 6080' >/dev/null 2>&1; then
  echo "[launcher] starting websockify on 6080"
  websockify 6080 127.0.0.1:5900 >/var/log/websockify.log 2>&1 &
fi

# 5. Wine prefix (created on first boot, kept in the wine-prefix volume).
if [ ! -f "$WINEPREFIX/system.reg" ]; then
  echo "[launcher] creating wine prefix"
  wineboot -i >/var/log/wineboot.log 2>&1 || true
fi

# 6. Launcher API + web UI. `--watch` keeps edits to launcher/server.js live.
exec node --watch /app/launcher/server.js
