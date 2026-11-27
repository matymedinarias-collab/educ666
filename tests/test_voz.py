"""Tests del podcast hablado: nombre del audio y reutilización."""

from __future__ import annotations

from pathlib import Path

from educ.services import voz


def test_ruta_determinista(tmp_path: Path) -> None:
    """El mismo guion siempre cae en el mismo archivo."""
    a = voz.ruta_audio("hola", tmp_path)
    b = voz.ruta_audio("hola", tmp_path)
    c = voz.ruta_audio("otro", tmp_path)
    assert a == b
    assert a != c
    assert a.name.endswith(".mp3")


def test_sintetizar_vacio(tmp_path: Path) -> None:
    """Sin guion no hay audio, y el motivo lo dice."""
    for texto in ("", "   "):
        resultado = voz.sintetizar(texto, tmp_path)
        assert not resultado.ok
        assert resultado.ruta is None
        assert resultado.motivo


def test_sintetizar_reutiliza(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Si el archivo ya existe, no vuelve a sintetizar."""
    llamado = {"n": 0}

    async def falso(texto: str, ruta: Path) -> bool:
        llamado["n"] += 1
        ruta.write_bytes(b"x" * 2000)
        return True

    monkeypatch.setattr(voz, "_sintetizar", falso)
    primero = voz.sintetizar("guion", tmp_path)
    segundo = voz.sintetizar("guion", tmp_path)
    assert primero.ok and segundo.ok
    assert primero.ruta == segundo.ruta
    assert primero.rehecha is True
    assert segundo.rehecha is False
    assert llamado["n"] == 1


def test_sintetizar_sin_edge_tts(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Sin edge-tts devuelve un resultado con motivo, no revienta."""
    monkeypatch.setattr(voz, "_modulo_disponible", lambda: False)
    resultado = voz.sintetizar("guion", tmp_path)
    assert not resultado.ok
    assert resultado.ruta is None
    assert "edge-tts" in resultado.motivo


def test_sintetizar_reintenta(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Si falla, reintenta antes de rendirse."""
    llamado = {"n": 0}

    async def falla(texto: str, ruta: Path) -> bool:
        llamado["n"] += 1
        return False

    monkeypatch.setattr(voz, "_sintetizar", falla)
    resultado = voz.sintetizar("guion", tmp_path)
    assert not resultado.ok
    assert llamado["n"] == voz.INTENTOS


def test_reproducir_sin_mpv(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Si mpv no está, avisa en vez de romper."""
    monkeypatch.setattr("shutil.which", lambda cmd: None)
    assert voz.reproducir(tmp_path / "x.mp3") is False
