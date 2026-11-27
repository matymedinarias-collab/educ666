"""Planes de estudio: fijos y generados con IA a partir del material."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from educ.services import ia


@dataclass(frozen=True)
class Plan:
    """Un plan de estudio: nombre, detalle y cómo repartir el tiempo."""

    nombre: str
    detalle: str
    trabajo: int
    descanso: int
    ciclos: int
    generado: bool = False
    temas: tuple[str, ...] = field(default_factory=tuple)


PLANES_FIJOS: tuple[Plan, ...] = (
    Plan(
        "Pomodoro 25/5",
        "25 min de estudio + 5 de descanso. Cuatro ciclos y una pausa larga. "
        "Ideal para empezar y para temas densos.",
        25,
        5,
        4,
    ),
    Plan(
        "50/10",
        "50 min de estudio + 10 de descanso. Para cuando ya estás caliente y "
        "querés meterle de una.",
        50,
        10,
        2,
    ),
    Plan(
        "90/20",
        "90 min de estudio + 20 de descanso. Sesión larga, para simulacros de "
        "examen o temas que piden hilo.",
        90,
        20,
        1,
    ),
    Plan(
        "15/3",
        "15 min de estudio + 3 de descanso. Para repasar tarjetas o rematar un tema corto.",
        15,
        3,
        6,
    ),
    Plan(
        "Junior (entrevista)",
        "Pensado para programación: un minicódigo, una consigna de entrevista "
        "y repaso de lo visto. Orientado a llegar al primer laburo.",
        45,
        10,
        2,
    ),
)


def planes_fijos() -> list[Plan]:
    """Los planes que vienen con la app."""
    return list(PLANES_FIJOS)


def plan_por_nombre(nombre: str) -> Plan | None:
    """Busca un plan fijo por su nombre."""
    return next((p for p in PLANES_FIJOS if p.nombre == nombre), None)


PROMPT_PLAN = (
    "Sos un profesor. Armame un plan de "
    "estudio para la materia «{materia}» con estos temas: {temas}.\n"
    "El objetivo es {objetivo}.\n"
    "Devolvé el plan en este formato exacto, sin nada más:\n"
    "NOMBRE: ...\n"
    "DETALLE: ...\n"
    "TRABAJO: minutos de estudio por sesión\n"
    "DESCANSO: minutos de descanso\n"
    "CICLOS: cuántos ciclos por sesión\n"
    "TEMAS: los temas en orden, separados por |"
)


def generar_plan(
    temas: list[str],
    materia: str = "",
    objetivo: str = "llegar al parcial preparado",
    proveedor: str = "openrouter",
    clave: str = "",
) -> Plan | None:
    """Pide a la IA un plan de estudio hecho a medida del material."""
    prompt = PROMPT_PLAN.format(
        materia=materia or "la materia",
        temas=", ".join(temas[:20]),
        objetivo=objetivo,
    )
    for cand in ia.PROVEEDORES[proveedor].modelos:
        try:
            cliente = ia.crear_proveedor(proveedor, cand, clave)
            txt = cliente.chat(prompt, max_tokens=600)
        except Exception:  # noqa: BLE001
            continue
        plan = _parsear_plan(txt, temas)
        if plan is not None:
            return plan
    return None


def _parsear_plan(txt: str, temas: list[str]) -> Plan | None:
    """Interpreta el plan que devolvió la IA."""
    if not txt:
        return None

    def campo(nombre: str) -> str:
        m = re.search(nombre + r"\s*:\s*(.+)", txt, re.I)
        return " ".join(m.group(1).split()) if m else ""

    nombre = campo("NOMBRE") or "Plan con IA"
    detalle = campo("DETALLE") or "Plan generado con IA a partir de tu material."
    trabajo = _entero(campo("TRABAJO"), 25)
    descanso = _entero(campo("DESCANSO"), 5)
    ciclos = _entero(campo("CICLOS"), 4)
    crudos = campo("TEMAS")
    orden = tuple(t.strip() for t in crudos.split("|") if t.strip()) if crudos else ()
    return Plan(
        nombre=nombre[:60],
        detalle=detalle[:300],
        trabajo=max(5, min(180, trabajo)),
        descanso=max(1, min(60, descanso)),
        ciclos=max(1, min(12, ciclos)),
        generado=True,
        temas=orden or tuple(temas),
    )


def _entero(txt: str, defecto: int) -> int:
    """Saca el primer número de un texto, o el valor por defecto."""
    import re

    m = re.search(r"\d{1,3}", txt or "")
    return int(m.group(0)) if m else defecto


def plan_a_dict(plan: Plan) -> dict[str, Any]:
    """Serializa un plan para guardarlo."""
    return {
        "nombre": plan.nombre,
        "detalle": plan.detalle,
        "trabajo": plan.trabajo,
        "descanso": plan.descanso,
        "ciclos": plan.ciclos,
        "generado": plan.generado,
        "temas": list(plan.temas),
    }


def plan_desde_dict(d: dict[str, Any]) -> Plan:
    """Reconstruye un plan desde lo guardado."""
    return Plan(
        nombre=str(d.get("nombre", "")),
        detalle=str(d.get("detalle", "")),
        trabajo=int(d.get("trabajo", 25)),
        descanso=int(d.get("descanso", 5)),
        ciclos=int(d.get("ciclos", 4)),
        generado=bool(d.get("generado", False)),
        temas=tuple(d.get("temas") or ()),
    )
