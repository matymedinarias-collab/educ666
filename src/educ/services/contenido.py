"""Contenido de una materia nueva, generado con IA.

De un nombre y una idea («Historia del arte», «hasta el Renacimiento») la IA
devuelve los temas en orden. De cada tema, o de un archivo subido (PDF, DOCX,
texto, video), salen las tarjetas, los puntos clave, las actividades y el
resumen que el resto de la app ya sabe mostrar.

Si la IA no contesta, no se inventa nada: se devuelve lo que se pudo armar y el
motivo del fallo, para que la interfaz lo diga.
"""

from __future__ import annotations

import os
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

from educ.services import escanner

LIMITE_TEXTOS_IA = 12000


@dataclass
class ResultadoGeneracion:
    """Lo que salió y por qué pudo haber salido incompleto."""

    topics: list[dict[str, Any]] = field(default_factory=list)
    ok: bool = False
    motivo: str = ""
    modelo: str = ""
    slug: str = ""

    def resumen(self) -> str:
        """Una línea para mostrar en la interfaz."""
        if not self.ok:
            return f"No pude generar el contenido: {self.motivo}"
        if not self.topics:
            return "La IA no devolvió temas."
        return f"{len(self.topics)} temas listos" + (f" (con {self.modelo})" if self.modelo else "")


def _normalizar(txt: str) -> str:
    """Minúsculas sin tildes, para comparar."""
    txt = (txt or "").lower()
    txt = "".join(c for c in unicodedata.normalize("NFD", txt) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", txt).strip()


def _limpiar(txt: str) -> str:
    """Deja el texto en una línea, sin espacios de sobra."""
    return " ".join(str(txt or "").split())


def _prefijo(numero: int, nombre: str) -> str:
    """Nombre de tema con el número delante: «3 · Guerra fría»."""
    return f"{numero}_{_guiones(nombre)}"


def _guiones(nombre: str) -> str:
    """Nombre apto para carpeta: sin raros, con guiones bajos."""
    base = (nombre or "").strip()
    for mal, bien in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"),
                      ("ñ", "n"), ("ü", "u")):
        base = base.replace(mal, bien)
    base = re.sub(r"[^A-Za-z0-9]+", "_", base).strip("_")
    return base[:48] or "Tema"


PROMPT_TEMAS = (
    "Sos un profesor de la materia. Tenés que armar el "
    "programa de la materia «{materia}».\n"
    "{alcance}\n\n"
    "Devolvé entre {desde} y {hasta} temas en orden de estudio, del más básico "
    "al más avanzado. Cada tema en su propia línea, con este formato exacto:\n"
    "NUMERO | NOMBRE\n"
    "Por ejemplo: 1 | Introducción y primeros conceptos\n"
    "No escribas nada más que la lista."
)


def parsear_temas(txt: str, desde: int = 1, cantidad: int = 10) -> list[dict[str, Any]]:
    """Interpreta la lista de temas que devolvió la IA.

    Acepta «1 | Nombre», «1. Nombre», «1) Nombre» y también líneas sueltas.
    """
    if not txt:
        return []
    out: list[dict[str, Any]] = []
    vistos: set[str] = set()
    for linea in txt.splitlines():
        limpia = _limpiar(linea)
        if not limpia:
            continue
        m = re.match(r"^(?:TEMA\s*)?(\d{1,2})\s*[|.\-–):]\s*(.+)$", limpia, re.I)
        if m:
            numero = int(m.group(1))
            nombre = _limpiar(m.group(2))
        else:
            if not re.match(r"^[A-Za-zÁÉÍÓÚÑáéíóúñ]", limpia):
                continue
            numero = len(out) + desde
            nombre = re.sub(r"^[-*•\s]+", "", limpia)
        nombre = re.sub(r"^[-*•\s]+", "", nombre).strip(" .|")
        if len(nombre) < 3 or nombre.lower().startswith(("claro", "por supuesto", "aquí")):
            continue
        clave = _normalizar(nombre)
        if not clave or clave in vistos:
            continue
        vistos.add(clave)
        out.append({"numero": numero, "nombre": nombre[:80], "title": _prefijo(numero, nombre)})
        if len(out) >= cantidad:
            break
    return out


def _tema_desde_texto(titulo: str, texto: str, numero: int) -> dict[str, Any]:
    """Arma un tema con el escáner local: definiciones, puntos y actividades."""
    limpio = escanner._limpiar(texto)
    if not limpio:
        return {}
    return {
        "title": titulo,
        "numero": numero,
        "path": "",
        "files": 0,
        "chars": len(limpio),
        "text": limpio[:40000],
        "resumen": " ".join(limpio.split())[:800],
        "actividades": escanner.parse_actividades(limpio),
        "banco": [],
        "terms": [],
        "definitions": escanner._definitions(limpio),
        "key_points": escanner._key_points(limpio),
        "summary": " ".join(limpio.split())[:800],
    }


def _tema_vacio(titulo: str, numero: int, texto: str = "") -> dict[str, Any]:
    """Un tema con el escáner hecho, aunque el texto no alcance para nada."""
    base = _tema_desde_texto(titulo, texto, numero)
    if base:
        return base
    return {
        "title": titulo,
        "numero": numero,
        "path": "",
        "files": 0,
        "chars": len(texto),
        "text": texto[:40000],
        "resumen": " ".join(texto.split())[:800],
        "actividades": [],
        "banco": [],
        "terms": [],
        "definitions": [],
        "key_points": [],
        "summary": "",
    }


PROMPT_TEMA = (
    "Sos un profesor del curso de ingreso. Te paso el material de un tema de "
    "«{materia}» y lo convertís en contenido de estudio.\n\n"
    "TEMA: {titulo}\n\n"
    "MATERIAL:\n{texto}\n\n"
    "Respondé SOLO con estas líneas, sin nada más:\n"
    "RESUMEN: 3 a 5 líneas con lo esencial\n"
    "PUNTOS: hasta 8 ideas clave, separadas por |\n"
    "DEFINICIONES: hasta 8 términos con su definición, cada uno como "
    "TERMINO: definición (uno por línea)\n"
    "ACTIVIDADES: hasta 4 consignas para practicar, separadas por |"
)


def _bloque(txt: str, nombre: str, siguiente: str) -> str:
    """Saca el texto entre dos rótulos, sin pasarse al siguiente."""
    m = re.search(
        nombre + r"\s*:\s*(.*?)(?:\n\s*" + siguiente + r"\s*:|$)", txt, re.I | re.S
    )
    return m.group(1) if m else ""


def _definiciones(txt: str) -> list[dict[str, str]]:
    """Saca las definiciones: una por línea, «TÉRMINO: definición»."""
    cuerpo = _bloque(txt, "DEFINICIONES", "ACTIVIDADES")
    if not cuerpo:
        cuerpo = _bloque(txt, "DEFINICIONES", "PUNTOS")
    out: list[dict[str, str]] = []
    vistos: set[str] = set()
    for linea in cuerpo.splitlines():
        limpia = linea.strip().strip("-*•|").strip()
        if not limpia:
            continue
        m = re.match(r"^([A-ZÁÉÍÓÚÑ][\wáéíóúüñ ]{2,32})\s*:\s*(.{15,300})$", limpia)
        if not m:
            continue
        term = " ".join(m.group(1).split())
        clave = _normalizar(term)
        if not clave or clave in vistos:
            continue
        vistos.add(clave)
        out.append({"term": term, "definition": " ".join(m.group(2).split())})
    return out


def _definiciones_unidas(ia_defs: list[dict[str, str]], base_defs: list[dict[str, str]]) -> list[dict[str, str]]:
    """Junta las de la IA con las del escáner, sin repetir término."""
    out = list(ia_defs)
    vistos = {_normalizar(d["term"]) for d in out}
    for d in base_defs:
        clave = _normalizar(d["term"])
        if not clave or clave in vistos:
            continue
        vistos.add(clave)
        out.append(d)
    return out


def parsear_tema(txt: str, titulo: str, numero: int) -> dict[str, Any]:
    """Interpreta lo que la IA devolvió para un tema."""
    if not txt:
        return {}

    resumen = _bloque(txt, "RESUMEN", "PUNTOS") or " ".join(txt.split())[:800]
    puntos = [p.strip() for p in _bloque(txt, "PUNTOS", "DEFINICIONES").split("|") if p.strip()]
    defs = _definiciones(txt)
    actividades = [
        {"n": i, "titulo": c[:80], "consigna": c, "modelo": "", "pauta": ""}
        for i, c in enumerate(
            [c.strip() for c in _bloque(txt, "ACTIVIDADES", "RESUMEN").split("|") if c.strip()], 1
        )
    ]
    return {
        "title": titulo,
        "numero": numero,
        "path": "",
        "files": 0,
        "chars": len(resumen),
        "text": f"{titulo}\n\n{resumen}",
        "resumen": resumen[:800],
        "actividades": actividades,
        "banco": [],
        "terms": [d["term"] for d in defs],
        "definitions": defs,
        "key_points": puntos[:8],
        "summary": resumen[:800],
        "ia": True,
    }


def _llamar(prompt: str, proveedor: str, clave: str, modelo: str, max_tokens: int = 1200) -> tuple[str, str]:
    """Una llamada a la IA: devuelve (texto, modelo_usado) o ("", motivo)."""
    from educ.services import ia

    candidatos = [modelo] if modelo else []
    candidatos += [m for m in ia.PROVEEDORES[proveedor].modelos if m != modelo]
    for cand in candidatos:
        try:
            cliente = ia.crear_proveedor(proveedor, cand, clave)
            txt = cliente.chat(prompt, max_tokens=max_tokens)
        except Exception:  # noqa: BLE001 - el modelo puede no existir más
            continue
        if txt and txt.strip():
            return txt.strip(), cand
    return "", "ningún modelo contestó"


def generar_temas(
    materia: str,
    alcance: str = "",
    cantidad: int = 10,
    proveedor: str = "openrouter",
    clave: str = "",
    modelo: str = "",
) -> ResultadoGeneracion:
    """Pide a la IA la lista de temas de la materia."""
    if not materia.strip():
        return ResultadoGeneracion(ok=False, motivo="falta el nombre de la materia")
    prompt = PROMPT_TEMAS.format(
        materia=materia.strip(),
        alcance=f"Alcance: {alcance.strip()}" if alcance.strip() else "Alcance: todo el programa.",
        desde=1,
        hasta=max(3, min(24, int(cantidad))),
    )
    txt, usado = _llamar(prompt, proveedor, clave, modelo, max_tokens=900)
    if not txt:
        return ResultadoGeneracion(ok=False, motivo=usado or "la IA no contestó")
    temas = parsear_temas(txt, cantidad=max(3, min(24, int(cantidad))))
    if not temas:
        return ResultadoGeneracion(ok=False, motivo="no pude entender la lista de temas")
    return ResultadoGeneracion(topics=temas, ok=True, modelo=usado)


def generar_contenido_tema(
    titulo: str,
    materia: str = "",
    texto: str = "",
    proveedor: str = "openrouter",
    clave: str = "",
    modelo: str = "",
) -> dict[str, Any]:
    """Genera el contenido de un tema con IA, o con el escáner si no hay texto.

    Si el texto es corto (una sola línea, el nombre del tema), la IA arma el
    contenido desde cero. Si es un apunte largo, la IA lo resume y completa y el
    escáner aporta lo que la IA dejó pasar.
    """
    numero = 1
    m = re.match(r"^(\d{1,2})[_\s]", titulo or "")
    if m:
        numero = int(m.group(1))
    base = _tema_desde_texto(titulo, texto, numero) if texto else {}
    if len(texto.strip()) < 40:
        prompt = (
            f"Sos un profesor del curso de ingreso. Armame el contenido de "
            f"«{titulo}», un tema de «{materia or 'la materia'}».\n\n"
            "Respondé SOLO con estas líneas:\n"
            "RESUMEN: 4 a 6 líneas con lo esencial del tema\n"
            "PUNTOS: hasta 8 ideas clave, separadas por |\n"
            "DEFINICIONES: hasta 8 términos con su definición, cada uno como "
            "TERMINO: definición (uno por línea)\n"
            "ACTIVIDADES: hasta 4 consignas para practicar, separadas por |"
        )
        txt, _ = _llamar(prompt, proveedor, clave, modelo, max_tokens=1400)
        ia_tema = parsear_tema(txt, titulo, numero) if txt else {}
        if ia_tema:
            # lo de la IA manda; el escáner solo aporta lo que la IA no cubrió
            base = {
                **ia_tema,
                **{k: v for k, v in base.items() if v and not ia_tema.get(k)},
            }
    elif texto.strip():
        prompt = PROMPT_TEMA.format(
            materia=materia or "la materia",
            titulo=titulo,
            texto=texto[:LIMITE_TEXTOS_IA],
        )
        txt, _ = _llamar(prompt, proveedor, clave, modelo, max_tokens=1800)
        ia_tema = parsear_tema(txt, titulo, numero) if txt else {}
        if ia_tema:
            # lo de la IA manda, pero el escáner aporta lo que la IA no cubrió
            base = {
                **ia_tema,
                "definitions": _definiciones_unidas(
                    ia_tema.get("definitions") or [], base.get("definitions") or []
                ),
                "key_points": ia_tema.get("key_points") or base.get("key_points", []),
                "actividades": ia_tema.get("actividades") or base.get("actividades", []),
                "text": base.get("text", ia_tema.get("text", "")),
                "chars": base.get("chars", 0),
            }
    return base or _tema_vacio(titulo, numero, texto)


def contenido_de_archivos(
    archivos: list[str], titulo: str, numero: int = 1
) -> tuple[str, list[dict[str, str]]]:
    """Junta el texto de los archivos subidos y saca los videos de ahí.

    Devuelve (texto, videos) con el texto de PDF/DOCX/txt y la lista de videos
    con su módulo, para que el escáner los encuentre.
    """
    partes: list[str] = []
    videos: list[dict[str, str]] = []
    for ruta in archivos:
        ext = os.path.splitext(ruta)[1].lower()
        if ext in escanner.VIDEO_EXT:
            videos.append(
                {
                    "modulo": f"{numero:02d}",
                    "nombre": os.path.basename(ruta),
                    "ruta": ruta,
                    "duracion": str(escanner._duracion_video(ruta)),
                }
            )
            continue
        txt, _m = escanner.extract_text(ruta)
        if txt:
            partes.append(txt)
    return "\n\n".join(partes), videos
