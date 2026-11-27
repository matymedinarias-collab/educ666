"""Tests del repaso de python: consigna y ejemplo sacados del apunte."""

from __future__ import annotations

from educ.services import material


def test_consigna_dice_el_tema() -> None:
    """La consigna nombra el tema sin el prefijo."""
    topic = {"title": "P11_Bucle_for", "key_points": []}
    assert "Bucle for" in material.consigna_python(topic)
    assert "P11" not in material.consigna_python(topic)


def test_consigna_trajo_los_puntos_clave() -> None:
    """Los puntos clave del apunte entran en la consigna."""
    topic = {"title": "P13_Funciones", "key_points": ["primero", "segundo"]}
    consigna = material.consigna_python(topic)
    assert "primero" in consigna
    assert "segundo" in consigna


def test_consigna_sin_titulo_no_revienta() -> None:
    """Sin tema, la consigna se las arregla."""
    assert "este tema" in material.consigna_python({})


def test_ejemplo_por_bloque_de_codigo() -> None:
    """Saca el primer bloque con su cerco."""
    topic = {"text": "intro\n```python\nprint('hola')\n```\n"}
    assert material.ejemplo_python(topic) == "print('hola')"


def test_ejemplo_por_prompt() -> None:
    """Si no hay bloques, junta las líneas con >>>."""
    topic = {"text": ">>> a = 1\n>>> print(a)\n"}
    assert material.ejemplo_python(topic) == ">>> a = 1\n>>> print(a)"


def test_ejemplo_vacio() -> None:
    """Sin código no inventa."""
    assert material.ejemplo_python({"text": "solo prosa"}) == ""
    assert material.ejemplo_python({}) == ""


def test_nombre_de_titulo() -> None:
    """Quita el prefijo y deja el nombre."""
    assert material.nombre_de_titulo("M4_Inecuaciones") == "Inecuaciones"
    assert material.nombre_de_titulo("P11_Bucle_for") == "Bucle for"
