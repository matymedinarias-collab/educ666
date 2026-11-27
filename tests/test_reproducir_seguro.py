"""Regresión del crash: frames de hardware nunca se convierten con toImage()."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtGui import QImage
from PySide6.QtMultimedia import QVideoFrame
from PySide6.QtWidgets import QApplication, QWidget

from educ.core.config import Config
from educ.services.reproducir import LienzoVideo, Reproductor
from educ.ui.controlador import Controlador
from educ.ui.ventana import Ventana

app = QApplication.instance() or QApplication([])


class FrameFalso:
    """Imita sólo lo que LienzoVideo.mostrar() consulta de un QVideoFrame."""

    def __init__(
        self,
        valido: bool = True,
        legible: bool = True,
        handle: QVideoFrame.HandleType = QVideoFrame.HandleType.NoHandle,
        imagen: QImage | None = None,
    ) -> None:
        self.valido = valido
        self.legible = legible
        self.handle = handle
        self.imagen = imagen or QImage(4, 4, QImage.Format.Format_ARGB32)
        self.convertido = 0

    def isValid(self) -> bool:
        return self.valido

    def isReadable(self) -> bool:
        return self.legible

    def handleType(self) -> QVideoFrame.HandleType:
        return self.handle

    def toImage(self) -> QImage:
        self.convertido += 1
        return self.imagen


def _mostrar(lienzo: LienzoVideo, frame: FrameFalso) -> None:
    lienzo.mostrar(frame)  # type: ignore[arg-type]


def test_frame_invalido_no_se_convierte() -> None:
    """Un frame inválido no llega a toImage(), que puede crashear en nativo."""
    lienzo = LienzoVideo()
    frame = FrameFalso(valido=False)
    _mostrar(lienzo, frame)
    assert frame.convertido == 0
    assert lienzo._imagen.isNull()


def test_frame_sin_lectura_no_se_convierte() -> None:
    """Los frames no legibles se descartan sin tocar Qt."""
    lienzo = LienzoVideo()
    frame = FrameFalso(legible=False)
    _mostrar(lienzo, frame)
    assert frame.convertido == 0


def test_frame_de_hardware_no_se_convierte() -> None:
    """El backtrace del coredump muere en toImage() de un frame RhiTextureHandle."""
    lienzo = LienzoVideo()
    frame = FrameFalso(handle=QVideoFrame.HandleType.RhiTextureHandle)
    _mostrar(lienzo, frame)
    assert frame.convertido == 0


def test_frame_de_software_si_se_muestra() -> None:
    """Con decode por software el frame normal sí se pinta."""
    lienzo = LienzoVideo()
    frame = FrameFalso()
    _mostrar(lienzo, frame)
    assert frame.convertido == 1
    assert not lienzo._imagen.isNull()


def test_importar_main_fuerza_decode_por_software() -> None:
    """La variable de Qt se pone antes de importar PySide6, no después."""
    entorno = dict(os.environ)
    entorno.pop("QT_FFMPEG_DECODING_HW_DEVICE_TYPES", None)
    entorno.pop("QT_DISABLE_HW_TEXTURES_CONVERSION", None)
    codigo = (
        "import os, educ.main; "
        "print(os.environ['QT_FFMPEG_DECODING_HW_DEVICE_TYPES'], "
        "os.environ['QT_DISABLE_HW_TEXTURES_CONVERSION'])"
    )
    salida = subprocess.check_output(
        [sys.executable, "-c", codigo], env=entorno, text=True
    ).strip()
    assert salida == ", 1"


def test_salir_del_video_vuelve_del_mini_y_pausa(tmp_path: Path) -> None:
    """Al dejar la pantalla no queda video flotante reproduciéndose."""
    archivo = tmp_path / "clase.mp4"
    archivo.write_bytes(b"")
    repro = Reproductor(str(archivo))
    repro.al_play()
    repro.al_mini()
    assert repro._ventana is not None
    repro.al_salir()
    assert repro._ventana is None
    assert repro._salida is not None
    assert repro._salida.parent() is repro


class PantallaFalsa(QWidget):
    """Pantalla con el hook que usa la ventana al cambiar de pestaña."""

    def __init__(self) -> None:
        super().__init__()
        self.salidas = 0

    def al_salir(self) -> None:
        self.salidas += 1


def test_cambiar_de_pestana_pausa_la_anterior() -> None:
    """La ventana avisa a la pantalla que se oculta, incluso si sigue apilada."""
    win = Ventana(Controlador(Config()))
    falsa = PantallaFalsa()
    win._pantallas["clase"] = falsa
    win._contenido.addWidget(falsa)
    win.ir_a("clase")
    win.ir_a("panel")
    assert falsa.salidas == 1
