"""Configuración persistente de la app (JSON, con permisos 600)."""

from __future__ import annotations

import contextlib
import json
import os
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

CONFIG_DIR = Path(os.path.expanduser("~/.educ"))
CONFIG_PATH = CONFIG_DIR / "config.json"


@dataclass
class Config:
    """Ajustes del usuario: IA, plan de estudio y ventana."""

    proveedor: str = "openrouter"
    modelo: str = ""
    clave: str = ""
    plan: str = "Pomodoro 25/5"
    carpeta: str = ""
    cuadernillo: str = ""
    materia: str = ""
    tema: str = ""
    tema_visual: str = "claro"
    exam_date: str = ""
    target_grade: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serializa a diccionario plano."""
        return asdict(self)

    @classmethod
    def from_dict(cls, datos: dict[str, Any]) -> Config:
        """Construye desde un diccionario, ignorando claves desconocidas."""
        conocidos = {f for f in cls.__dataclass_fields__ if f != "extra"}
        limpio = {k: v for k, v in datos.items() if k in conocidos}
        extra = {k: v for k, v in datos.items() if k not in conocidos}
        cfg = cls(**limpio)
        cfg.extra = extra
        return cfg


def cargar(ruta: Path | None = None) -> Config:
    """Lee la config; si no existe o está rota, devuelve la de fábrica."""
    if ruta is None:
        ruta = CONFIG_PATH
    try:
        with ruta.open(encoding="utf-8") as fh:
            return Config.from_dict(json.load(fh))
    except (OSError, json.JSONDecodeError):
        return Config()


def guardar(cfg: Config, ruta: Path | None = None) -> None:
    """Guarda la config de forma atómica y con permisos 600."""
    if ruta is None:
        ruta = CONFIG_PATH
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(".json.tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(cfg.to_dict(), fh, ensure_ascii=False, indent=2)
    tmp.replace(ruta)
    with contextlib.suppress(OSError):
        ruta.chmod(0o600)
