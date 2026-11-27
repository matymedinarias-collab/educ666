"""Podcast: una charla entre un profesor y un estudiante, no un monólogo.

El guion se arma con el material del tema. Si hay IA configurada se le pide
una versión más natural; si no contesta, se usa la charla local, que sólo
reordena lo que ya dice el apunte (nunca inventa datos).
"""

from __future__ import annotations

import re
import urllib.error
from typing import Any

from educ.services import ia

PROFESOR = "Profesor"
ESTUDIANTE = "Estudiante"

TRAMOS_POR_MATERIA = {
    "seminario": (
        "Con los textos, el error más común es ir al contenido sin mirar quién "
        "habla, cuándo y desde dónde."
    ),
    "python": (
        "Acá la duda aparece cuando cambiás un mientras por un para sin fijarte "
        "si sabés de antemano cuántas veces se repite."
    ),
    "matematica": (
        "En matemática casi siempre el tropiezo está en aplicar la fórmula sin "
        "ver de dónde sale."
    ),
}

PROMPT_CONVERSACION = (
    "Escribí el guion de un podcast educativo de dos voces: PROFESOR y "
    "ESTUDIANTE. El estudiante nunca da la lección: pregunta, reacciona, pide "
    "ejemplos y dice cuando entendió. El profesor explica con frases cortas, "
    "en español rioplatense y usando «vos». Usá SOLO el material de abajo: no "
    "inventes datos, fechas, ejemplos ni definiciones que no estén ahí.\n"
    "Escribí entre 8 y 12 turnos, alternando las voces, con una línea por "
    "turno y este formato exacto:\n"
    "PROFESOR: ...\n"
    "ESTUDIANTE: ...\n"
    "No escribas títulos, viñetas, acotaciones ni nada que no sea un turno.\n\n"
    "MATERIA: {materia}\nTEMA: {tema}\n"
    "RESUMEN: {resumen}\nPUNTOS CLAVE: {puntos}\nDEFINICIONES: {definiciones}\n"
)


def _limpio(texto: object) -> str:
    return " ".join(str(texto or "").split())


def _nombre(titulo: object) -> str:
    """«2_La_celula» → «la célula» sin inventar nada."""
    base = re.sub(r"^\s*\d+[\s_\-.]*", "", _limpio(titulo))
    return (base.replace("_", " ").strip() or "este tema")


def _frases(texto: object) -> list[str]:
    return [f.strip() for f in re.split(r"(?<=[.!?])\s+", _limpio(texto)) if len(f.strip()) > 3]


def _cortar(texto: str, palabras: int = 45) -> str:
    partes = texto.split()
    if len(partes) <= palabras:
        return texto
    return " ".join(partes[:palabras]).rstrip(",;:") + "."


def _turno(hablante: str, tramo: str, texto: str) -> dict[str, str]:
    return {"hablante": hablante, "tramo": tramo, "texto": _cortar(_limpio(texto))}


def guion_local(topic: dict[str, Any], slug: str = "") -> list[dict[str, str]]:
    """Charla armada sólo con el material del tema, sin llamar a la IA."""
    nombre = _nombre(topic.get("title", ""))
    resumen = _frases(topic.get("resumen", ""))
    puntos = [_limpio(p) for p in (topic.get("key_points") or []) if _limpio(p)]
    definiciones = [
        _limpio(d.get("definition", ""))
        for d in (topic.get("definitions") or [])
        if isinstance(d, dict) and _limpio(d.get("definition", ""))
    ]
    turnos: list[dict[str, str]] = []
    agregar = turnos.append

    agregar(_turno(ESTUDIANTE, "Apertura", f"Arranquemos con {nombre}. ¿Por dónde empiezo?"))
    if resumen:
        agregar(_turno(PROFESOR, "La idea", resumen[0]))
    elif definiciones:
        agregar(_turno(PROFESOR, "La idea", definiciones[0]))
    else:
        agregar(
            _turno(
                PROFESOR,
                "La idea",
                f"Primero mirá el material de {nombre}. Lo vamos a recorrer despacio.",
            )
        )

    agregar(_turno(ESTUDIANTE, "Pregunta", "Esperá, ¿y eso cómo se aplica?"))
    if len(resumen) > 1:
        agregar(_turno(PROFESOR, "Con calma", resumen[1]))
    elif puntos:
        agregar(_turno(PROFESOR, "Con calma", puntos[0]))
    elif definiciones:
        agregar(_turno(PROFESOR, "Con calma", definiciones[0]))
    else:
        agregar(_turno(PROFESOR, "Con calma", "El apunte no trae más detalle por ahora."))

    agregar(_turno(ESTUDIANTE, "Seguimos", "Entendido. ¿Y cuál sería el paso siguiente?"))
    if puntos:
        agregar(_turno(PROFESOR, "Paso siguiente", puntos[0]))
        if len(puntos) > 1:
            agregar(_turno(ESTUDIANTE, "Otra duda", "¿Y eso se conecta con lo otro?"))
            agregar(_turno(PROFESOR, "Conexión", puntos[1]))
    elif len(resumen) > 2:
        agregar(_turno(PROFESOR, "Paso siguiente", resumen[2]))
    elif definiciones:
        agregar(_turno(PROFESOR, "Paso siguiente", definiciones[0]))

    agregar(_turno(ESTUDIANTE, "Duda común", "¿Dónde se suele confundir esto?"))
    agregar(
        _turno(
            PROFESOR,
            "Error común",
            TRAMOS_POR_MATERIA.get(slug, "Acá conviene volver al apunte y no saltear ningún paso."),
        )
    )
    agregar(_turno(ESTUDIANTE, "Cierre", "Listo, ahora lo veo mucho más claro."))
    agregar(
        _turno(
            PROFESOR,
            "Cierre",
            "Probá a explicarlo con tus palabras. Si te queda una duda, volvemos sobre el punto.",
        )
    )
    return turnos


def guion(topic: dict[str, Any], slug: str = "") -> list[dict[str, str]]:
    """El guion que muestra la pantalla: una charla por turnos."""
    return guion_local(topic, slug)


def parsear_conversacion(txt: str) -> list[dict[str, str]]:
    """Interpreta las líneas PROFESOR:/ESTUDIANTE: del modelo."""
    turnos: list[dict[str, str]] = []
    for linea in (txt or "").splitlines():
        m = re.match(r"^\s*(PROFESOR|ESTUDIANTE|PROF|EST|ALUMNO)\s*:\s*(.+)$", linea, re.I)
        if m is None:
            continue
        rol = m.group(1).upper()
        hablante = PROFESOR if rol.startswith(("PROF", "PROFE")) else ESTUDIANTE
        texto = _limpio(m.group(2))
        if len(texto.split()) < 2:
            continue
        turnos.append(_turno(hablante, "Charla", texto))
        if len(turnos) >= 14:
            break
    hablantes = {t["hablante"] for t in turnos}
    if len(turnos) < 4 or hablantes != {PROFESOR, ESTUDIANTE}:
        return []
    return turnos


def guion_con_ia(
    topic: dict[str, Any],
    slug: str = "",
    proveedor: str = "openrouter",
    clave: str = "",
    modelo: str = "",
) -> list[dict[str, str]] | None:
    """Pide una charla más natural; si la IA falla, devuelve None."""
    prompt = PROMPT_CONVERSACION.format(
        materia=slug or "la materia",
        tema=_nombre(topic.get("title", "")),
        resumen=_limpio(topic.get("resumen", ""))[:1200] or "(no hay resumen)",
        puntos=" | ".join(_limpio(p) for p in (topic.get("key_points") or [])[:6]) or "(no hay)",
        definiciones=" | ".join(
            f"{d.get('term', '')}: {d.get('definition', '')}"
            for d in (topic.get("definitions") or [])[:6]
            if isinstance(d, dict)
        )[:1200] or "(no hay)",
    )
    candidatos = [modelo] if modelo else list(
        ia.PROVEEDORES.get(proveedor, ia.Spec("", None, ())).modelos[:1]
    )
    for cand in candidatos:
        try:
            cliente = ia.crear_proveedor(proveedor, cand, clave)
            respuesta = cliente.chat(prompt, max_tokens=1200)
        except (urllib.error.URLError, RuntimeError, OSError, ValueError):
            continue
        turnos = parsear_conversacion(respuesta or "")
        if turnos:
            return turnos
    return None


def texto_completo(
    tramos: list[dict[str, str]], con_hablantes: bool = True
) -> str:
    """Junta la charla en un texto, para leer o para una sola voz."""
    if con_hablantes:
        return "\n".join(f"{t.get('hablante', PROFESOR)}: {t['texto']}" for t in tramos)
    return "\n\n".join(t["texto"] for t in tramos)
