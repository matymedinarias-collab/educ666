"""Ejecución aislada de código del alumno (para los minicódigos de Python)."""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path


def ejecutar(codigo: str, timeout: int = 10, memoria_mb: int = 256) -> tuple[bool, str]:
    """Corre el código en un proceso aparte y devuelve (anduvo, salida).

    No hay sandbox de verdad: se limita el tiempo y se captura la salida. Para
    código del alumno en su propia máquina es suficiente.
    """
    if not codigo.strip():
        return False, "No hay código para probar."
    with tempfile.TemporaryDirectory() as tmp:
        ruta = Path(tmp) / "alumno.py"
        ruta.write_text(codigo, encoding="utf-8")
        try:
            r = subprocess.run(
                [sys.executable, "-I", str(ruta)],
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=tmp,
            )
        except subprocess.TimeoutExpired:
            return False, f"Tardó más de {timeout} s: se cortó."
        except OSError as exc:
            return False, f"No se pudo ejecutar: {exc}"
    salida = (r.stdout or "") + (r.stderr or "")
    return r.returncode == 0, salida.strip() or "(sin salida)"
