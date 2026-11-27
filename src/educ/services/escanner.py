"""Escaneo de la carpeta de estudio: temas, textos, videos y exámenes.

Cada subcarpeta de la carpeta base es un tema. De cada uno se saca el texto, las
definiciones, los puntos clave y el banco de preguntas. Sin llamadas a internet:
``pdftotext``, ``tesseract`` y ``ffprobe`` hacen el trabajo pesado.
"""

from __future__ import annotations

import html
import json
import os
import re
import shutil
import subprocess
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Any

TEXT_EXT = frozenset(
    {".txt", ".md", ".csv", ".json", ".html", ".htm", ".py", ".js", ".css", ".yaml", ".yml"}
)
PDF_EXT = frozenset({".pdf"})
DOCX_EXT = frozenset({".docx"})
IMG_EXT = frozenset({".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff", ".gif"})
VIDEO_EXT = frozenset({".mp4", ".mkv", ".webm", ".avi", ".mov", ".m4v"})

STOPWORDS = frozenset(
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
    ]
)

# Términos que son contenido de examen: definiciones que van primeras.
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

DEF_PATTERNS = (
    re.compile(
        r"(?:^|\n)\s*(?:el|la|los|las|un|una)?\s*"
        r"([A-ZÁÉÍÓÚÑ][\wáéíóúüñ]{2,20})\s+"
        r"(?:es|son|se define como|consiste en|es el|es la)\s+([^\.\n]{15,300})",
        re.I | re.M,
    ),
    re.compile(
        r"([A-ZÁÉÍÓÚÑ][\wáéíóúüñ]{2,20})\s+(?:es|son)\s+(?:el|la|los|las|un|una)"
        r"\s+([^\.\n]{15,300})",
        re.I,
    ),
)


def _run(cmd: list[str], timeout: int = 120) -> str:
    """Ejecuta un comando y devuelve su salida, o vacío si falla."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (subprocess.SubprocessError, OSError):
        return ""
    return r.stdout if r.returncode == 0 else ""


def _tidy(text: str) -> str:
    """Colapsa los espacios de sobra sin pegar palabras.

    Ojo: una versión anterior borraba los espacios entre letras para unir
    columnas de PDF y producía «anónimoy atemporal». No volver a hacerlo.
    """
    if not text:
        return text
    return re.sub(r"[ \t]{2,}", " ", text)


def _limpiar(text: str) -> str:
    """Saca el formfeed y los pies de OCR, y aplana los saltos de línea de sobra."""
    text = (text or "").replace("\f", "\n")
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _normalizar(txt: str) -> str:
    """Minúsculas sin tildes, para comparar."""
    txt = (txt or "").lower()
    txt = "".join(c for c in unicodedata.normalize("NFD", txt) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", txt).strip()


def _es_contenido(term: str) -> bool:
    """True si el término es contenido de examen."""
    t = _normalizar(term)
    return any(c in t for c in TERMINOS_CLAVE)


def extract_text(path: str) -> tuple[str, str]:
    """Devuelve (texto, método) para un archivo."""
    ext = os.path.splitext(path)[1].lower()
    if ext in TEXT_EXT:
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                return fh.read(), "texto"
        except OSError:
            return "", "error"
    if ext in PDF_EXT:
        txt = _limpiar(_tidy(_run(["pdftotext", "-layout", path, "-"])))
        return (txt, "pdftotext") if txt else ("", "pdf-sin-texto")
    if ext in DOCX_EXT:
        try:
            with zipfile.ZipFile(path) as zf:
                xml = zf.read("word/document.xml").decode("utf-8", "replace")
            root = ET.fromstring(xml)
            ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
            partes = [n.text or "" for n in root.iter(ns + "t")]
            return "\n".join(p for p in partes if p.strip()), "docx"
        except (OSError, KeyError, ET.ParseError):
            return "", "error"
    return "", "sin-soporte"


def _limpiar_definicion(body: str) -> str:
    """Corta la definición al final de la primera frase y limpia espacios."""
    body = " ".join((body or "").split())
    corte = len(body)
    for sep in (". ", "; "):
        i = body.find(sep)
        if 20 <= i < corte:
            corte = i + 1
    return body[:corte].strip(" .;:")


def _definitions(text: str, limite: int = 12) -> list[dict[str, str]]:
    """Saca definiciones, con las de examen primero."""
    malos = STOPWORDS | {
        "esta",
        "este",
        "esto",
        "estas",
        "estos",
        "que",
        "cual",
        "como",
        "fecha",
        "parcial",
        "lecturas",
        "respuesta",
        "importante",
        "diferencia",
        "fechas",
    }
    candidatas: list[dict[str, str]] = []
    vistas: set[tuple[str, str]] = set()
    for pat in DEF_PATTERNS:
        for m in pat.finditer(text):
            term = m.group(1).strip().capitalize()
            body = _limpiar_definicion(m.group(2))
            key = (term.lower(), body.lower())
            if len(body) < 25 or key in vistas or term.lower() in malos:
                continue
            if "?" in term or "?" in body[:20] or "http" in body.lower():
                continue
            vistas.add(key)
            candidatas.append({"term": term, "definition": body})
    candidatas.sort(key=lambda d: 0 if _es_contenido(d["term"]) else 1)
    return candidatas[:limite]


def bold_spans(path: str, limite: int = 16) -> list[dict[str, str]]:
    """Saca los textos en negrita del PDF y la explicación que los sigue.

    ``pdftotext`` pierde la negrita. ``pdftohtml -xml`` la conserva como
    ``<b>...</b>``; el párrafo siguiente es la explicación del término y sirve
    para hacer preguntas con opciones que sí salen del módulo.
    """
    if not str(path).lower().endswith(".pdf") or not shutil.which("pdftohtml"):
        return []
    xml = _run(["pdftohtml", "-xml", "-stdout", path], timeout=120)
    if not xml:
        return []
    lineas = xml.splitlines()
    out: list[dict[str, str]] = []
    vistos: set[str] = set()
    for i, linea in enumerate(lineas):
        if "<b>" not in linea:
            continue
        m = re.search(r"<b>(.*?)</b>", linea, re.S | re.I)
        if m is None:
            continue
        term = html.unescape(re.sub(r"<[^>]+>", "", m.group(1)))
        term = " ".join(term.split()).strip(" .:-")
        if not 4 <= len(term) <= 70 or term.lower() in vistos:
            continue
        partes: list[str] = []
        for sig in lineas[i + 1 : i + 10]:
            if "<b>" in sig:
                break
            texto = " ".join(html.unescape(re.sub(r"<[^>]+>", "", sig)).split())
            if texto:
                partes.append(texto)
        cuerpo = _limpiar_definicion(" ".join(partes)) if partes else ""
        if len(cuerpo) < 40:
            continue
        vistos.add(term.lower())
        out.append({"term": term, "definition": cuerpo[:400]})
        if len(out) >= limite:
            break
    return out


def _key_points(text: str, limit: int = 8) -> list[str]:
    """Oraciones relevantes del texto, de más largas a más cortas."""
    oraciones = [o.strip() for o in re.split(r"(?<=[.!?])\s+", text) if 40 <= len(o.strip()) <= 400]
    vistas: set[str] = set()
    out: list[str] = []
    for o in sorted(oraciones, key=len, reverse=True):
        clave = _normalizar(o)[:60]
        if clave in vistas:
            continue
        vistas.add(clave)
        out.append(o)
        if len(out) >= limit:
            break
    return out


def _duracion_video(path: str) -> int:
    """Duración en segundos, o 0 si no se pudo leer."""
    out = _run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=nw=1:nk=1",
            path,
        ],
        timeout=30,
    )
    try:
        return round(float(out.strip().split("\n")[0]))
    except (ValueError, IndexError):
        return 0


def videos_de_carpeta(root: str) -> list[dict[str, Any]]:
    """Busca videos y los asigna al módulo que indica su nombre o su carpeta.

    Dos convenciones: el video se nombra con el módulo («M1_…», «…_MODULO_1»)
    o vive en la carpeta del tema y lleva el nombre del tema («Bucle for.mp4»).
    """
    out: list[dict[str, str]] = []
    for base, _dirs, files in os.walk(root):
        carpeta = os.path.basename(base.rstrip("/")) if base != root else ""
        for fn in sorted(files):
            if os.path.splitext(fn)[1].lower() not in VIDEO_EXT:
                continue
            modulo = _modulo_de(fn) or _modulo_de(carpeta)
            if not modulo:
                continue
            ruta = os.path.join(base, fn)
            out.append(
                {
                    "modulo": modulo.zfill(2),
                    "nombre": fn,
                    "ruta": ruta,
                    "duracion": str(_duracion_video(ruta)),
                }
            )
    out.sort(key=lambda v: (v["modulo"], v["nombre"]))
    return out


def _modulo_de(nombre: str) -> str:
    """Saca el número de módulo de un nombre de archivo o carpeta."""
    m = re.match(r"^[A-Za-z]{1,3}[ _-]?(\d{1,2})(?:[_ ]|$)", nombre or "")
    if m:
        return m.group(1)
    m = re.search(r"(?:MODULO|módulo)[ _-]?(\d{1,2})", nombre or "", re.I)
    if m:
        return m.group(1)
    return ""


def parse_banco(html: str) -> list[dict[str, Any]]:
    """Parsea la autoevaluación HTML: preguntas con opciones y clave."""
    out: list[dict[str, Any]] = []
    for m in re.finditer(
        r"<div[^>]*class=[\"'][^\"']*question[^\"']*[\"'][^>]*>(.*?)</div>\s*</div>",
        html,
        re.I | re.S,
    ):
        bloque = m.group(1)
        enunciado = re.search(r"<(?:p|h\d)[^>]*>(.*?)</(?:p|h\d)>", bloque, re.S)
        if not enunciado:
            continue
        texto = re.sub(r"<[^>]+>", "", enunciado.group(1)).strip()
        ops = re.findall(r"<label[^>]*>(.*?)</label>", bloque, re.S)
        ops = [re.sub(r"<[^>]+>", "", o).strip() for o in ops]
        if not texto or not ops:
            continue
        correcta = next(
            (i for i, o in enumerate(ops) if "correct" in o.lower() or "true" in o.lower()), None
        )
        out.append(
            {
                "tipo": "opcion",
                "enunciado": texto,
                "opciones": ops,
                "clave": correcta,
                "respuesta": "",
                "variantes": [],
                "explicacion": "",
                "puntos": 1,
            }
        )
    return out


def parse_actividades(texto: str) -> list[dict[str, Any]]:
    """Saca actividades: consigna, pauta y posible modelo de resolución."""
    out: list[dict[str, Any]] = []
    for m in re.finditer(
        r"(?:ACTIVIDAD|Actividad)\s*(?:DE\s*AUTOAPRENDIZAJE\s*)?(\d+)[^\n]*\n(.*?)"
        r"(?=(?:ACTIVIDAD|Actividad)\s*(?:DE\s*AUTOAPRENDIZAJE\s*)?\d+|\Z)",
        texto,
        re.S,
    ):
        cuerpo = m.group(2)
        consigna = cuerpo.strip().split("\n")[0][:400]
        modelo = ""
        mm = re.search(
            r"(?:MODELO|Modelo|RESOLUCIÓN|Resolución)\s*:\s*(.+)"
            r"(?:\n\s*\n|\Z)",
            cuerpo,
            re.S,
        )
        if mm:
            modelo = " ".join(mm.group(1).split())[:1200]
        out.append(
            {
                "n": int(m.group(1)),
                "titulo": consigna[:80],
                "consigna": consigna,
                "modelo": modelo,
                "pauta": "",
            }
        )
    return out


def parse_textos(texto: str) -> list[dict[str, Any]]:
    """Separa los textos de lectura de un PDF que los contiene a todos.

    El cuadernillo trae «TEXTO 1», «TEXTO 2»… en las propias líneas; cada uno es
    lo que hay hasta el siguiente rótulo.
    """
    if not texto:
        return []
    lineas = texto.split("\n")
    cortes: list[tuple[int, str, str]] = []
    for i, linea in enumerate(lineas):
        m = re.match(r"^\s*(?:TEXTO|Texto|TEXTOS)\s*(\d{1,2})\s*[.:–-]?\s*(.*)$", linea)
        if m:
            cortes.append((i, m.group(1), m.group(2).strip()))
    out: list[dict[str, Any]] = []
    for k, (i, num, titulo) in enumerate(cortes):
        fin = cortes[k + 1][0] if k + 1 < len(cortes) else len(lineas)
        cuerpo = "\n".join(lineas[i + 1:fin]).strip()
        cuerpo = re.sub(r"\n{3,}", "\n\n", cuerpo)
        if len(cuerpo) < 200:
            continue
        nombre = f"Texto {int(num)}"
        if titulo:
            nombre += f" — {titulo[:80]}"
        out.append({"num": int(num), "nombre": nombre, "texto": cuerpo[:40000], "chars": len(cuerpo)})
    return out


def parse_consignas(texto: str) -> list[str]:
    """Saca las consignas de un examen: por el bloque o por numeración."""
    if not texto:
        return []
    out: list[str] = []
    m = re.search(r"Consignas?\.?\s*\n(.*)", texto, re.S | re.I)
    if m:
        for p in re.split(r"\n\s*\n", m.group(1)):
            p = " ".join(p.split()).strip()
            if len(p) >= 60:
                out.append(p)
        if out:
            return out[:20]
    actual = ""
    for linea in (lin.strip() for lin in texto.split("\n")):
        if re.match(r"^(?:Consigna|Actividad|Ejercicio)\s*\d+\s*[-.:)]", linea, re.I) or re.match(
            r"^\s*\d{1,2}\s*[.)]\s+\S", linea
        ):
            if len(actual) >= 60:
                out.append(" ".join(actual.split()))
            actual = linea
        elif linea and actual:
            actual += " " + linea
    if len(actual) >= 60:
        out.append(" ".join(actual.split()))
    limpio: list[str] = []
    for c in out:
        c = re.sub(r"^(?:Consigna|Actividad|Ejercicio)\s*\d+\s*[-.:)]?\s*", "", c, flags=re.I)
        c = re.sub(r"^\d{1,2}\s*[.)]\s*", "", c).strip()
        if c and c not in limpio:
            limpio.append(c)
    return limpio[:20]


def _parsear_cuadernillo(cuadernillo: str) -> dict[str, Any]:
    """Indexa el cuadernillo: textos de lectura y exámenes."""
    res: dict[str, Any] = {"textos": [], "examenes": []}
    if not cuadernillo or not os.path.isdir(cuadernillo):
        return res
    for fn in sorted(os.listdir(cuadernillo)):
        bajo = fn.lower()
        if os.path.splitext(bajo)[1] not in PDF_EXT | TEXT_EXT:
            continue
        ruta = os.path.join(cuadernillo, fn)
        txt, _m = extract_text(ruta)
        if not txt:
            continue
        if "textos" in bajo:
            for t in parse_textos(txt):
                t["archivo"] = fn
                res["textos"].append(t)
        elif "solucion" in bajo:
            res["examenes"].append(
                {"nombre": fn, "tipo": "solucion", "texto": txt, "consignas": []}
            )
        elif re.search(r"parcial|examen|simulacro|evaluacion|modelo", bajo):
            res["examenes"].append(
                {
                    "nombre": fn,
                    "tipo": "enunciado",
                    "texto": txt,
                    "consignas": parse_consignas(txt),
                }
            )
    return res


def scan(base: str, cuadernillo: str | None = None) -> dict[str, Any]:
    """Escanea la carpeta y devuelve el índice de la materia."""
    if not base or not os.path.isdir(base):
        return {
            "base": base or "",
            "exists": False,
            "topics": [],
            "videos": [],
            "textos": [],
            "examenes": [],
        }
    topics: list[dict[str, Any]] = []
    examenes: list[dict[str, Any]] = []
    for nombre in sorted(os.listdir(base)):
        ruta = os.path.join(base, nombre)
        if not os.path.isdir(ruta):
            continue
        partes: list[str] = []
        banco: list[dict[str, Any]] = []
        actividades: list[dict[str, Any]] = []
        negritas: list[dict[str, str]] = []
        vistas_negritas: set[str] = set()
        for fn in sorted(os.listdir(ruta)):
            fp = os.path.join(ruta, fn)
            if not os.path.isfile(fp):
                continue
            ext = os.path.splitext(fn)[1].lower()
            if ext in VIDEO_EXT or ext in IMG_EXT:
                continue
            txt, _m = extract_text(fp)
            if not txt:
                continue
            if ext in {".html", ".htm"}:
                banco.extend(parse_banco(txt))
                continue
            bajo = fn.lower()
            if ext == ".pdf":
                for d in bold_spans(fp):
                    clave = d["term"].lower()
                    if clave not in vistas_negritas:
                        vistas_negritas.add(clave)
                        negritas.append(d)
            if any(k in bajo for k in ("examen", "evaluacion", "simulacro")):
                consignas = parse_consignas(txt)
                examenes.append(
                    {
                        "nombre": f"{nombre}/{fn}",
                        "tipo": "solucion" if "solucion" in bajo else "enunciado",
                        "texto": txt,
                        "consignas": consignas,
                    }
                )
                if "solucion" not in bajo:
                    actividades.extend(
                        {
                            "n": i,
                            "titulo": f"{fn[:60]}",
                            "consigna": c[:400],
                            "modelo": "",
                            "pauta": "",
                        }
                        for i, c in enumerate(consignas, 1)
                    )
            partes.append(txt)
            actividades.extend(parse_actividades(txt))
        joined = "\n\n".join(partes)
        if not joined.strip():
            continue
        topics.append(
            {
                "title": nombre,
                "path": ruta,
                "files": len(os.listdir(ruta)),
                "chars": len(joined),
                "text": joined,
                "resumen": " ".join(joined.split())[:800],
                "actividades": actividades,
                "banco": banco,
                "terms": [],
                "bold": negritas[:16],
                "definitions": _definitions(joined),
                "key_points": _key_points(joined),
                "summary": " ".join(joined.split())[:800],
            }
        )
    topics.sort(key=lambda t: t["title"])
    cuad = _parsear_cuadernillo(cuadernillo) if cuadernillo else {"textos": [], "examenes": []}
    return {
        "base": base,
        "exists": True,
        "topics": topics,
        "videos": videos_de_carpeta(base),
        "textos": cuad["textos"],
        "examenes": cuad["examenes"] + examenes,
    }


def carpeta_plana(carpeta: str) -> str:
    """Copia los archivos sueltos a una carpeta con un solo tema.

    Para «Ingresar contenido»: el escáner espera una subcarpeta por tema.
    """
    ext = TEXT_EXT | PDF_EXT | VIDEO_EXT | DOCX_EXT
    sueltos = [
        os.path.join(carpeta, f)
        for f in os.listdir(carpeta)
        if os.path.isfile(os.path.join(carpeta, f)) and os.path.splitext(f)[1].lower() in ext
    ]
    if not sueltos:
        return ""
    base = str(Path.home() / ".educ" / "archivos" / "contenido")
    shutil.rmtree(base, ignore_errors=True)
    tema = os.path.join(base, "01_Contenido")
    os.makedirs(tema, exist_ok=True)
    for f in sueltos:
        try:
            shutil.copy2(f, os.path.join(tema, os.path.basename(f)))
        except OSError:
            continue
    return base


def guardar_indice(indice: dict[str, Any], ruta: Path) -> None:
    """Guarda el índice de forma atómica."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(".json.tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(indice, fh, ensure_ascii=False)
    tmp.replace(ruta)


def cargar_indice(ruta: Path) -> dict[str, Any]:
    """Lee el índice; si no existe o está roto, devuelve vacío."""
    try:
        with ruta.open(encoding="utf-8") as fh:
            datos = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return {}
    return datos if isinstance(datos, dict) else {}
