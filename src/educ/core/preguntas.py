"""Preguntas de verificación: para medir el dominio de verdad.

De cada tema salen preguntas con opciones, hechas del material escaneado: una
de definiciones (¿qué es X?), una de completar (el hueco en un punto clave) y
una de conceptos (¿cuál es del tema?). Se usan para verificar el porcentaje de
dominio: si acertás, el dominio sube.
"""

from __future__ import annotations

import random
import re
from typing import Any

CANTIDAD = 5


def _limpiar(txt: str) -> str:
    """Deja el texto en una línea, sin espacios de sobra."""
    return " ".join(str(txt or "").split())


def _legible(txt: str) -> bool:
    """Descarta texto de PDF con fuentes de símbolos raros o fórmulas rotas."""
    if sum(ch.isalpha() for ch in txt) < 15:
        return False
    raros = sum(1 for ch in txt if 0xE000 <= ord(ch) <= 0xF8FF or ord(ch) > 0xFFFF)
    return raros <= 2


def _opciones(respuesta: str, candidatas: list[str], azar: random.Random) -> list[str]:
    """Arma la lista de opciones: la correcta y tres distractores."""
    correcta = _limpiar(respuesta)
    otras = []
    for c in candidatas:
        limpia = _limpiar(c)
        if limpia and limpia.lower() != correcta.lower() and limpia not in otras:
            otras.append(limpia)
    azar.shuffle(otras)
    opciones = [correcta] + otras[:3]
    if len(opciones) == 1:
        opciones.append("Ninguna de las anteriores")
    azar.shuffle(opciones)
    return opciones


DESCARTADAS = frozenset(
    [
        "tema",
        "justamente",
        "paréntesis",
        "parentesis",
        "contraseña",
        "pregunta",
        "respuesta",
        "actividad",
        "actividades",
        "texto",
        "textos",
        "lectura",
        "lecturas",
        "video",
        "videos",
        "clase",
        "clases",
        "materia",
        "materias",
        "unidad",
        "unidades",
        "modulo",
        "módulo",
        "guia",
        "guía",
        "curso",
        "temas",
        "punto",
        "puntos",
        "parte",
        "partes",
        "forma",
        "formas",
        "tipo",
        "tipos",
        "caso",
        "casos",
        "ejemplo",
        "ejemplos",
        "fecha",
        "parcial",
        "examen",
        "examenes",
        "evaluacion",
        "evaluación",
        "genera",
        "hace",
        "puede",
        "universidad",
        "universitario",
        "universitaria",
        "secundaria",
        "resumen",
        "conclusión",
        "conclusion",
        "introducción",
        "introduccion",
        "fontname",
        "paragraphstyle",
        "paragraph",
        "encoding",
        "bullettext",
        "tienen",
        "tenemos",
        "quiere",
        "cuál",
        "cual",
        "quién",
        "quien",
        "dónde",
        "donde",
        "cuándo",
        "cuando",
        "también",
        "además",
        "ademas",
        "ahora",
        "antes",
        "después",
        "despues",
        "entonce",
        "entonces",
        "porque",
        "pero",
        "aunque",
        "mientras",
        "cada",
        "otro",
        "otra",
        "otros",
        "otras",
        "todos",
        "todas",
        "todo",
        "toda",
    ]
)


def _es_concepto_util(term: str) -> bool:
    """Dice si el término sirve para una pregunta (no es una palabra vacía)."""
    from educ.services import material

    limpio = _limpiar(term)
    if len(limpio) < 4:
        return False
    if limpio.lower() in DESCARTADAS:
        return False
    if limpio.lower() in material.STOP:
        return False
    return material.es_concepto(limpio)


def _cortar(texto: str, limite: int = 110) -> str:
    """Las opciones caben en un botón: se cortan, pero siguen siendo del apunte."""
    limpio = _limpiar(texto)
    if len(limpio) <= limite:
        return limpio
    return limpio[:limite].rstrip(" ,;:") + "…"


def _fuentes(topic: dict[str, Any]) -> list[tuple[str, str]]:
    """Términos en negrita del módulo con su explicación, primero.

    Si el índice es viejo y no trae negritas, se usan las definiciones locales,
    pero sólo las que aparecen en el texto del tema y son conceptos reales.
    """
    fuentes: list[tuple[str, str]] = []
    vistos: set[str] = set()
    negritas = topic.get("bold") or []
    cabezas = {
        "unlam",
        "subtemas",
        "pauta de revisión",
        "pauta de revision",
        "tema general",
        "resumen",
        "actividades",
        "contenidos",
        "bibliografía",
        "bibliografia",
        "entrega / evaluación",
        "peso",
        "contenido",
        "posible resolución",
        "posible resolución (modelo)",
    }
    verbos = re.compile(
        r"\b(es|son|se|consiste|permite|significa|implica|sirve|ocurre|designa)\b",
        re.I,
    )
    for d in negritas:
        if not isinstance(d, dict):
            continue
        term = _limpiar(d.get("term", ""))
        defi = _limpiar(d.get("definition", ""))
        if not term or not defi or len(defi) < 40 or not _legible(defi):
            continue
        if (
            term[0].isdigit()
            or term.isupper()
            or "/" in term
            or term.lower() in cabezas
            or term.lower().startswith(("ejercicio", "módulo", "modulo", "posible resolución"))
        ):
            continue
        if not verbos.search(defi[:90]) or defi.startswith("a)"):
            continue
        if not _es_concepto_util(term) or term.lower() in vistos:
            continue
        vistos.add(term.lower())
        fuentes.append((term, _cortar(defi)))
    return fuentes


def preguntas_del_tema(
    topic: dict[str, Any], azar: random.Random | None = None
) -> list[dict[str, Any]]:
    """Preguntas del módulo: términos en negrita con explicación del apunte.

    Cada pregunta es `{pregunta, opciones, correcta}`. Las opciones son
    explicaciones reales del material, nunca palabras sueltas del escáner.
    """
    azar = azar or random.Random(str(topic.get("title", "")))
    fuentes = _fuentes(topic)
    out: list[dict[str, Any]] = []
    if not fuentes:
        # Módulos sin negritas (transcripciones de video): se usan las ideas
        # clave del apunte, que sí son texto del material.
        puntos = [
            _cortar(p, 140)
            for p in (topic.get("key_points") or [])
            if len(_limpiar(p)) >= 40
            and _legible(_limpiar(p))
            and not _limpiar(p).lower().startswith(
                ("posible resolución", "respondé", "rta:", "ejercicio", "guía de estudio")
            )
            and "ingreso" not in _limpiar(p).lower()
        ]
        for punto in puntos[:CANTIDAD]:
            otras = [otro for otro in puntos if otro != punto]
            out.append(
                {
                    "pregunta": "Según el apunte, ¿cuál de estas ideas corresponde al tema?",
                    "opciones": _opciones(punto, otras, azar),
                    "correcta": punto,
                }
            )
        return out

    # 1. ¿Qué explica el módulo sobre este término?
    for term, defi in fuentes:
        distractores = [
            otra for otro_term, otra in fuentes if otro_term.lower() != term.lower() and otra != defi
        ]
        if len(distractores) < 3:
            distractores += [
                _cortar(p) for p in (topic.get("key_points") or []) if len(_limpiar(p)) >= 40
            ]
        opciones = _opciones(defi, distractores, azar)
        out.append(
            {
                "pregunta": f"¿Qué explica el módulo sobre «{term}»?",
                "opciones": opciones,
                "correcta": defi,
            }
        )
        if len(out) >= CANTIDAD:
            return out

    # 2. A la inversa: qué término corresponde a esta explicación.
    for term, defi in fuentes:
        otras = [otro for otro, _ in fuentes if otro.lower() != term.lower()]
        if len(otras) < 3:
            break
        opciones = _opciones(term, otras, azar)
        out.append(
            {
                "pregunta": f"Según el módulo, ¿a qué corresponde: «{defi}»?",
                "opciones": opciones,
                "correcta": term,
            }
        )
        if len(out) >= CANTIDAD:
            break
    return out


def nota_de(respuestas: list[bool]) -> int:
    """Nota de 0 a 10 según cuántas respuestas fueron correctas."""
    if not respuestas:
        return 0
    bien = sum(1 for r in respuestas if r)
    return int(round(bien / len(respuestas) * 10))
