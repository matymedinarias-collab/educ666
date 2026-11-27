"""Tests de las preguntas de verificación."""

from __future__ import annotations

import random

from educ.core import preguntas


def _tema() -> dict:
    return {
        "title": "P1_Intro",
        "definitions": [
            {"term": "Variable", "definition": "un nombre que guarda un valor en memoria"},
            {"term": "Funcion", "definition": "un bloque de código con un nombre y parámetros"},
        ],
        "key_points": [
            "Una variable guarda un valor que cambia solo cuando se lo asigna de nuevo"
        ],
        "text": "variable funcion asignar valor memoria",
    }


def test_preguntas_del_tema() -> None:
    """Sacan preguntas del material del tema."""
    ps = preguntas.preguntas_del_tema(_tema(), random.Random("x"))
    assert ps
    for p in ps:
        assert p["pregunta"]
        assert p["correcta"]
        assert p["correcta"] in p["opciones"]
        assert len(p["opciones"]) >= 2


def test_preguntas_son_deterministas() -> None:
    """Con la misma semilla salen las mismas preguntas."""
    a = preguntas.preguntas_del_tema(_tema(), random.Random("x"))
    b = preguntas.preguntas_del_tema(_tema(), random.Random("x"))
    assert [p["pregunta"] for p in a] == [p["pregunta"] for p in b]


def test_preguntas_sin_tema() -> None:
    """Un tema vacío no da preguntas."""
    assert preguntas.preguntas_del_tema({"title": "T"}, random.Random("x")) == []


def test_nota_de_respuestas() -> None:
    """La nota va de 0 a 10 según cuántas fueron bien."""
    assert preguntas.nota_de([]) == 0
    assert preguntas.nota_de([True, True, True]) == 10
    assert preguntas.nota_de([True, False]) == 5


def test_opciones_no_repite() -> None:
    """Las opciones no se repiten."""
    ps = preguntas.preguntas_del_tema(_tema(), random.Random("x"))
    for p in ps:
        assert len(set(p["opciones"])) == len(p["opciones"])


def test_preguntas_descartan_palabras_vacias() -> None:
    """Las palabras vacías no se usan como concepto."""
    tema = {
        "title": "T",
        "definitions": [
            {"term": "Tema", "definition": "una palabra que no sirve para nada"},
            {"term": "Contraseña", "definition": "otra palabra que tampoco sirve"},
        ],
        "key_points": [],
        "text": "",
    }
    assert preguntas.preguntas_del_tema(tema, random.Random("x")) == []
