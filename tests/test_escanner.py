"""Tests del escáner del cuadernillo: textos separados y consignas."""

from __future__ import annotations

from educ.services import escanner


def test_parsear_textos_separados() -> None:
    """Un PDF con varios textos se parte por el rótulo de cada uno."""
    txt = "TEXTO 1\n" + ("primero " * 60) + "\nTEXTO 2\n" + ("segundo " * 60)
    textos = escanner.parse_textos(txt)
    assert [t["num"] for t in textos] == [1, 2]
    assert textos[0]["nombre"].startswith("Texto 1")
    assert "primero" in textos[0]["texto"]
    assert "segundo" not in textos[0]["texto"]


def test_parsear_textos_ignora_bloques_cortos() -> None:
    """Un rótulo sin cuerpo no se convierte en texto."""
    assert escanner.parse_textos("TEXTO 1\ncorto\n") == []


def test_parsear_textos_con_titulo() -> None:
    """El título del rótulo va en el nombre."""
    txt = "TEXTO 3. La argumentación\n" + ("cuerpo " * 80)
    textos = escanner.parse_textos(txt)
    assert textos[0]["nombre"].startswith("Texto 3")
    assert "argumentación" in textos[0]["nombre"]


def test_parsear_textos_vacio() -> None:
    """Sin texto no hay nada que partir."""
    assert escanner.parse_textos("") == []


def test_consignas_por_numeracion() -> None:
    """Las consignas salen por la numeración del examen."""
    txt = "Enunciado\n1) " + ("explicá " * 20) + "\n2) " + ("resolvé " * 20)
    consignas = escanner.parse_consignas(txt)
    assert len(consignas) == 2
    assert consignas[0].startswith("explicá")


def test_consignas_por_bloque() -> None:
    """Si hay un bloque «Consignas», se usa ese."""
    txt = "Consignas\n\n" + ("punto uno " * 20) + "\n\n" + ("punto dos " * 20)
    consignas = escanner.parse_consignas(txt)
    assert len(consignas) == 2
    assert consignas[0].startswith("punto uno")
    assert consignas[1].startswith("punto dos")


def test_consignas_sin_duplicados() -> None:
    """La misma consigna no se repite."""
    una = "explicá " * 20
    assert escanner.parse_consignas(f"1) {una}\n2) {una}") == [una.strip()]
