"""Estabilidad de la interfaz: pantallas apiladas y video sin negro inicial."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QApplication, QPushButton

from educ.core.config import Config
from educ.services.reproducir import Reproductor
from educ.ui.controlador import Controlador
from educ.ui.ventana import Ventana

app = QApplication.instance() or QApplication([])


def test_ir_a_no_saca_pantallas_de_la_ventana() -> None:
    """Cada pantalla queda dentro del apilado, nunca suelta ni en negro."""
    antes = set(QApplication.topLevelWidgets())
    win = Ventana(Controlador(Config()))
    win.show()
    win.ir_a("clase")
    win.ir_a("panel")
    assert all(p.parent() is win._contenido for p in win._pantallas.values())
    assert win._contenido.currentWidget() is win._pantallas["panel"]
    sueltas = [
        w for w in QApplication.topLevelWidgets()
        if w.isWindow() and w.isVisible() and w not in antes
    ]
    assert sueltas == [win]


def test_video_no_crea_surface_negra_al_abrir(tmp_path: Path) -> None:
    """La superficie de video se crea recién al pedir reproducir."""
    ruta = tmp_path / "clase.mp4"
    ruta.write_bytes(b"")
    repro = Reproductor(str(ruta))
    assert repro._salida is None
    assert repro._placeholder is not None
    repro.al_play()
    assert repro._salida is not None
    assert repro._placeholder is None
    repro.cerrar()
    assert repro._salida is None
    assert repro._placeholder is not None


def test_audio_no_crea_video(tmp_path: Path) -> None:
    """Un mp3 no abre ninguna superficie de video."""
    ruta = tmp_path / "guion.mp3"
    ruta.write_bytes(b"")
    repro = Reproductor(str(ruta))
    repro.al_play()
    assert repro._salida is None


def test_video_pantalla_completa_y_mini_devuelven_el_lienzo(tmp_path: Path) -> None:
    """Full y mini mueven el mismo lienzo y al volver queda en la tarjeta."""
    ruta = tmp_path / "clase.mp4"
    ruta.write_bytes(b"")
    repro = Reproductor(str(ruta))
    repro.al_play()
    assert repro._salida is not None
    repro.al_pantalla_completa()
    assert repro._ventana is not None
    assert repro._salida.parent() is repro._ventana
    assert repro._btn_full.text() == "Salir de pantalla completa"
    repro.al_pantalla_completa()  # mismo botón: vuelve
    assert repro._ventana is None
    assert repro._salida.parent() is repro
    repro.al_mini()
    assert repro._modo == "mini"
    assert repro._salida.parent() is repro._ventana
    repro.cerrar()
    assert repro._ventana is None
    assert repro._salida is None
    assert repro._placeholder is not None


def test_video_tiene_controles_de_retroceso_y_salida(tmp_path: Path) -> None:
    """Full/mini muestran retroceder, avanzar, play/pausa y salir."""
    ruta = tmp_path / "clase.mp4"
    ruta.write_bytes(b"")
    repro = Reproductor(str(ruta))
    assert repro._btn_atras.text() == "−10 s"
    assert repro._btn_adelante.text() == "+10 s"
    repro.al_play()
    repro.al_pantalla_completa()
    ventana = repro._ventana
    assert ventana is not None
    textos = [b.text() for b in ventana.findChildren(QPushButton)]
    assert {"−10 s", "+10 s", "Salir"}.issubset(set(textos))
    assert any(t in ("Pausa", "Reproducir") for t in textos)
    repro.saltar_a_segundo(-5)  # sin metadata: nunca va a posición negativa
    assert repro.medio.position() >= 0
    repro.cerrar()
