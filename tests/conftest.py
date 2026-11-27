"""Configuración de pytest: deja importable el paquete del src layout."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

# Mismo arreglo que main.py: el decoder VA-API de FFmpeg rompe Qt al salir.
os.environ.setdefault("QT_FFMPEG_DECODING_HW_DEVICE_TYPES", ",")
os.environ.setdefault("QT_DISABLE_HW_TEXTURES_CONVERSION", "1")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@pytest.fixture(autouse=True)
def _cerrar_ventanas_al_terminar():
    """Shiboken se cuelga si quedan widgets vivos al cerrar el intérprete."""
    yield
    try:
        from PySide6.QtWidgets import QApplication

        app = QApplication.instance()
        if app is not None:
            for ventana in list(app.topLevelWidgets()):
                ventana.close()
                ventana.deleteLater()
            app.processEvents()
    except Exception:  # noqa: BLE001
        pass

