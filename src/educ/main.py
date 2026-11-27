"""Punto de entrada de la app."""

from __future__ import annotations

import os
import sys

# El backend FFmpeg de Qt intenta decodificar con VA-API en esta máquina. Los
# frames de hardware no se pueden mapear y QVideoFrame.toImage() termina en
# SIGSEGV dentro de Qt (ver coredumps de educ). Se fuerza decode por software
# ANTES de importar PySide6, que es cuando se inicializa el backend multimedia.
os.environ.setdefault("QT_FFMPEG_DECODING_HW_DEVICE_TYPES", ",")
os.environ.setdefault("QT_DISABLE_HW_TEXTURES_CONVERSION", "1")

from PySide6.QtWidgets import QApplication  # noqa: E402

from educ.core.config import cargar
from educ.ui.controlador import Controlador
from educ.ui.tema import paleta
from educ.ui.ventana import Ventana


def main() -> int:
    """Arranca la app."""
    app = QApplication(sys.argv)
    app.setApplicationName("educ")
    controlador = Controlador(cargar())
    ventana = Ventana(controlador)
    ventana.aplicar_tema(paleta(controlador.config.tema_visual))
    ventana.show()
    app.aboutToQuit.connect(controlador.guardar_state)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
