"""Tests de la generación de tarjetas."""

from __future__ import annotations

from educ.services import material


def _topic(definiciones: list[dict[str, str]], puntos: list[str] | None = None) -> dict:
    return {
        "title": "02_MODULO_2",
        "definitions": definiciones,
        "key_points": puntos or [],
        "text": "",
    }


def test_definiciones_utiles_descarta_ruido_del_escanner() -> None:
    """Los ejercicios y la charla de una transcripción no son definiciones."""
    topic = {
        "bold": [
            {
                "term": "Cohesión",
                "definition": "son las marcas visibles que unen las oraciones del texto",
            },
            {"term": "Ejercicio 4", "definition": "a) Conmutativa b) Asociativa c) Neutro"},
        ],
        "definitions": [
            {
                "term": "Explicamos",
                "definition": "de dos horas y media es porque es el más rápido, si otro tarda siete es",
            },
            {
                "term": "Paratexto",
                "definition": "todo elemento que acompaña al texto y orienta su lectura",
            },
        ],
    }
    terminos = [d["term"] for d in material.definiciones_utiles(topic)]
    assert "Cohesión" in terminos
    assert "Paratexto" in terminos
    assert "Ejercicio 4" not in terminos
    assert "Explicamos" not in terminos


def test_tarjetas_prioriza_contenido_de_examen() -> None:
    """Paratexto y cohesión salen antes que el resto de los conceptos."""
    topic = _topic(
        [
            {"term": "Cátedra", "definition": "una forma de enseñar que cambia con la cultura"},
            {"term": "Paratexto", "definition": "todo elemento que acompaña al texto"},
            {"term": "Cohesión", "definition": "las marcas visibles que unen las oraciones"},
        ]
    )
    tarjetas = material.tarjetas(topic)
    terminos = [t.termino for t in tarjetas]
    assert "Paratexto" in terminos
    assert "Cohesión" in terminos
    # los de examen aparecen antes que la Cátedra
    assert terminos.index("Paratexto") < terminos.index("Cátedra")
    assert terminos.index("Cohesión") < terminos.index("Cátedra")


def test_tarjetas_sacan_ruido_de_transcripcion() -> None:
    """Palabras sueltas de una transcripción no son conceptos."""
    topic = _topic(
        [
            {"term": "Explicamos", "definition": "verbo de la transcripción"},
            {"term": "Función", "definition": "relación entre dos conjuntos"},
        ]
    )
    terminos = {t.termino for t in material.tarjetas(topic)}
    assert "Explicamos" not in terminos
    assert "Función" in terminos


def test_tarjetas_van_en_los_dos_sentidos() -> None:
    """Cada concepto clave sale como definición y como al revés."""
    topic = _topic([{"term": "Texto", "definition": "unidad comunicativa con sentido pleno"}])
    tarjetas = material.tarjetas(topic)
    tipos = {t.tipo for t in tarjetas}
    assert "definicion" in tipos
    assert "alreves" in tipos


def test_nombre_de_titulo() -> None:
    """Saca el nombre limpio del título del tema."""
    assert material.nombre_de_titulo("M4_Inecuaciones") == "Inecuaciones"
    assert material.nombre_de_titulo("P11_Bucle_for") == "Bucle for"
    assert material.nombre_de_titulo("") == ""


def test_tarjetas_formulas_usan_el_nombre_del_tema() -> None:
    """La fórmula se muestra y el reverso es el nombre del tema."""
    topic = {"title": "M4_Inecuaciones", "key_points": ["2x + 4 < 10"]}
    tarjetas = material.tarjetas_formulas(topic)
    assert tarjetas[0].frente == "2x + 4 < 10"
    assert tarjetas[0].reverso == "Inecuaciones"


def test_normalizar_saca_tildes() -> None:
    """Compara sin tildes para no fallar por acentos."""
    assert material.normalizar("Cohesión") == "cohesion"
    assert material.normalizar("  Texto ") == "texto"
