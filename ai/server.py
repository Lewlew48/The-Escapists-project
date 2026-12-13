"""Serveur web local : le jeu a gauche, le cerveau de l'IA a droite.

Aucune dependance externe : ``http.server`` de la bibliotheque standard sert la
page, les etats (JSON) et les ressources du jeu (atlas de tuiles dechiffre).
"""

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from . import config, course
from .gamemap import FENCE_TILES, PrisonMap
from .trainer import Director

WEB_DIR = Path(__file__).resolve().parent / "web"


class App:
    def __init__(self):
        self.director = Director()
        self.director.start()
        self.map_payload = self._map_payload()
        self.mission_payload = self._mission_payload()
        self._tiles_gif = None
        self._lock = threading.Lock()

    def _map_payload(self):
        prison = PrisonMap()
        return {
            "width": prison.width,
            "height": prison.height,
            "tiles": [int(v) for row in prison.tiles for v in row],
            "vents": [1 if v else 0 for row in prison.vents for v in row],
            "objects": [[obj.level, obj.x, obj.y, obj.name]
                        for obj in prison.map.objects if obj.level in (1, 2)],
            "tileset": prison.map.tileset,
            "fence": [list(cell) for cell in sorted(FENCE_TILES)],
            "ground": "/assets/ground.gif",
            "atlas": "/assets/tiles.gif",
        }

    def _mission_payload(self):
        texts = course.tutorial_texts()
        return {
            "mission": course.Mission().to_dict(),
            "tutorial": texts.get("steps", {}),
            "intro": course.intro_text(),
            "config": {
                "step_seconds": config.STEP_GAME_SECONDS,
                "limit_seconds": config.GAME_LIMIT_SECONDS,
                "max_steps": config.MAX_STEPS,
                "eval_every": config.EVAL_EVERY,
                "default_speed": config.DEFAULT_TIME_SCALE,
                "max_speed": config.MAX_TIME_SCALE,
                "actions": [a["name"] for a in config.ACTIONS],
            },
        }

    def tiles_gif(self):
        with self._lock:
            if self._tiles_gif is None:
                from escapists import crypto

                path = config.GAME_ROOT / "Data" / "images" / "tiles_perks.gif"
                data = path.read_bytes()
                if not data.startswith(b"GIF89a"):
                    data = crypto.decrypt(data)
                self._tiles_gif = data
            return self._tiles_gif


class Handler(BaseHTTPRequestHandler):
    app = None

    def log_message(self, *args):
        pass

    # -- helpers -----------------------------------------------------------
    def _send(self, status, body, content_type="application/json; charset=utf-8",
              cache="no-store"):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self, payload):
        self._send(200, json.dumps(payload, ensure_ascii=False))

    def _file(self, path: Path, content_type: str, cache="no-cache"):
        if not path.is_file():
            self._send(404, "introuvable", "text/plain; charset=utf-8")
            return
        self._send(200, path.read_bytes(), content_type, cache)

    # -- routes ------------------------------------------------------------
    def do_GET(self):
        path = urlparse(self.path).path
        app = self.app
        if path == "/":
            self._file(WEB_DIR / "index.html", "text/html; charset=utf-8")
        elif path == "/app.js":
            self._file(WEB_DIR / "app.js", "application/javascript; charset=utf-8")
        elif path == "/style.css":
            self._file(WEB_DIR / "style.css", "text/css; charset=utf-8")
        elif path == "/api/state":
            self._json(app.director.status())
        elif path == "/api/map":
            self._json(app.map_payload)
        elif path == "/api/mission":
            self._json(app.mission_payload)
        elif path == "/api/health":
            self._send(200, "ok", "text/plain; charset=utf-8")
        elif path == "/assets/tiles.gif":
            self._send(200, app.tiles_gif(), "image/gif", "max-age=3600")
        elif path == "/assets/ground.gif":
            self._file(config.GAME_ROOT / "Data" / "images" / "ground_perks.gif",
                       "image/gif", "max-age=3600")
        elif path == "/favicon.ico":
            self._send(204, b"", "image/x-icon")
        else:
            self._send(404, "introuvable", "text/plain; charset=utf-8")

    def do_POST(self):
        path = urlparse(self.path).path
        if path != "/api/control":
            self._send(404, "introuvable", "text/plain; charset=utf-8")
            return
        length = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            payload = {}
        action = payload.get("action", "")
        status = self.app.director.command(action, payload.get("value"))
        self._json(status)


def main(host="0.0.0.0", port=3000):
    app = App()
    Handler.app = app
    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    print("[evasion-ia] http://%s:%d  (Ctrl-C pour arreter)" % (host, port),
          file=sys.stderr, flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        app.director.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
