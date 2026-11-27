"""Migración del progreso de Astra PC (tkinter) a educ.

Astra PC guardaba el progreso en `astra-pc/data/materias/<slug>/state.json`:
`xp`, `level`, `topics` (con `pct` por tema) y `spaced` (repaso espaciado).
educ lo guarda en `~/.educ/data/<slug>-state.json` con `rows` (dominio por
tema) y `repasos`.

El migrador es idempotente: si el estado de educ ya tiene `rows`, no toca nada.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from educ.core.estado import guardar_state

VIEJO = Path("/home/daty/astra-pc/data/materias")


def _leer(ruta: Path) -> dict[str, Any]:
    try:
        with ruta.open(encoding="utf-8") as fh:
            datos = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return {}
    return datos if isinstance(datos, dict) else {}


def migrar_uno(slug: str, state_nuevo: dict[str, Any], viejo: Path = VIEJO) -> dict[str, Any]:
    """Vuelca el progreso viejo de una materia en el estado nuevo.

    Devuelve el estado actualizado. No pisa lo que ya tenga `rows`.
    """
    if state_nuevo.get("rows"):
        return state_nuevo
    viejo_state = _leer(viejo / slug / "state.json")
    if not viejo_state:
        return state_nuevo
    topics = viejo_state.get("topics") or []
    filas: list[dict[str, Any]] = []
    for t in topics:
        if not isinstance(t, dict):
            continue
        titulo = str(t.get("title", ""))
        if not titulo:
            continue
        pct = t.get("pct") or 0
        try:
            pct = int(pct)
        except (TypeError, ValueError):
            pct = 0
        filas.append({"topic": titulo, "domain": max(0, min(100, pct)), "minutes": 0})
    repasos: list[dict[str, Any]] = []
    for r in viejo_state.get("spaced") or []:
        if not isinstance(r, dict):
            continue
        titulo = str(r.get("topic", ""))
        if not titulo:
            continue
        repasos.append(
            {
                "topic": titulo,
                "stage": int(r.get("stage", 0)),
                "due": r.get("due"),
                "ts": r.get("ts"),
                "bien": bool(r.get("bien", True)),
            }
        )
    xp = int(viejo_state.get("xp", 0))
    state_nuevo["rows"] = filas
    state_nuevo["repasos"] = repasos
    state_nuevo["xp"] = xp
    state_nuevo["nivel"] = xp // 100 + 1
    state_nuevo["migrado_de"] = "astra-pc"
    return state_nuevo


def migrar_todos(
    state_por_slug: dict[str, dict[str, Any]],
    viejo: Path = VIEJO,
    guardar: bool = True,
) -> dict[str, dict[str, Any]]:
    """Migra todas las materias y las guarda una por una."""
    for slug, state in state_por_slug.items():
        nuevo = migrar_uno(slug, state, viejo)
        state_por_slug[slug] = nuevo
        if guardar:
            guardar_state(nuevo, Path.home() / ".educ" / "data" / f"{slug}-state.json")
    return state_por_slug
