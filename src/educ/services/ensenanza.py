"""Explicaciones que enseñan, no solo evalúan.

La app venía con video, tarjetas y preguntas, pero sin un lugar donde
explicar el tema como si un docente lo contara. Este módulo arma esa
explicación con el material de la clase: primero intenta con IA, y si no
contesta, usa solo lo que ya está en el apunte (sin inventar datos).
"""

from __future__ import annotations

import re
import urllib.error
from dataclasses import dataclass

from educ.core.clase import Clase
from educ.services import ia, material

PROMPT = (
    "Sos un docente que le explica el tema a un estudiante que NO estuvo en "
    "clase y va a escuchar tu voz, no a leer apuntes. Hablale como si estuvieras "
    "sentado al lado: usá «vos», frases cortas y transiciones dichas en voz "
    "alta («Mirá…», «Primero…», «Fijate acá…», «Acá está el truco…»). "
    "Usá SOLO el material de abajo: no inventes datos, fechas, definiciones ni "
    "ejemplos que no estén ahí. Respetá este orden y estos rótulos, pero "
    "escribí cada bloque como si lo estuvieras diciendo, no como una lista:\n\n"
    "IDEA: qué es y para qué sirve (2 a 4 frases habladas).\n"
    "PASO A PASO: 3 a 5 pasos cortos, uno por línea, empezando con «Primero», "
    "«Después», «Ahora»…\n"
    "EJEMPLO: un ejemplo que salga del material; si no hay, escribí "
    "«El material no trae un ejemplo».\n"
    "ERROR COMÚN: contalo como una advertencia de clase, con cercanía.\n\n"
    "MATERIAL DEL TEMA:\n"
    "TEMA: {tema}\n"
    "MATERIA: {materia}\n"
    "RESUMEN: {resumen}\n"
    "DEFINICIONES: {definiciones}\n"
    "TARJETAS: {tarjetas}\n"
)


@dataclass(frozen=True)
class ResultadoEnsenanza:
    """La explicación y de dónde salió."""

    texto: str
    origen: str  # "ia" o "apunte"


def material_de_clase(clase: Clase) -> str:
    """Junta el material propio de la clase, sin agregar nada."""
    definiciones = " | ".join(
        f"{d.get('term', '')}: {d.get('definition', '')}" for d in clase.definiciones
    )
    tarjetas = " | ".join(
        f"{t.frente} → {t.reverso}" for t in clase.tarjetas[:12]
    )
    return "\n".join(
        [
            f"TEMA: {clase.titulo}",
            f"RESUMEN: {clase.resumen}",
            f"DEFINICIONES: {definiciones}",
            f"TARJETAS: {tarjetas}",
        ]
    )


def desde_definiciones(clase: Clase) -> str:
    """Explicación armada solo con las definiciones del apunte, sin inventar."""
    nombre = material.nombre_de_titulo(clase.titulo) or clase.titulo or "Este tema"
    resumen = re.sub(r"\s+", " ", clase.resumen).strip()
    resumen = re.sub(r"[\ue000-\uf8ff]", "", resumen).strip(" •-")
    partes: list[str] = []
    if resumen and not re.search(r"https?://|www\.|youtu", resumen, re.I):
        frases = re.split(r"(?<=[.!?])\s+", resumen)
        idea = " ".join(frases[:2])[:280]
        partes.append(f"IDEA\n{nombre}: {idea}")
    elif clase.definiciones:
        partes.append(
            f"IDEA\n{nombre}: {clase.definiciones[0]['definition'][:400]}"
        )
    definiciones = [
        f"- {d['term']}: {d['definition']}"
        for d in clase.definiciones
        if d.get("term") and d.get("definition")
    ]
    if definiciones:
        partes.append("DEFINICIONES DEL TEXTO\n" + "\n".join(definiciones[:15]))
    if clase.puntos:
        partes.append(
            "PUNTOS CLAVE\n" + "\n".join(f"- {p}" for p in clase.puntos[:5])
        )
    if not partes:
        return "Esta clase todavía no tiene definiciones en el apunte para explicar."
    return "\n\n".join(partes)


def desde_apunte(clase: Clase) -> str:
    """Explicación de respaldo: solo lo que dice el material, estructurado."""
    if clase.definiciones or clase.puntos:
        return desde_definiciones(clase)
    partes: list[str] = []
    if clase.resumen:
        partes.append("IDEA\nMirá, la idea es esta: " + clase.resumen.strip())
    definiciones = [
        f"- {d.get('term', '')}: {d.get('definition', '')}".strip()
        for d in clase.definiciones
        if d.get("definition")
    ]
    if definiciones:
        partes.append("IDEAS CLAVE\n" + "\n".join(definiciones))
    tarjetas = [
        f"- {t.frente} → {t.reverso}" for t in clase.tarjetas[:8] if t.frente
    ]
    if tarjetas:
        partes.append("PALABRAS DEL TEMA\n" + "\n".join(tarjetas))
    if not partes:
        return "Esta clase todavía no tiene material para explicar."
    return "\n\n".join(partes)


def explicar(
    clase: Clase,
    materia: str = "",
    proveedor: str = "openrouter",
    clave: str = "",
    modelo: str = "",
    solo_texto: bool = False,
) -> ResultadoEnsenanza:
    """Arma la explicación: definiciones del texto, IA opcional o apunte."""
    if not clase.resumen and not clase.definiciones and not clase.tarjetas:
        return ResultadoEnsenanza(desde_apunte(clase), "apunte")
    if solo_texto and (clase.definiciones or clase.puntos):
        return ResultadoEnsenanza(desde_definiciones(clase), "texto")
    prompt = PROMPT.format(
        tema=clase.titulo,
        materia=materia,
        resumen=clase.resumen or "(no hay resumen)",
        definiciones=" | ".join(
            f"{d.get('term', '')}: {d.get('definition', '')}"
            for d in clase.definiciones
        ) or "(no hay definiciones)",
        tarjetas=" | ".join(f"{t.frente} → {t.reverso}" for t in clase.tarjetas[:12])
        or "(no hay tarjetas)",
    )
    candidatos = [modelo] if modelo else []
    candidatos += [m for m in ia.PROVEEDORES.get(proveedor, ia.Spec("", None, ())).modelos if m != modelo]
    for cand in candidatos:
        try:
            cliente = ia.crear_proveedor(proveedor, cand, clave)
            texto = cliente.chat(prompt, max_tokens=900)
        except (urllib.error.URLError, RuntimeError, OSError, ValueError):
            continue
        if texto and texto.strip():
            return ResultadoEnsenanza(texto.strip(), "ia")
    return ResultadoEnsenanza(desde_apunte(clase), "apunte")


def para_escuchar(texto: str) -> str:
    """Saca rótulos y viñetas para que la voz suene a clase hablada."""
    lineas: list[str] = []
    for linea in (texto or "").splitlines():
        limpia = re.sub(r"^\s*[-*•]\s*", "", linea.strip())
        limpia = re.sub(
            r"^(IDEA|IDEAS CLAVE|PALABRAS DEL TEMA|PASO A PASO|EJEMPLO|ERROR COMÚN)\s*:?\s*",
            "",
            limpia,
            flags=re.I,
        )
        if limpia:
            lineas.append(limpia)
    return " ".join(lineas)
