"""Registre des objets plaçables (identifiants du format ``.map``).

Les identifiants viennent du bloc ``[Objects]`` des cartes et de l'editeur
communautaire EscapistsEditor (MIT, j-selby). La table complete est stockee
dans ``re/data/objects.json`` pour pouvoir la corriger sans toucher au code.
"""

import json
from pathlib import Path

_DATA = Path(__file__).resolve().parents[2] / "data" / "objects.json"

_registry = None


def _load():
    global _registry
    if _registry is None:
        with open(_DATA, encoding="utf-8") as handle:
            entries = json.load(handle)
        _registry = {entry["id"]: entry for entry in entries}
    return _registry


def registry() -> dict:
    """Rend ``{id: {name, id, offset, arg}}``."""
    return dict(_load())


def object_name(object_id: int) -> str:
    entry = _load().get(object_id)
    return entry["name"] if entry else "UNKNOWN_%d" % object_id


def object_id(name: str):
    for entry in _load().values():
        if entry["name"] == name:
            return entry["id"]
    return None
