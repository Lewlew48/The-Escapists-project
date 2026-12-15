"""Serveur local du jeu de base decompile.

Affiche les cartes reelles de The Escapists, rendues a partir des fichiers du
jeu : cartes ``Data/Maps/*.map`` dechiffrees (Blowfish), atlas de tuiles
chiffres et sols de ``Data/images``. Pillow n'est requis que pour le rendu PNG.

    python -m escapists serve --port 3000
"""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import crafting, decompile, gamedata, logic, maps, render, sprites, world

WEB_DIR = Path(__file__).resolve().parent / "web"
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".png": "image/png",
}
PAGES = {"/index.html": "index.html", "/jeu": "play.html", "/code": "code.html",
         "/style.css": "style.css", "/app.js": "app.js",
         "/play.css": "play.css"}

_MAPS = {}
_PNGS = {}
_WORLDS = {}
_ITEMS = {}
_LOGIC = {}
_HORAIRES = {}
_DECOMPILE = {}


# Ordre des prisons dans le menu du jeu de base ; les cartes inconnues
# viennent ensuite par ordre alphabetique.
_ORDRE = ["perks", "stalagflucht", "shanktonstatepen", "jungle", "sanpancho",
          "campepsilon", "fortbamford", "irongate", "pcpen", "alca", "tol",
          "ea", "dtaf", "escapeteam", "bc", "ccl", "ss", "tutorial"]


def _int(value, default):
    """Entier de requete, borne a zero (``offset``, ``limit``)."""
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return default


def _paths(game_root):
    paths = Path(game_root, "Data", "Maps").glob("*.map")

    def cle(path):
        stem = path.stem.lower()
        rang = _ORDRE.index(stem) if stem in _ORDRE else len(_ORDRE)
        return rang, stem
    return sorted(paths, key=cle)


def _map(game_root, name):
    """Charge (et garde en memoire) la carte demandee, ou None."""
    wanted = (name or "").lower()
    if wanted.endswith(".map"):
        wanted = wanted[:-4]
    for path in _paths(game_root):
        if path.stem.lower() != wanted:
            continue
        if path not in _MAPS:
            _MAPS[path] = maps.GameMap.load(path)
        return _MAPS[path]
    return None


def _summary(path, game_map):
    return {
        "file": path.name,
        "name": game_map.info.get("MapName", path.stem),
        "width": game_map.width,
        "height": game_map.height,
        "tileset": game_map.tileset,
        "floor": game_map.floor,
        "objects": len(game_map.objects),
    }


def _render(game_root, name, layer, zones):
    key = ((name or "").lower(), layer, zones)
    if key not in _PNGS:
        game_map = _map(game_root, name)
        if game_map is None:
            return None
        image = render.render_map(game_map, game_root, layer=layer, zones=zones,
                                  base="Tiles" if layer != "Tiles" else None)
        buffer = BytesIO()
        image.save(buffer, format="PNG")
        _PNGS[key] = buffer.getvalue()
    return _PNGS[key]


def _horaires(game_root, routine_set):
    """Horaires executes depuis les groupes de la frame « game »."""
    if "jeu" not in _LOGIC:
        _LOGIC["jeu"] = logic.GameLogic.load(game_root)
    if routine_set not in _HORAIRES:
        _HORAIRES[routine_set] = json.dumps(
            _LOGIC["jeu"].payload(routine_set), ensure_ascii=False)
    return _HORAIRES[routine_set]


def make_handler(game_root):
    class Handler(BaseHTTPRequestHandler):
        server_version = "escapists"

        def _send(self, body, content_type, status=200):
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            url = urlparse(self.path)
            query = {key: values[-1] for key, values in parse_qs(url.query).items()}
            route = "/index.html" if url.path == "/" else url.path

            if route in PAGES:
                path = WEB_DIR / PAGES[route]
                if not path.exists():
                    self._send(b"introuvable", "text/plain; charset=utf-8", 404)
                    return
                self._send(path.read_bytes(), CONTENT_TYPES[path.suffix])
                return

            if route.startswith("/js/") and route.endswith(".js"):
                path = WEB_DIR / "js" / Path(route).name
                if path.exists():
                    self._send(path.read_bytes(), CONTENT_TYPES[".js"])
                else:
                    self._send(b"introuvable", "text/plain; charset=utf-8", 404)
                return

            if route in ("/sprites.png", "/api/sprites"):
                png, description = sprites.build(game_root)
                if route == "/sprites.png":
                    self._send(png, "image/png")
                else:
                    self._send(json.dumps(description).encode("utf-8"),
                               "application/json")
                return

            if route == "/tiles.png":
                tileset = Path(query.get("set", "perks")).name
                path = Path(game_root, "Data", "images", "tiles_%s.gif" % tileset)
                if not path.exists():
                    self._send(b"introuvable", "text/plain; charset=utf-8", 404)
                    return
                buffer = BytesIO()
                render._open_atlas(str(path)).save(buffer, format="PNG")
                self._send(buffer.getvalue(), "image/png")
                return

            if route == "/api/items":
                lang = query.get("lang", "fre")
                if lang not in _ITEMS:
                    _ITEMS[lang] = json.dumps(crafting.load(game_root, lang),
                                              ensure_ascii=False)
                self._send(_ITEMS[lang].encode("utf-8"), "application/json")
                return

            if route in ("/api/texts", "/api/speech"):
                lang = query.get("lang", "fre")
                loader = (gamedata.load_data if route == "/api/texts"
                          else gamedata.load_speech)
                ini = loader(game_root, lang)
                data = {name: dict(ini.sections[name]) for name in ini.sections}
                self._send(json.dumps(data, ensure_ascii=False).encode("utf-8"),
                           "application/json")
                return

            if route == "/api/maps":
                rows = [_summary(path, _map(game_root, path.stem))
                        for path in _paths(game_root)]
                self._send(json.dumps(rows, ensure_ascii=False).encode("utf-8"),
                           "application/json")
                return

            if route == "/api/map":
                game_map = _map(game_root, query.get("name", ""))
                if game_map is None:
                    self._send(b'{"error": "carte introuvable"}',
                               "application/json", 404)
                    return
                data = game_map.to_dict()
                self._send(json.dumps(data, ensure_ascii=False).encode("utf-8"),
                           "application/json")
                return

            if route == "/api/logic":
                game_map = _map(game_root, query.get("name", ""))
                if game_map is None:
                    self._send(b'{"error": "carte introuvable"}',
                               "application/json", 404)
                    return
                routine_set = game_map.info.get("RoutineSet") or "MinSec"
                self._send(_horaires(game_root, routine_set).encode("utf-8"),
                           "application/json")
                return

            if route == "/api/world":
                name = (query.get("name") or "").lower()
                if name not in _WORLDS:
                    data = world.world_for(game_root, name)
                    if data is None:
                        self._send(b'{"error": "carte introuvable"}',
                                   "application/json", 404)
                        return
                    _WORLDS[name] = json.dumps(data, ensure_ascii=False)
                self._send(_WORLDS[name].encode("utf-8"), "application/json")
                return

            if route == "/api/decompile":
                frame = query.get("frame") or "game"
                if frame not in _DECOMPILE:
                    try:
                        _DECOMPILE[frame] = decompile.load(game_root, frame)
                    except ValueError as error:
                        self._send(json.dumps({"error": str(error)}).encode("utf-8"),
                                   "application/json", 404)
                        return
                rows = _DECOMPILE[frame]
                found = decompile.search(rows, query.get("q"))
                offset = _int(query.get("offset"), 0)
                limit = _int(query.get("limit"), 40)
                body = {"frame": frame, "total": len(rows), "matched": len(found),
                        "groups": found[offset:offset + limit]}
                self._send(json.dumps(body, ensure_ascii=False).encode("utf-8"),
                           "application/json")
                return

            if route == "/map.png":
                layer = query.get("layer", "Tiles")
                if layer not in maps.LAYERS:
                    layer = "Tiles"
                png = _render(game_root, query.get("name", ""), layer,
                              query.get("zones") == "1")
                if png is None:
                    self._send(b"carte introuvable", "text/plain; charset=utf-8", 404)
                    return
                self._send(png, "image/png")
                return

            self._send(b"introuvable", "text/plain; charset=utf-8", 404)

        def log_message(self, fmt, *args):
            pass

    return Handler


def serve(game_root, host="0.0.0.0", port=3000):
    server = ThreadingHTTPServer((host, port), make_handler(str(game_root)))
    print("jeu de base decompile : http://%s:%d" % (host, port))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
