"""Voz del podcast y de las explicaciones, con edge-tts.

El podcast es una charla: cada turno se sintetiza con la voz fija de su
personaje (Tomas para el profesor, Elena para la estudiante) y se unen con
ffmpeg, con una pausa breve entre turnos para que se note el relevo. Todo
queda en disco para no pagar la síntesis dos veces.

edge-tts depende de internet y falla de muchas maneras (sin red, servicio
caído, timeout). Por eso: se reintenta, se distingue «ya estaba» de «recién
hecho» y se devuelve el motivo cuando no se pudo.
"""

from __future__ import annotations

import asyncio
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

AUDIO_DIR = Path.home() / ".educ" / "archivos" / "audio"
VOZ = "es-AR-ElenaNeural"
VOZ_PROFESOR = "es-AR-TomasNeural"
VOZ_ESTUDIANTE = "es-AR-ElenaNeural"
HABLANTES = {"Profesor": VOZ_PROFESOR, "Estudiante": VOZ_ESTUDIANTE}
INTENTOS = 3
TIMEOUT = 40


class ResultadoVoz:
    """Lo que pasó al pedir el audio: lista, recién hecha o el motivo del fallo."""

    def __init__(self, ruta: Path | None, motivo: str = "", rehecha: bool = False) -> None:
        self.ruta = ruta
        self.motivo = motivo
        self.rehecha = rehecha

    @property
    def ok(self) -> bool:
        """Si hay audio usable."""
        return self.ruta is not None


def ruta_audio(texto: str, directorio: Path = AUDIO_DIR, voz: str = VOZ) -> Path:
    """El archivo de audio de un guion, si ya se generó."""
    clave = hashlib.sha1(f"{voz}|{texto}".encode()).hexdigest()[:16]
    return directorio / f"guion-{clave}.mp3"


def _util(ruta: Path) -> bool:
    """Dice si el archivo sirve (existe y pesa más que una cabecera vacía)."""
    try:
        return ruta.exists() and ruta.stat().st_size > 1000
    except OSError:
        return False


async def _sintetizar_voz(texto: str, ruta: Path, voz: str) -> bool:
    try:
        import edge_tts
    except ImportError:
        return False
    try:
        comunicar = edge_tts.Communicate(texto, voz)
        await asyncio.wait_for(comunicar.save(str(ruta)), timeout=TIMEOUT)
    except Exception:  # noqa: BLE001 - edge-tts falla de muchas maneras
        return False
    return _util(ruta)


async def _sintetizar(texto: str, ruta: Path) -> bool:
    """Voz por defecto (una sola voz, para explicaciones y compatibilidad)."""
    return await _sintetizar_voz(texto, ruta, VOZ)


def _modulo_disponible() -> bool:
    """Dice si edge_tts se puede importar, sin importarlo todavía."""
    try:
        import importlib.util

        return importlib.util.find_spec("edge_tts") is not None
    except (ImportError, ValueError):
        return False


def sintetizar(
    texto: str, directorio: Path = AUDIO_DIR, voz: str = VOZ
) -> ResultadoVoz:
    """Genera (o reutiliza) el MP3 de un texto, con reintentos."""
    if not texto.strip():
        return ResultadoVoz(None, "el guion está vacío")
    try:
        directorio.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return ResultadoVoz(None, f"no pude crear la carpeta de audio: {exc}")
    ruta = ruta_audio(texto, directorio, voz)
    if _util(ruta):
        return ResultadoVoz(ruta)
    if not _modulo_disponible():
        return ResultadoVoz(None, "edge-tts no está instalado")
    for _intento in range(INTENTOS):
        try:
            if voz == VOZ:
                ok = asyncio.run(_sintetizar(texto, ruta))
            else:
                ok = asyncio.run(_sintetizar_voz(texto, ruta, voz))
        except RuntimeError as exc:
            return ResultadoVoz(None, f"no pude sintetizar: {exc}")
        if ok:
            return ResultadoVoz(ruta, rehecha=True)
    return ResultadoVoz(None, "edge-tts no respondió (¿hay internet?)")


def _silencio(directorio: Path) -> Path | None:
    """Medio segundo mudo para separar los turnos de la charla."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return None
    ruta = directorio / "silencio-turno.mp3"
    if _util(ruta):
        return ruta
    try:
        subprocess.run(
            [
                ffmpeg, "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
                "-t", "0.18", "-c:a", "libmp3lame", "-b:a", "48k", str(ruta),
            ],
            check=True, capture_output=True, timeout=30,
        )
    except (subprocess.SubprocessError, OSError):
        return None
    return ruta if _util(ruta) else None


def _unir(partes: list[Path], salida: Path) -> bool:
    """Une los turnos en un solo MP3, con una pausa corta entre ellos."""
    ffmpeg = shutil.which("ffmpeg")
    pausa = _silencio(salida.parent)
    if not ffmpeg or pausa is None:
        return False
    lista = salida.parent / f"lista-{salida.stem}.txt"
    try:
        with open(lista, "w", encoding="utf-8") as fh:
            for i, parte in enumerate(partes):
                fh.write(f"file '{parte.resolve()}'\n")
                if i < len(partes) - 1:
                    fh.write(f"file '{pausa.resolve()}'\n")
        subprocess.run(
            [
                ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(lista),
                "-c:a", "libmp3lame", "-b:a", "64k", "-ac", "1", "-ar", "24000",
                str(salida),
            ],
            check=True, capture_output=True, timeout=120,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return _util(salida)


def sintetizar_conversacion(
    turnos: list[dict[str, Any]], directorio: Path = AUDIO_DIR, forzar: bool = False
) -> ResultadoVoz:
    """Sintetiza el podcast en dos voces y devuelve un único MP3."""
    texto = "\n".join(
        f"{t.get('hablante', '')}: {t.get('texto', '')}" for t in turnos
    )
    if not texto.strip():
        return ResultadoVoz(None, "el guion está vacío")
    try:
        directorio.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return ResultadoVoz(None, f"no pude crear la carpeta de audio: {exc}")
    ruta = ruta_audio("charla|" + texto, directorio)
    if _util(ruta) and not forzar:
        return ResultadoVoz(ruta)
    if not _modulo_disponible():
        return ResultadoVoz(None, "edge-tts no está instalado")

    temporal = directorio / f"tmp-{ruta.stem}"
    try:
        temporal.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return ResultadoVoz(None, f"no pude crear la carpeta de audio: {exc}")
    partes: list[Path] = []
    for i, turno in enumerate(turnos):
        linea = " ".join(str(turno.get("texto", "") or "").split())
        if not linea:
            continue
        voz = HABLANTES.get(str(turno.get("hablante", "")), VOZ_PROFESOR)
        archivo = temporal / f"{i:02d}.mp3"
        if forzar or not _util(archivo):
            for _intento in range(INTENTOS):
                try:
                    ok = asyncio.run(_sintetizar_voz(linea, archivo, voz))
                except RuntimeError:
                    ok = False
                if ok:
                    break
            else:
                return ResultadoVoz(None, "edge-tts no respondió (¿hay internet?)")
        partes.append(archivo)
    if not partes:
        return ResultadoVoz(None, "el guion no tiene texto")
    if not _unir(partes, ruta):
        return ResultadoVoz(None, "no pude unir las voces (¿está ffmpeg?)")
    return ResultadoVoz(ruta, rehecha=True)


def reproducir(ruta: Path) -> bool:
    """Abre el audio con el reproductor del sistema."""
    if not shutil.which("mpv"):
        return False
    reproductor = [sys.executable, "-m", "educ.services.reproducir", str(ruta)]
    try:
        subprocess.Popen(reproductor)
    except OSError:
        return False
    return True
