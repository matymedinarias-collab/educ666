"""Corrección y explicaciones con IA, con varios proveedores.

La clave se lee de la config de la app, de la variable de entorno del
proveedor y por último de ``~/.hermes/.env``. Nunca se muestra en la UI.
"""

from __future__ import annotations

import base64
import json
import mimetypes
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Protocol

from educ.core.modelo import ResultadoCorreccion


class Proveedor(Protocol):
    """Lo que un proveedor de IA tiene que saber hacer."""

    def chat(self, prompt: str, max_tokens: int = 700) -> str: ...

    def chat_con_imagen(self, prompt: str, data_url: str) -> str: ...


@dataclass(frozen=True)
class Spec:
    """Datos de un proveedor: endpoint, variable de clave y modelos."""

    endpoint: str
    env: str | None
    modelos: tuple[str, ...]


PROVEEDORES: dict[str, Spec] = {
    "openrouter": Spec(
        endpoint="https://openrouter.ai/api/v1/chat/completions",
        env="OPENROUTER_API_KEY",
        modelos=(
            "nvidia/nemotron-3-ultra-550b-a55b:free",
            "inclusionai/ling-3.2-flash:free",
            "nvidia/nemotron-3.5-super-vl:free",
        ),
    ),
    "openai": Spec(
        endpoint="https://api.openai.com/v1/chat/completions",
        env="OPENAI_API_KEY",
        modelos=("gpt-4o-mini", "gpt-4o"),
    ),
    "anthropic": Spec(
        endpoint="https://api.anthropic.com/v1/messages",
        env="ANTHROPIC_API_KEY",
        modelos=("claude-sonnet-5", "claude-haiku-4-5-20251001"),
    ),
    "google": Spec(
        endpoint=(
            "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        ),
        env="GEMINI_API_KEY",
        modelos=("gemini-3-flash-preview", "gemini-3.8-flash", "gemini-2.5-flash"),
    ),
    "deepseek": Spec(
        endpoint="https://api.deepseek.com/chat/completions",
        env="DEEPSEEK_API_KEY",
        modelos=("deepseek-chat", "deepseek-reasoner"),
    ),
    "groq": Spec(
        endpoint="https://api.groq.com/openai/v1/chat/completions",
        env="GROQ_API_KEY",
        modelos=("llama-3.3-70b-versatile", "qwen-2.5-32b"),
    ),
    "ollama": Spec(
        endpoint="http://127.0.0.1:11434/api/chat",
        env=None,
        modelos=("llama3.2", "qwen2.5"),
    ),
}


class OpenAICompatible:
    """Proveedor con la forma de chat de OpenAI (la mayoría)."""

    def __init__(self, spec: Spec, clave: str, modelo: str) -> None:
        self._spec = spec
        self._clave = clave
        self._modelo = modelo

    def _cabeceras(self) -> dict[str, str]:
        if self._spec.endpoint.endswith("/v1/messages"):
            return {
                "x-api-key": self._clave,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            }
        return {
            "Authorization": f"Bearer {self._clave}",
            "Content-Type": "application/json",
        }

    def _cuerpo(self, prompt: str, max_tokens: int) -> bytes:
        return json.dumps(
            {
                "model": self._modelo,
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": max_tokens,
                "temperature": 0.3,
            }
        ).encode("utf-8")

    def _llamar(self, prompt: str, max_tokens: int) -> str:
        if not self._clave:
            raise RuntimeError("falta la clave")
        req = urllib.request.Request(
            self._spec.endpoint,
            data=self._cuerpo(prompt, max_tokens),
            headers=self._cabeceras(),
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=90) as resp:
            datos: dict[str, Any] = json.loads(resp.read().decode("utf-8"))
        if "error" in datos:
            raise RuntimeError(str(datos["error"])[:200])
        mensaje = (datos.get("choices") or [{}])[0].get("message", {})
        return mensaje.get("content") or mensaje.get("reasoning") or ""

    def chat(self, prompt: str, max_tokens: int = 700) -> str:
        """Una llamada de texto."""
        return self._llamar(prompt, max_tokens)

    def chat_con_imagen(self, prompt: str, data_url: str) -> str:
        """Una llamada con texto e imagen (base64)."""
        cuerpo = json.dumps(
            {
                "model": self._modelo,
                "messages": [
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": prompt},
                            {"type": "image_url", "image_url": {"url": data_url}},
                        ],
                    }
                ],
                "max_tokens": 2000,
                "temperature": 0.3,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            self._spec.endpoint, data=cuerpo, headers=self._cabeceras(), method="POST"
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            datos = json.loads(resp.read().decode("utf-8"))
        if "error" in datos:
            raise RuntimeError(str(datos["error"])[:200])
        mensaje = (datos.get("choices") or [{}])[0].get("message", {})
        return mensaje.get("content") or mensaje.get("reasoning") or ""


class Gemini:
    """Proveedor de Google: distinto endpoint y distinto cuerpo."""

    def __init__(self, spec: Spec, clave: str, modelo: str) -> None:
        self._spec = spec
        self._clave = clave
        self._modelo = modelo

    def _url(self) -> str:
        return self._spec.endpoint.format(model=self._modelo) + f"?key={self._clave}"

    def chat(self, prompt: str, max_tokens: int = 700) -> str:
        """Una llamada de texto."""
        cuerpo = json.dumps(
            {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": 0.3,
                    "maxOutputTokens": max_tokens,
                    "thinkingConfig": {"thinkingBudget": 0},
                },
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            self._url(), data=cuerpo, headers={"Content-Type": "application/json"}, method="POST"
        )
        with urllib.request.urlopen(req, timeout=90) as resp:
            datos = json.loads(resp.read().decode("utf-8"))
        candidatos = datos.get("candidates") or []
        if not candidatos:
            raise RuntimeError(str(datos.get("error", "respuesta vacía"))[:200])
        partes = candidatos[0].get("content", {}).get("parts", [])
        return "".join(p.get("text", "") for p in partes)

    def chat_con_imagen(self, prompt: str, data_url: str) -> str:
        """Google usa ``inline_data`` en vez de ``image_url``."""
        mime, _, b64 = data_url.partition("base64,")
        cuerpo = json.dumps(
            {
                "contents": [
                    {
                        "parts": [
                            {"text": prompt},
                            {"inline_data": {"mime_type": mime.rstrip(";"), "data": b64}},
                        ]
                    }
                ],
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            self._url(), data=cuerpo, headers={"Content-Type": "application/json"}, method="POST"
        )
        with urllib.request.urlopen(req, timeout=120) as resp:
            datos = json.loads(resp.read().decode("utf-8"))
        candidatos = datos.get("candidates") or []
        if not candidatos:
            raise RuntimeError(str(datos.get("error", "sin respuesta"))[:200])
        partes = candidatos[0].get("content", {}).get("parts", [])
        return "".join(p.get("text", "") for p in partes)


class Ollama:
    """Modelo local, sin clave."""

    def __init__(self, spec: Spec, clave: str, modelo: str) -> None:
        self._spec = spec
        self._modelo = modelo

    def _post(self, cuerpo: dict[str, Any], timeout: int) -> str:
        req = urllib.request.Request(
            self._spec.endpoint,
            data=json.dumps(cuerpo).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            datos: dict[str, Any] = json.loads(resp.read().decode("utf-8"))
        mensaje = datos.get("message") or {}
        return str(mensaje.get("content") or "")

    def chat(self, prompt: str, max_tokens: int = 700) -> str:
        """Una llamada de texto."""
        return self._post(
            {
                "model": self._modelo,
                "messages": [{"role": "user", "content": prompt}],
                "stream": False,
            },
            180,
        )

    def chat_con_imagen(self, prompt: str, data_url: str) -> str:
        """Ollama con imagen: requiere un modelo con visión."""
        _mime, _, b64 = data_url.partition("base64,")
        return self._post(
            {
                "model": self._modelo,
                "messages": [{"role": "user", "content": prompt, "images": [b64]}],
                "stream": False,
            },
            300,
        )


def clave_de(proveedor: str, clave_config: str = "") -> str:
    """Clave del proveedor: config, entorno y por último ~/.hermes/.env."""
    if clave_config:
        return clave_config
    spec = PROVEEDORES.get(proveedor)
    if spec and spec.env and os.environ.get(spec.env):
        return os.environ[spec.env]
    if spec and spec.env:
        ruta = os.path.expanduser("~/.hermes/.env")
        try:
            with open(ruta, encoding="utf-8") as fh:
                for linea in fh:
                    if linea.startswith(spec.env + "="):
                        valor = linea.split("=", 1)[1].strip().strip('"').strip("'")
                        if valor:
                            return valor
        except OSError:
            pass
    return ""


def crear_proveedor(
    proveedor: str,
    modelo: str = "",
    clave: str = "",
) -> Proveedor:
    """Construye el cliente del proveedor pedido."""
    spec = PROVEEDORES.get(proveedor)
    if spec is None:
        raise ValueError(f"proveedor desconocido: {proveedor}")
    modelo = modelo or spec.modelos[0]
    clave = clave_de(proveedor, clave)
    if proveedor == "google":
        return Gemini(spec, clave, modelo)
    if proveedor == "ollama":
        return Ollama(spec, clave, modelo)
    return OpenAICompatible(spec, clave, modelo)


def parsear_correccion(txt: str) -> ResultadoCorreccion | None:
    """Interpreta la salida del modelo: NOTA, ERRORES, FALTANTES, COMENTARIO."""
    if not txt:
        return None

    def bloque(nombre: str, siguiente: str) -> str:
        m = re.search(nombre + r"\s*:\s*(.*?)(?:\n\s*" + siguiente + r"\s*:|$)", txt, re.I | re.S)
        return " ".join(m.group(1).split()) if m else ""

    nota = None
    m = re.search(r"NOTA\s*:\s*(-?\d{1,3})\s*/\s*10", txt, re.I)
    if m:
        nota = int(m.group(1))
    else:
        m2 = re.search(r"(-?\d{1,3})\s*/\s*10", txt)
        if m2:
            nota = int(m2.group(1))
    if nota is None:
        return None
    return ResultadoCorreccion(
        nota=max(0, min(10, nota)),
        errores=bloque("ERRORES", "FALTANTES"),
        faltantes=bloque("FALTANTES", "COMENTARIO"),
        comentario=bloque("COMENTARIO", "NOTA"),
    )


PROMPT_CORRECCION = (
    "Sos un profesor de la materia «{materia}». Corregís con criterio "
    "académico pero con cercanía: "
    "señalás errores concretos, lo que falta y un comentario que ayude a "
    "mejorar.\n\nCONSIGNA:\n{consigna}\n\n"
    "MODELO DE RESOLUCIÓN (referencia, no verdad absoluta):\n{modelo}\n\n"
    "RESPUESTA DEL ESTUDIANTE:\n{respuesta}\n\n"
    "Respondé SOLO con estas cuatro líneas, sin nada más:\n"
    "NOTA: X/10\nERRORES: ...\nFALTANTES: ...\nCOMENTARIO: ..."
)


def corregir(
    consigna: str,
    respuesta: str,
    materia: str = "",
    modelo_referencia: str = "",
    proveedor: str = "openrouter",
    clave: str = "",
    modelo: str = "",
) -> ResultadoCorreccion | None:
    """Corrige una respuesta escrita. Prueba el modelo y si falla, los demás."""
    prompt = PROMPT_CORRECCION.format(
        materia=materia or "la materia",
        consigna=consigna,
        modelo=modelo_referencia or "(no hay modelo)",
        respuesta=respuesta,
    )
    candidatos = [modelo] if modelo else []
    candidatos += [m for m in PROVEEDORES[proveedor].modelos if m != modelo]
    for cand in candidatos:
        try:
            cliente = crear_proveedor(proveedor, cand, clave)
            parsed = parsear_correccion(cliente.chat(prompt))
        except (urllib.error.URLError, RuntimeError, OSError):
            continue
        if parsed is not None:
            return ResultadoCorreccion(
                nota=parsed.nota,
                errores=parsed.errores,
                faltantes=parsed.faltantes,
                comentario=parsed.comentario,
                modelo=cand,
            )
    return None


def corregir_imagen(
    ruta: str,
    materia: str = "",
    proveedor: str = "openrouter",
    clave: str = "",
) -> ResultadoCorreccion | None:
    """Corrige una foto de una cuenta con un modelo con visión."""
    try:
        with open(ruta, "rb") as fh:
            datos = fh.read()
    except OSError as exc:
        raise RuntimeError(f"no se pudo leer la imagen: {exc}") from exc
    mime = mimetypes.guess_type(ruta)[0] or "image/png"
    data_url = f"data:{mime};base64," + base64.b64encode(datos).decode("ascii")
    prompt = (
        f"Sos un profesor de «{materia}». El estudiante mandó una foto de su "
        "resolución. Decile si está bien, qué está mal y cómo mejorar.\n\n"
        "Respondé SOLO con estas líneas:\n"
        "NOTA: X/10\nERRORES: ...\nFALTANTES: ...\nCOMENTARIO: ..."
    )
    for cand in PROVEEDORES[proveedor].modelos:
        try:
            cliente = crear_proveedor(proveedor, cand, clave)
            parsed = parsear_correccion(cliente.chat_con_imagen(prompt, data_url))
        except (urllib.error.URLError, RuntimeError, OSError):
            continue
        if parsed is not None:
            return ResultadoCorreccion(
                nota=parsed.nota,
                errores=parsed.errores,
                faltantes=parsed.faltantes,
                comentario=parsed.comentario,
                modelo=cand,
            )
    return None


def resumen_tema(
    tema: str,
    materia: str = "",
    proveedor: str = "openrouter",
    clave: str = "",
) -> str:
    """Explicación sencilla de un tema, para la tarjeta de comprensión."""
    prompt = (
        "Explicá el tema en español, para un estudiante del curso, en 4 a 6 "
        "líneas y con palabras sencillas. Sin títulos ni viñetas.\n\n"
        f"TEMA: {tema}\nMATERIA: {materia}"
    )
    for cand in PROVEEDORES[proveedor].modelos:
        try:
            cliente = crear_proveedor(proveedor, cand, clave)
            txt = cliente.chat(prompt, max_tokens=400)
        except (urllib.error.URLError, RuntimeError, OSError):
            continue
        if txt and txt.strip():
            return " ".join(txt.split())
    return ""


def corregir_actividades(
    items: list[dict[str, str]],
    materia: str = "",
    tema: str = "",
    proveedor: str = "openrouter",
    clave: str = "",
    modelo: str = "",
) -> dict[int, ResultadoCorreccion]:
    """Corrige varias actividades de una vez. Devuelve `{n: corrección}`."""
    if not items:
        return {}
    bloques = []
    for it in items:
        bloques.append(
            f"ACTIVIDAD {it.get('n', '?')}\n"
            f"CONSIGNA: {it.get('consigna', '')}\n"
            f"MODELO: {it.get('modelo', '(no hay modelo)')}\n"
            f"RESPUESTA: {it.get('respuesta', '(sin respuesta)')}"
        )
    prompt = (
        f"Sos un profesor de «{materia or 'la materia'}». Corregí las "
        f"actividades del tema «{tema}». Usá el modelo como referencia, no "
        "como verdad absoluta: si la respuesta del estudiante es correcta "
        "aunque esté escrita de otra forma, reconocela.\n"
        "Respondé UNA línea por actividad, sin nada más, con este formato:\n"
        "ACTIVIDAD n | NOTA: X/10 | COMENTARIO: una frase concreta\n\n"
        + "\n\n".join(bloques)
    )
    candidatos = [modelo] if modelo else list(PROVEEDORES[proveedor].modelos[:2])
    for cand in candidatos:
        try:
            cliente = crear_proveedor(proveedor, cand, clave)
            txt = cliente.chat(prompt, max_tokens=1200)
        except (urllib.error.URLError, RuntimeError, OSError, ValueError):
            continue
        corregidas = parsear_actividades(txt or "")
        if corregidas:
            return corregidas
    return {}


def parsear_actividades(txt: str) -> dict[int, ResultadoCorreccion]:
    """Lee las líneas ACTIVIDAD n | NOTA: x/10 | COMENTARIO: ..."""
    out: dict[int, ResultadoCorreccion] = {}
    for linea in (txt or "").splitlines():
        m = re.match(
            r"^\s*ACTIVIDAD\s*(\d{1,3})\s*\|\s*NOTA\s*:\s*(\d{1,3})\s*/\s*10"
            r"\s*\|\s*COMENTARIO\s*:\s*(.+)$",
            linea,
            re.I,
        )
        if m is None:
            continue
        out[int(m.group(1))] = ResultadoCorreccion(
            nota=max(0, min(10, int(m.group(2)))),
            comentario=" ".join(m.group(3).split())[:300],
        )
    return out


def probar(proveedor: str, modelo: str, clave: str = "") -> tuple[bool, str]:
    """Prueba una llamada corta. Respuesta vacía cuenta como falla."""
    try:
        cliente = crear_proveedor(proveedor, modelo, clave)
        txt = (cliente.chat("Respondé solo: OK", max_tokens=64) or "").strip()
    except urllib.error.HTTPError as exc:
        return False, f"HTTP {exc.code}: {exc.reason}"
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)[:120]
    if not txt:
        return False, "respuesta vacía (el modelo no contesta)"
    return True, txt[:60]
