"""Tests del registro de materias y del arranque del controlador."""

from __future__ import annotations

from pathlib import Path

import pytest

from educ.core import materias


def test_ruta_por_defecto_se_resuelve_al_llamar(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Parchear REGISTRO_PATH desvía también las llamadas sin ruta explícita."""
    real = materias.REGISTRO_PATH
    antes = len(materias.materias(real))
    monkeypatch.setattr(materias, "REGISTRO_PATH", tmp_path / "materias.json")
    assert materias.materias() == []
    materias.alta("historia", "Historia")
    assert [m.slug for m in materias.materias()] == ["historia"]
    assert len(materias.materias(real)) == antes


def test_alta_y_buscar(tmp_path: Path) -> None:
    """Se da de alta una materia y se la encuentra por slug."""
    ruta = tmp_path / "materias.json"
    materias.alta("python", "Python", "/tmp/py", "", ruta)
    mat = materias.buscar("python", ruta)
    assert mat is not None
    assert mat.nombre == "Python"
    assert mat.carpeta == "/tmp/py"
    assert [m.slug for m in materias.materias(ruta)] == ["python"]


def test_alta_no_duplica(tmp_path: Path) -> None:
    """Dar de alta dos veces la misma no la repite."""
    ruta = tmp_path / "materias.json"
    materias.alta("python", "Python", "/tmp/py", "", ruta)
    materias.alta("python", "Python 2", "/tmp/py2", "", ruta)
    assert len(materias.materias(ruta)) == 1
    assert materias.buscar("python", ruta).carpeta == "/tmp/py2"


def test_rutas_por_slug(tmp_path: Path) -> None:
    """El índice y el estado viven con el slug."""
    ruta = tmp_path / "materias.json"
    mat = materias.alta("seminario", "Seminario", "/tmp/s", "", ruta)
    assert mat.ruta_indice == materias.DATA_DIR / "seminario.json"
    assert mat.ruta_state == materias.DATA_DIR / "seminario-state.json"


def test_marcar_indice(tmp_path: Path) -> None:
    """Se anota si la materia ya está escaneada."""
    ruta = tmp_path / "materias.json"
    materias.alta("python", "Python", "/tmp/py", "", ruta)
    assert materias.buscar("python", ruta).indice is False
    materias.marcar_indice("python", True, ruta)
    assert materias.buscar("python", ruta).indice is True


def test_baja(tmp_path: Path) -> None:
    """Se saca del registro sin borrar sus datos."""
    ruta = tmp_path / "materias.json"
    materias.alta("python", "Python", "/tmp/py", "", ruta)
    materias.baja("python", ruta)
    assert materias.materias(ruta) == []
    assert (tmp_path / "materias.json").exists()


def test_registro_roto_no_revienta(tmp_path: Path) -> None:
    """Un registro corrupto se trata como vacío."""
    ruta = tmp_path / "materias.json"
    ruta.write_text("{ no es json", encoding="utf-8")
    assert materias.materias(ruta) == []
    assert materias.cargar_registro(ruta)["materias"] == []


def test_from_dict_ignora_desconocidos() -> None:
    """Las claves que no son del modelo no rompen."""
    mat = materias.Materia.from_dict(
        {"slug": "x", "nombre": "X", "carpeta": "/x", "cualquiera": 1}
    )
    assert mat.slug == "x"
    assert mat.extra.get("cualquiera") == 1


def test_sembrar_desde_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """La materia de la config vieja pasa al registro una sola vez."""
    import educ.core.materias as mod

    cfg = tmp_path / "config.json"
    cfg.write_text(
        '{"materia": "seminario", "carpeta": "/tmp/g", "cuadernillo": "/tmp/c"}',
        encoding="utf-8",
    )
    registro = tmp_path / "materias.json"
    monkeypatch.setenv("EDUC_CONFIG", str(cfg))
    primera = mod.sembrar_desde_config(registro)
    assert [m.slug for m in primera] == ["seminario"]
    assert [m.slug for m in mod.sembrar_desde_config(registro)] == ["seminario"]