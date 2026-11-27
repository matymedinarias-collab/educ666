"""Generación de contenido de estudio a partir del material escaneado.

Todo es local y determinista: no hay modelo de lenguaje, solo el texto de los
apuntes. De ahí salen tarjetas, preguntas y el guion del podcast.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from typing import Any

from educ.core.modelo import Tarjeta

STOP = frozenset(
    [
        "a",
        "ante",
        "bajo",
        "con",
        "contra",
        "de",
        "desde",
        "durante",
        "en",
        "entre",
        "hacia",
        "hasta",
        "mediante",
        "para",
        "por",
        "según",
        "sin",
        "sobre",
        "tras",
        "y",
        "o",
        "u",
        "e",
        "ni",
        "que",
        "se",
        "su",
        "sus",
        "el",
        "la",
        "los",
        "las",
        "un",
        "una",
        "unos",
        "unas",
        "al",
        "del",
        "lo",
        "le",
        "les",
        "me",
        "te",
        "nos",
        "os",
        "mi",
        "tu",
        "es",
        "son",
        "era",
        "eran",
        "fue",
        "fueron",
        "ser",
        "tiene",
        "tienen",
        "tener",
        "hay",
        "es",
        "decir",
        "como",
        "cuando",
        "donde",
        "cual",
        "cuales",
        "esto",
        "esta",
        "estas",
        "esos",
        "esas",
        "ese",
        "esa",
        "aquel",
        "aquella",
        "más",
        "menos",
        "muy",
        "ya",
        "también",
        "solo",
        "cada",
        "sin",
        "embargo",
        "además",
        "porque",
        "pues",
        "pero",
        "si",
        "no",
        "sí",
        "todo",
        "toda",
        "todos",
        "todas",
        "otro",
        "otra",
        "otros",
        "otras",
        "puede",
        "pueden",
        "deber",
        "debe",
        "suele",
        "suelen",
        "ejemplo",
        "ejemplos",
        "así",
        "mismo",
        "misma",
        "gran",
        "grande",
        "uno",
        "dos",
        "tres",
        "primer",
        "primera",
        "segundo",
        "segunda",
    ]
)

# Términos que son contenido de examen: si un tema los tiene, van primeros.
TERMINOS_CLAVE = (
    "paratexto",
    "paratextos",
    "cohesion",
    "cohesión",
    "coherencia",
    "texto",
    "lectura",
    "escritura",
    "genero",
    "género",
    "discurso",
    "enunciacion",
    "enunciación",
    "referencia",
    "elipsis",
    "conector",
    "conectores",
    "colectivo",
    "colectivos",
    "paradigma",
    "sintagma",
    "significado",
    "significante",
    "funcion",
    "función",
    "narrador",
    "personaje",
    "contexto",
    "intertextualidad",
    "cohesivo",
    "colectiva",
    "progresion",
    "progresión",
    "rematica",
)

NO_CONCEPTOS = frozenset(
    {
        "explicamos",
        "pantalla",
        "verdad",
        "claramente",
        "bueno",
        "entonces",
        "despues",
        "después",
        "ahora",
        "tambien",
        "también",
        "mejor",
        "peor",
        "primero",
        "segundo",
        "podemos",
        "tenemos",
        "quiero",
        "hagamos",
        "vamos",
        "mira",
        "mirá",
        "fijate",
        "dale",
        "capaz",
        "quizas",
        "quizás",
        "aunque",
        "mientras",
        "sino",
        "ademas",
        "además",
        "incluso",
        "todavia",
        "todavía",
        "ejemplo",
        "ejemplos",
        "cosa",
        "cosas",
        "tipo",
        "forma",
        "parte",
        "lado",
        "hecho",
        "caso",
        "punto",
        "momento",
        "manera",
        "modo",
        "veces",
        "vez",
    }
)


def normalizar(txt: str) -> str:
    """Pasa a minúsculas, saca tildes y deja una sola separación."""
    txt = (txt or "").lower()
    txt = "".join(c for c in unicodedata.normalize("NFD", txt) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", txt).strip()


def _frecuencia(txt: str) -> Counter[str]:
    """Cuenta palabras con sentido (fuera de las vacías)."""
    return Counter(w for w in re.findall(r"[a-záéíóúñü]{4,}", normalizar(txt)) if w not in STOP)


def es_contenido(term: str) -> bool:
    """True si el término es contenido de examen (paratexto, cohesión…)."""
    t = normalizar(term)
    return any(c in t for c in TERMINOS_CLAVE)


def es_concepto(term: str) -> bool:
    """True si el término parece un concepto y no una palabra suelta."""
    t = normalizar(term)
    if not t or t in NO_CONCEPTOS or len(t) < 4:
        return False
    return not t.endswith(("mos", "ron", "ste", "ban", "ara", "are", "ere", "ire"))


# Patrones para descartar lo que el escáner confunde con definiciones:
# encabezados, ejercicios, enlaces de video y transcripturas de clase.
JUNK_DEF = re.compile(
    r"https?://|www\.|youtu|facebook|twitter|instagram|\.pdf|\.mp4|"
    r"\bRta\b|\bCap[ií]tulos\b|\bTranscripci[oó]n\b|\bM[OÓ]DULO\b|"
    r"\bp[uá]gina\s+\d|\d+\.\d+",
    re.I,
)
CHAT_DEF = re.compile(
    r"\b(bueno|entonces|mir[aá]|fijate|dale|capaz|quiz[aá]s|acabamos|"
    r"vamos|tenemos|quiero|hagamos|eh|osea|tipo|cosa)\b",
    re.I,
)
BAD_TERM = re.compile(
    r"^\s*(\d+[.)]|ejercicio|actividad|pauta|posible resoluci[oó]n|"
    r"resumen|soluci[oó]n|rta|cap[ií]tulos|subtemas|"
    r"c[oó]mo|entonces|falso|verdadero|recordemos|qu[eé]|eso|m[oó]dulos|"
    r"pregunta|respuesta)",
    re.I,
)
GLIFOS_ROTOS = re.compile(r"[\ue000-\uf8ff]")
COLA_SUELTA = re.compile(
    r"\b(la|el|los|las|un|una|de|del|que|en|por|para|y|o|al|se|su)$", re.I
)


def es_definicion_util(term: str, definition: str) -> bool:
    """True si parece una definición del apunte y no ruido del escáner."""
    t = (term or "").strip()
    d = re.sub(r"\s+", " ", (definition or "")).strip()
    if not 2 < len(t) < 55 or not 25 <= len(d) <= 350:
        return False
    if BAD_TERM.search(t) or JUNK_DEF.search(t + " " + d) or CHAT_DEF.search(d):
        return False
    if GLIFOS_ROTOS.search(t + d) or re.match(r"^[,;:.)]", d):
        return False
    if d.count("(") != d.count(")") or d.endswith(("…", "(")):
        return False  # frase cortada por el escáner
    if COLA_SUELTA.search(d):  # frase cortada a mitad
        return False
    if len(d) < 40 and not re.search(
        r"\b(es|son|significa|consiste|indica|enumera|quiere decir)\b", d, re.I
    ):
        return False
    if normalizar(t) in NO_CONCEPTOS or not re.search(r"[a-záéíóúñ]{3}", d):
        return False
    # dos o más opciones «a) b)» son una lista, no una definición
    return len(re.findall(r"\b[a-z]\)", d)) < 2


def definiciones_utiles(topic: dict[str, Any]) -> list[dict[str, str]]:
    """Definiciones limpias del tema, primero las del texto en negrita."""
    out: list[dict[str, str]] = []
    vistos: set[str] = set()
    for clave in ("bold", "definitions"):
        for item in (topic.get(clave) or []):
            if not isinstance(item, dict):
                continue
            term = str(item.get("term") or "").strip()
            definition = str(item.get("definition") or "").strip()
            if not es_definicion_util(term, definition):
                continue
            key = normalizar(term)
            if not key or key in vistos:
                continue
            vistos.add(key)
            out.append({"term": term, "definition": definition})
    return out


def _tarjeta(d: dict[str, str], tipo: str = "definicion") -> Tarjeta:
    """Arma una tarjeta de definición, en un sentido o en el otro."""
    term = d["term"]
    if tipo == "definicion":
        return Tarjeta(f"¿Qué es {term}?", d["definition"], "definicion", term)
    return Tarjeta(d["definition"], term, "alreves", term)


def tarjetas(topic: dict[str, Any]) -> list[Tarjeta]:
    """Tarjetas de contenido para el examen, con los conceptos clave primero."""
    out: list[Tarjeta] = []
    vistos: set[str] = set()
    defs = [d for d in (topic.get("definitions") or []) if d.get("term") and d.get("definition")]

    clave = [d for d in defs if es_contenido(d["term"])]
    for d in clave[:6]:
        key = d["term"].lower()
        if key not in vistos:
            vistos.add(key)
            out.append(_tarjeta(d, "definicion"))
    for d in clave[:6]:
        out.append(_tarjeta(d, "alreves"))

    for d in defs:
        key = d["term"].lower()
        if key in vistos or not es_concepto(d["term"]):
            continue
        vistos.add(key)
        out.append(_tarjeta(d, "definicion"))
        if len(out) >= 24:
            break

    freq = _frecuencia(topic.get("text", ""))
    for p in topic.get("key_points", [])[:8]:
        limpia = p.strip()
        candidatas = [w for w, _ in freq.most_common() if len(w) >= 6 and w in normalizar(limpia)]
        if not candidatas:
            continue
        palabra = candidatas[0]
        patron = re.compile(r"\b" + re.escape(palabra) + r"\b", re.I)
        frente, n = patron.subn("__________", limpia, count=1)
        if n:
            out.append(Tarjeta(frente, palabra.capitalize(), "completar", palabra.capitalize()))
    return out


def tarjetas_formulas(topic: dict[str, Any], limite: int = 8) -> list[Tarjeta]:
    """Tarjetas de fórmula: se muestra la cuenta y hay que decir qué es."""
    nombre_tema = nombre_de_titulo(topic.get("title", ""))
    out: list[Tarjeta] = []
    for linea in (topic.get("key_points") or [])[: limite * 2]:
        txt = linea.strip()
        if len(txt) < 4:
            continue
        out.append(Tarjeta(txt, nombre_tema or "Fórmula del tema", "formula", nombre_tema))
        if len(out) >= limite:
            break
    return out


def nombre_de_titulo(titulo: str) -> str:
    """Saca el nombre del tema: «M4_Inecuaciones» → «Inecuaciones»."""
    base = re.sub(r"^[A-Za-z]{1,3}[ _-]?\d{1,3}[ _-]*", "", titulo or "").strip()
    base = base.replace("_", " ").strip()
    return base.capitalize() if base else ""


def consigna_python(topic: dict[str, Any]) -> str:
    """La consigna del minicódigo, hecha con el tema y sus puntos clave."""
    nombre = nombre_de_titulo(str(topic.get("title", ""))) or "este tema"
    puntos = [str(p).strip() for p in (topic.get("key_points") or []) if str(p).strip()]
    base = (
        f"Escribí un programa corto sobre {nombre}: una función o un bucle que "
        "resuelva un caso simple, con un comentario de qué hace cada parte."
    )
    if puntos:
        base += " Para orientarte, esto es lo que se explica: " + " ".join(puntos[:3])[:600]
    return base


def ejemplo_python(topic: dict[str, Any]) -> str:
    """Un ejemplo mínimo para arrancar, si el apunte trae código."""
    texto = str(topic.get("text", ""))
    bloques = re.findall(r"```(?:python)?\s*(.*?)```", texto, re.S)
    if bloques:
        return str(bloques[0]).strip()[:800]
    lineas = [
        lin.strip()
        for lin in texto.splitlines()
        if re.match(r"^(?:>>>|\.\.\.)", lin.strip())
    ]
    if lineas:
        return "\n".join(lineas[:12])[:800]
    return ""


def guion(topic: dict[str, Any], slug: str = "") -> list[dict[str, str]]:
    """Guion de podcast por tramos, adaptado a la materia."""
    modulo = topic.get("title", "")
    resumen = " ".join((topic.get("resumen") or "").split())
    puntos = topic.get("key_points", [])
    tramos = [
        {
            "tramo": "Apertura",
            "texto": f"Bienvenido a la clase {modulo}. En los próximos "
            "minutos lo vamos a entender con tus palabras.",
        }
    ]
    if resumen:
        tramos.append({"tramo": "De qué va", "texto": resumen[:900]})

    if slug == "seminario":
        tramos.append(
            {
                "tramo": "Cómo leer este texto",
                "texto": (
                    "Antes de entrar al contenido, mira el paratexto: el título, el "
                    "autor, la fecha, el subtítulo. Todo eso te dice qué tipo de texto "
                    "es y qué esperarte de él."
                ),
            }
        )
        tramos.append(
            {
                "tramo": "Cohesión y coherencia",
                "texto": (
                    "La cohesión son las marcas visibles que unen las oraciones: los "
                    "conectores, las referencias, las elipsis. La coherencia es que el "
                    "texto se perciba como una sola unidad de sentido."
                ),
            }
        )
    elif slug == "python":
        tramos.append(
            {
                "tramo": "Por qué se usa",
                "texto": (
                    "En Python, cada estructura existe para resolver un problema "
                    "concreto: el for recorre elementos, el while repite mientras se "
                    "cumple una condición, y True/False son las dos únicas respuestas "
                    "que entiende una comparación."
                ),
            }
        )
    elif slug == "matematica":
        tramos.append(
            {
                "tramo": "Fundamento",
                "texto": (
                    "La fórmula no se memoriza: se entiende de dónde sale. Toda cuenta "
                    "de esta clase se apoya en la anterior; si una no cierra, volvé un "
                    "paso."
                ),
            }
        )

    for i, p in enumerate(puntos[:3], 1):
        tramos.append({"tramo": f"Idea {i}", "texto": p})
    tramos.append(
        {
            "tramo": "Cierre",
            "texto": (
                "Si pudiste seguir este guion, ya tenés lo esencial. Ahora hacé las "
                "actividades: escribir es la única forma de comprobar que te salió."
            ),
        }
    )
    return tramos


def corregir_respuesta(
    respuesta: str, modelo: str, pauta: str = "", limite: int = 12
) -> tuple[int, list[str]]:
    """Compara la respuesta con el modelo y devuelve nota y observaciones."""
    r = normalizar(respuesta)
    if len(r.split()) < 3:
        return 0, ["Escribí unas líneas: una respuesta muy corta no se puede corregir."]
    claves = [w for w, _ in _frecuencia(modelo).most_common(limite) if len(w) >= 4]
    if not claves:
        return 5, ["No hay modelo para comparar; revisá la pauta."]
    puestas = [w for w in claves if w in r]
    faltan = [w for w in claves if w not in r]
    nota = round(len(puestas) / len(claves) * 10)
    if len(r.split()) < 12:
        nota = min(nota, 5)
    obs = []
    if nota >= 9:
        obs.append("Excelente: cubriste las ideas centrales.")
    elif nota >= 7:
        obs.append("Muy bien, te faltó poco.")
    elif nota >= 4:
        obs.append("Vas por la mitad: revisá lo que falta.")
    else:
        obs.append("Todavía no: compará tu texto con el modelo.")
    if faltan:
        obs.append("Ideas del modelo que no aparecen: " + ", ".join(faltan[:5]) + ".")
    if pauta:
        obs.append("Pauta de revisión: " + " ".join(pauta.split())[:260])
    return nota, obs
