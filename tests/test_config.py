"""Tests de la config y del estado."""

from __future__ import annotations

from pathlib import Path

from educ.core import estado
from educ.core.config import Config, cargar, guardar


def test_config_redondea_a_los_campos_conocidos(tmp_path: Path) -> None:
    """Una clave desconocida no rompe la carga."""
    ruta = tmp_path / "config.json"
    ruta.write_text('{"proveedor": "openai", "raro": 1}', encoding="utf-8")
    cfg = cargar(ruta)
    assert cfg.proveedor == "openai"
    assert cfg.extra == {"raro": 1}


def test_config_rota_devuelve_la_de_fabrica(tmp_path: Path) -> None:
    """Si el JSON está roto, no explota."""
    ruta = tmp_path / "config.json"
    ruta.write_text("{ no es json", encoding="utf-8")
    assert cargar(ruta).proveedor == "openrouter"


def test_guardar_deja_permisos_cerrados(tmp_path: Path) -> None:
    """La clave no debe quedar legible por cualquiera."""
    ruta = tmp_path / "config.json"
    guardar(Config(clave="secreta"), ruta)
    assert ruta.read_text(encoding="utf-8")
    assert ruta.stat().st_mode & 0o077 == 0


def test_registrar_sesion_suma_xp() -> None:
    """Anotar una sesión suma XP al estado."""
    state: dict = {}
    estado.registrar_sesion(state, "Tema 1", 25)
    assert state["xp"] == 25
    assert state["sesiones"][0]["tema"] == "Tema 1"
