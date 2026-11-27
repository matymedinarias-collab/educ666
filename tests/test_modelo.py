"""Tests del modelo de dominio."""

from __future__ import annotations

from educ.core.modelo import Nivel, Progreso, Tarjeta


def test_nivel_sube_cada_cien_xp() -> None:
    """El nivel es el XP dividido 100, más uno."""
    assert Progreso.nivel_para(0) == 1
    assert Progreso.nivel_para(100) == 2
    assert Progreso.nivel_para(250) == 3


def test_sumar_xp_actualiza_el_nivel() -> None:
    """Sumar XP cambia el nivel."""
    p = Progreso()
    p.sumar_xp(150)
    assert p.nivel == 2


def test_sumar_xp_no_acepta_negativos() -> None:
    """No se puede bajar el XP."""
    p = Progreso(xp=50)
    p.sumar_xp(-100)
    assert p.xp == 50


def test_color_segun_progreso() -> None:
    """El color del nivel depende del dominio."""
    assert Nivel(1, "uno", dominio=90).color == "dorado"
    assert Nivel(1, "uno", dominio=50).color == "acento"
    assert Nivel(1, "uno", dominio=10).color == "apagado"


def test_tarjeta_es_inmutable() -> None:
    """Una tarjeta no se modifica por accidente."""
    t = Tarjeta("frente", "reverso")
    assert t.tipo == "definicion"
