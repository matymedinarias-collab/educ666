"""Tests del dominio por clase: se evalúa al completar y nunca baja."""

from __future__ import annotations

from pathlib import Path

from educ.core import dominio


def test_completar_da_cien() -> None:
    """Marcar la clase como hecha la deja en 100."""
    state = {}
    dominio.marcar_clase_completa(state, 3)
    assert dominio.dominio_de(state, 3) == 100


def test_el_dominio_nunca_baja() -> None:
    """Una clase completada no puede bajar por una nota baja."""
    state = {}
    dominio.marcar_clase_completa(state, 1)
    dominio.subir_dominio(state, 1, 20)
    assert dominio.dominio_de(state, 1) == 100


def test_subir_dominio_no_pasa_de_cien() -> None:
    """El dominio queda entre 0 y 100."""
    state = {}
    dominio.subir_dominio(state, 2, 999)
    assert dominio.dominio_de(state, 2) == 100
    dominio.subir_dominio(state, 2, -5)
    assert dominio.dominio_de(state, 2) == 100


def test_nota_alta_da_cien() -> None:
    """Una nota de 9 o más vale 100."""
    assert dominio.dominio_para_nota(9) == 100
    assert dominio.dominio_para_nota(10) == 100


def test_nota_media_es_proporcional() -> None:
    """Entre 5 y 9 el dominio va de 50 a 100."""
    assert dominio.dominio_para_nota(5) == 50
    assert dominio.dominio_para_nota(7) == 75


def test_nota_baja_da_poco() -> None:
    """Menos de 5 da menos de 50."""
    assert dominio.dominio_para_nota(0) == 0
    assert dominio.dominio_para_nota(2.5) == 25


def test_nota_invalida_no_revienta() -> None:
    """Una nota que no es número da 0."""
    assert dominio.dominio_para_nota("no es número") == 0


def test_dominio_total_promedia() -> None:
    """El total es el promedio de las clases dadas."""
    state = {}
    dominio.subir_dominio(state, 1, 100)
    dominio.subir_dominio(state, 2, 50)
    assert dominio.dominio_total(state, [1, 2]) == 75
    assert dominio.dominio_total(state, []) == 0


def test_migrar_dominio_empieza_en_cero() -> None:
    """El dominio viejo ya no se traspasa: arranca en 0."""
    filas = [
        {"topic": "P1_Intro", "domain": 80},
        {"topic": "P2_Tipos", "domain": 40},
    ]
    state = dominio.migrar_dominio({}, filas)
    assert state["clases"] == {}
    assert dominio.dominio_de(state, 1) == 0


def test_migrar_dominio_no_pisa_lo_ya_hecho() -> None:
    """Si ya hay dominio por clase, no se toca."""
    state = {"clases": {"1": 100}}
    assert dominio.migrar_dominio(state, [{"topic": "P1_Intro", "domain": 10}]) is state
    assert state["clases"]["1"] == 100


def test_migrar_dominio_con_filas_inexistentes() -> None:
    """Sin filas viejas, el dominio queda vacío (0)."""
    assert dominio.migrar_dominio({}, []) == {}


def test_dominio_de_clase_inexistente() -> None:
    """Una clase que nunca se tocó está en 0."""
    assert dominio.dominio_de({}, 7) == 0


def test_estado_anota_minutos(tmp_path: Path) -> None:
    """Anotar minutos suma XP y deja la sesión."""
    from educ.core import estado

    state = {}
    estado.registrar_sesion(state, "P1_Intro", 25)
    assert state["xp"] == 25
    assert state["sesiones"][0]["minutos"] == 25
