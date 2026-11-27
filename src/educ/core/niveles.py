"""Niveles (clases): agrupan los temas y miden el dominio."""

from __future__ import annotations

import re
from typing import Any

from educ.core.modelo import Nivel


def color_nivel(n: int) -> str:
    """Color del nivel según su número (cicla la paleta)."""
    colores = ("apagado", "acento", "dorado", "acento", "apagado")
    return colores[n % len(colores)]


def nombre_nivel(n: int) -> str:
    """Nombre legible del nivel."""
    return f"Clase {n}"


def nivel_de_tema(titulo: str) -> int:
    """Saca el número de nivel del título del tema.

    «01_MODULO_1» → 1, «M4_Inecuaciones» → 4, «P11_Bucle_for» → 11.
    """
    m = re.search(r"(\d{1,3})", titulo or "")
    return int(m.group(1)) if m else 1


def niveles_de(index: dict[str, Any] | None) -> list[int]:
    """Números de nivel presentes en el índice, ordenados."""
    if not index:
        return []
    return sorted({nivel_de_tema(t.get("title", "")) for t in index.get("topics", [])})


def agrupar_por_nivel(index: dict[str, Any] | None) -> dict[int, list[dict[str, Any]]]:
    """Temas agrupados por nivel."""
    out: dict[int, list[dict[str, Any]]] = {}
    for t in (index or {}).get("topics", []):
        out.setdefault(nivel_de_tema(t.get("title", "")), []).append(t)
    for temas in out.values():
        temas.sort(key=lambda t: t.get("title", ""))
    return out


def progreso_nivel(
    index: dict[str, Any] | None, rows: list[dict[str, Any]] | None
) -> dict[int, dict[str, Any]]:
    """Dominio y avance por nivel."""
    rows = rows or []
    dominio_por_tema = {r.get("topic"): r.get("domain", 0) for r in rows}
    minutos_por_tema = {r.get("topic"): r.get("minutes", 0) for r in rows}
    out: dict[int, dict[str, Any]] = {}
    for n, temas in agrupar_por_nivel(index).items():
        dominios = [dominio_por_tema.get(t["title"], 0) for t in temas]
        empezados = sum(
            1
            for t in temas
            if dominio_por_tema.get(t["title"], 0) > 0 or minutos_por_tema.get(t["title"], 0) > 0
        )
        out[n] = {
            "numero": n,
            "nombre": nombre_nivel(n),
            "temas": len(temas),
            "empezados": empezados,
            "dominio": round(sum(dominios) / len(dominios)) if dominios else 0,
            "color": color_nivel(n),
        }
    return out


def niveles(index: dict[str, Any] | None, rows: list[dict[str, Any]] | None) -> list[Nivel]:
    """Los niveles como modelo de dominio."""
    return [
        Nivel(numero=n, nombre=d["nombre"], dominio=d["dominio"], empezados=d["empezados"])
        for n, d in sorted(progreso_nivel(index, rows).items())
    ]
