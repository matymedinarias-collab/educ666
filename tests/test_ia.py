"""Tests del parseo de la corrección y de la comparación local."""

from __future__ import annotations

from pathlib import Path

import pytest

from educ.services import ia, material


def test_parsear_correccion_bien() -> None:
    """Interpreta las cuatro líneas del modelo."""
    txt = "NOTA: 7/10\nERRORES: falta un conector\nFALTANTES: la conclusión\nCOMENTARIO: vas bien"
    res = ia.parsear_correccion(txt)
    assert res is not None
    assert res.nota == 7
    assert "conector" in res.errores
    assert "conclusión" in res.faltantes


def test_parsear_correccion_clamp() -> None:
    """La nota nunca se sale de 0 a 10."""
    assert ia.parsear_correccion("NOTA: 99/10").nota == 10
    assert ia.parsear_correccion("NOTA: -3/10").nota == 0


def test_parsear_sin_nota() -> None:
    """Sin nota no hay corrección."""
    assert ia.parsear_correccion("acá falta la nota") is None
    assert ia.parsear_correccion("") is None


def test_corregir_respuesta_cubre_las_ideas() -> None:
    """La nota sube cuando aparecen las palabras del modelo."""
    modelo = "la cohesión une las oraciones con conectores visibles"
    bien = material.corregir_respuesta(
        "la cohesion une las oraciones con conectores visibles", modelo
    )
    mal = material.corregir_respuesta("no sé", modelo)
    assert bien[0] > mal[0]


def test_corregir_respuesta_corta_no_se_corrige() -> None:
    """Una respuesta de dos palabras no se puede corregir."""
    nota, obs = material.corregir_respuesta("no sé", "un modelo con varias ideas")
    assert nota == 0
    assert obs


def test_es_concepto_filtra_verbos() -> None:
    """Los verbos de transcripción no son conceptos."""
    assert not material.es_concepto("Explicamos")
    assert material.es_concepto("Coherencia")


def test_modelo_de_imagen_esta_entre_los_gratis() -> None:
    """El proveedor tiene un modelo con visión para las fotos."""
    modelos = ia.PROVEEDORES["openrouter"].modelos
    assert any("vl" in m for m in modelos)


def test_corregir_imagen_lee_un_png(tmp_path: Path) -> None:
    """Manda una foto de una cuenta y la corrige (requiere red y modelo libre)."""
    png = tmp_path / "cuenta.png"
    try:
        from PIL import Image, ImageDraw
    except ImportError:  # pragma: no cover - el venv de la app lo tiene
        pytest.skip("sin PIL para armar la muestra")
    img = Image.new("RGB", (700, 260), "white")
    dibujo = ImageDraw.Draw(img)
    dibujo.text((20, 20), "Ejercicio: 2x + 6 = 14", fill="black")
    dibujo.text((20, 60), "2x = 14 - 6", fill="black")
    dibujo.text((20, 100), "2x = 8", fill="black")
    dibujo.text((20, 140), "x = 4", fill="black")
    img.save(png)
    try:
        res = ia.corregir_imagen(str(png), "Matemática")
    except RuntimeError:
        pytest.skip("sin red o sin modelo con visión")
    if res is None:
        pytest.skip("el modelo con visión no contestó ahora")
    assert 0 <= res.nota <= 10
    assert res.comentario


def test_corregir_imagen_no_inventada() -> None:
    """Sin la imagen no se puede corregir."""
    with pytest.raises(RuntimeError):
        ia.corregir_imagen("/no/existe.png", "Matemática")
