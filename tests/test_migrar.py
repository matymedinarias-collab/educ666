"""Tests de la migración del progreso de Astra PC a educ."""

from __future__ import annotations

import json
from pathlib import Path

from educ.core import migrar


def _viejo(tmp_path: Path, slug: str, datos: dict) -> Path:
    carpeta = tmp_path / slug
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "state.json").write_text(json.dumps(datos), encoding="utf-8")
    return tmp_path


def test_migra_topics_y_spaced(tmp_path: Path) -> None:
    """Los temas con porcentaje pasan a filas y los repasos se conservan."""
    viejo = _viejo(
        tmp_path,
        "seminario",
        {
            "xp": 250,
            "topics": [
                {"title": "00_GUIA", "pct": 50},
                {"title": "01_MODULO_1", "pct": 80},
            ],
            "spaced": [{"topic": "01_MODULO_1", "stage": 2, "due": 123.0, "bien": True}],
        },
    )
    nuevo = migrar.migrar_uno("seminario", {}, viejo)
    assert nuevo["migrado_de"] == "astra-pc"
    assert nuevo["xp"] == 250
    assert nuevo["nivel"] == 3  # 250 // 100 + 1
    assert [f["topic"] for f in nuevo["rows"]] == ["00_GUIA", "01_MODULO_1"]
    assert nuevo["rows"][1]["domain"] == 80
    assert nuevo["repasos"][0]["stage"] == 2


def test_no_pisa_lo_que_ya_tiene_rows(tmp_path: Path) -> None:
    """Si educ ya tiene filas, no toca nada."""
    viejo = _viejo(tmp_path, "python", {"topics": [{"title": "P1", "pct": 90}]})
    propio = {"rows": [{"topic": "mio", "domain": 10, "minutes": 0}]}
    assert migrar.migrar_uno("python", propio, viejo) is propio
    assert propio["rows"] == [{"topic": "mio", "domain": 10, "minutes": 0}]
    assert "migrado_de" not in propio


def test_materia_sin_estado_viejo(tmp_path: Path) -> None:
    """Sin estado viejo, el estado nuevo queda igual."""
    vacio = {"xp": 0}
    assert migrar.migrar_uno("nueva", vacio, tmp_path) == {"xp": 0}


def test_estado_viejo_roto(tmp_path: Path) -> None:
    """Un state.json corrupto no rompe la migración."""
    carpeta = tmp_path / "rota"
    carpeta.mkdir(parents=True)
    (carpeta / "state.json").write_text("{ no es json", encoding="utf-8")
    assert migrar.migrar_uno("rota", {}, tmp_path) == {}


def test_porcentaje_se_limita(tmp_path: Path) -> None:
    """El dominio queda entre 0 y 100."""
    viejo = _viejo(
        tmp_path,
        "matematica",
        {"topics": [{"title": "A", "pct": 999}, {"title": "B", "pct": -5}]},
    )
    nuevo = migrar.migrar_uno("matematica", {}, viejo)
    dominios = {f["topic"]: f["domain"] for f in nuevo["rows"]}
    assert dominios["A"] == 100
    assert dominios["B"] == 0


def test_migrar_todos_no_guarda_si_se_pide(tmp_path: Path) -> None:
    """Migra todas las materias pasadas sin escribir disco."""
    _viejo(tmp_path, "seminario", {"topics": [{"title": "T", "pct": 40}]})
    estados = {"seminario": {}, "otra": {}}
    out = migrar.migrar_todos(estados, tmp_path, guardar=False)
    assert out["seminario"]["rows"][0]["domain"] == 40
    assert out["otra"] == {}