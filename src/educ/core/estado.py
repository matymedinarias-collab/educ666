"""Estado de la materia: qué se estudió y qué falta repasar."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

DATA_DIR = Path(os.path.expanduser("~/.educ/data"))
STATE_PATH = DATA_DIR / "state.json"


def cargar_state(ruta: Path = STATE_PATH) -> dict[str, Any]:
    """Lee el estado; si no existe, devuelve uno en blanco."""
    try:
        with ruta.open(encoding="utf-8") as fh:
            datos = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return {}
    return datos if isinstance(datos, dict) else {}


def guardar_state(state: dict[str, Any], ruta: Path = STATE_PATH) -> None:
    """Guarda el estado de forma atómica."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(".json.tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(state, fh, ensure_ascii=False, indent=2)
    tmp.replace(ruta)


def registrar_sesion(state: dict[str, Any], tema: str, minutos: int) -> dict[str, Any]:
    """Anota una sesión de estudio y devuelve el estado actualizado."""
    sesiones = state.setdefault("sesiones", [])
    sesiones.append({"tema": tema, "minutos": int(minutos)})
    state["xp"] = int(state.get("xp", 0)) + int(minutos)
    return state
