"""Registro de materias: qué hay y dónde vive cada una.

Las materias son las carpetas de apuntes que el usuario dio de alta. Cada una
tiene un slug (la clave con la que se guardan su índice y su estado), un nombre
para mostrar y las rutas de la carpeta de temas y del cuadernillo.

Los datos por materia viven en `~/.educ/data/<slug>.json` (el índice del
escáner) y `~/.educ/data/<slug>-state.json` (el progreso).
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import unicodedata
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from educ.core.config import CONFIG_DIR

DATA_DIR = Path(os.path.expanduser("~/.educ/data"))
REGISTRO_PATH = CONFIG_DIR / "materias.json"


@dataclass
class Materia:
    """Una materia dada de alta, con sus rutas y su estado de escaneo."""

    slug: str
    nombre: str
    carpeta: str = ""
    cuadernillo: str = ""
    indice: bool = False
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def ruta_indice(self) -> Path:
        """Dónde se guarda el índice escaneado de esta materia."""
        return DATA_DIR / f"{self.slug}.json"

    @property
    def ruta_state(self) -> Path:
        """Dónde se guarda el progreso de esta materia."""
        return DATA_DIR / f"{self.slug}-state.json"

    def to_dict(self) -> dict[str, Any]:
        """Serializa a diccionario plano."""
        return asdict(self)

    @classmethod
    def from_dict(cls, datos: dict[str, Any]) -> Materia:
        """Construye desde un diccionario, ignorando claves desconocidas."""
        conocidos = {f for f in cls.__dataclass_fields__ if f != "extra"}
        limpio = {k: v for k, v in datos.items() if k in conocidos}
        mat = cls(**limpio)
        mat.extra = {k: v for k, v in datos.items() if k not in conocidos}
        return mat


def slug_de(nombre: str) -> str:
    """Slug a partir de un nombre: sin tildes, con guiones bajos.

    «Análisis matemático» → «analisis_matematico».
    """
    base = (nombre or "").strip().lower()
    for mal, bien in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"),
                      ("ñ", "n"), ("ü", "u")):
        base = base.replace(mal, bien)
    base = re.sub(r"[^a-z0-9]+", "_", base).strip("_")
    return base or "materia"


def normalizar(txt: str) -> str:
    """Minúsculas sin tildes, para comparar."""
    txt = (txt or "").lower()
    txt = "".join(c for c in unicodedata.normalize("NFD", txt) if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", txt).strip()


def _vacio() -> dict[str, Any]:
    return {"version": 1, "materias": []}


def _ruta(ruta: Path | None) -> Path:
    """Ruta efectiva: la pasada o la del módulo (la dejan cambiar los tests)."""
    return ruta if ruta is not None else REGISTRO_PATH


def cargar_registro(ruta: Path | None = None) -> dict[str, Any]:
    """Lee el registro; si no existe o está roto, devuelve uno en blanco."""
    ruta = _ruta(ruta)
    try:
        with ruta.open(encoding="utf-8") as fh:
            datos = json.load(fh)
    except (OSError, json.JSONDecodeError):
        return _vacio()
    if not isinstance(datos, dict) or not isinstance(datos.get("materias"), list):
        return _vacio()
    return datos


def guardar_registro(reg: dict[str, Any], ruta: Path | None = None) -> None:
    """Guarda el registro de forma atómica y con permisos 600."""
    ruta = _ruta(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(".json.tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        json.dump(reg, fh, ensure_ascii=False, indent=2)
    tmp.replace(ruta)
    with contextlib.suppress(OSError):
        ruta.chmod(0o600)


def materias(ruta: Path | None = None) -> list[Materia]:
    """Las materias dadas de alta, en orden de alta."""
    reg = cargar_registro(ruta)
    out: list[Materia] = []
    for datos in reg["materias"]:
        if isinstance(datos, dict) and datos.get("slug"):
            out.append(Materia.from_dict(datos))
    return out


def buscar(slug: str, ruta: Path | None = None) -> Materia | None:
    """La materia con ese slug, o None."""
    return next((m for m in materias(ruta) if m.slug == slug), None)


def alta(slug: str, nombre: str, carpeta: str = "", cuadernillo: str = "",
         ruta: Path | None = None) -> Materia:
    """Da de alta una materia (o actualiza sus rutas si ya existía)."""
    reg = cargar_registro(ruta)
    datos = next((d for d in reg["materias"] if d.get("slug") == slug), None)
    if datos is None:
        datos = Materia(slug=slug, nombre=nombre).to_dict()
        reg["materias"].append(datos)
    datos["nombre"] = nombre or datos.get("nombre", slug)
    if carpeta:
        datos["carpeta"] = carpeta
    if cuadernillo:
        datos["cuadernillo"] = cuadernillo
    guardar_registro(reg, ruta)
    return Materia.from_dict(datos)


def marcar_indice(slug: str, ok: bool = True, ruta: Path | None = None) -> None:
    """Anota si el índice de la materia ya está escaneado."""
    reg = cargar_registro(ruta)
    for datos in reg["materias"]:
        if datos.get("slug") == slug:
            datos["indice"] = bool(ok)
            break
    guardar_registro(reg, ruta)


def baja(slug: str, ruta: Path | None = None) -> None:
    """Saca una materia del registro (no borra sus datos)."""
    reg = cargar_registro(ruta)
    reg["materias"] = [d for d in reg["materias"] if d.get("slug") != slug]
    guardar_registro(reg, ruta)


def sembrar_desde_config(ruta: Path | None = None) -> list[Materia]:
    """Añade al registro la materia de la config que todavía no esté.

    La config vieja guardaba `materia` y `carpeta` sin registro; esto la
    migra una vez para no perder lo que el usuario ya tenía.
    """
    from educ.core.config import CONFIG_PATH, cargar

    cfg = cargar(ruta=Path(os.environ.get("EDUC_CONFIG", CONFIG_PATH)))
    if cfg.materia and buscar(cfg.materia, ruta) is None:
        alta(cfg.materia, cfg.materia, cfg.carpeta, cfg.cuadernillo, ruta)
    nombres = {
        "seminario": "Seminario de texto",
        "matematica": "Matemática",
    }
    for slug, nombre in nombres.items():
        mat = buscar(slug, ruta)
        if mat is not None and mat.nombre == slug:
            reg = cargar_registro(ruta)
            datos = next((d for d in reg["materias"] if d.get("slug") == slug), None)
            if datos is not None:
                datos["nombre"] = nombre
                guardar_registro(reg, ruta)
    return materias(ruta)


# Las carpetas de apuntes del usuario, con el nombre con el que se muestran.
_CARPETAS_CONOCIDAS: tuple[tuple[str, str, str, str], ...] = (
    ("seminario", "Seminario de texto", "/home/daty/Imágenes/seminario/Guia_de_estudio",
     "/home/daty/Documentos/seminario de texto "),
    ("matematica", "Matemática", "/home/daty/Imágenes/materia_matematica", ""),
    ("python", "Python", "/home/daty/Imágenes/materia_python", ""),
)


def sembrar_conocidas(ruta: Path | None = None) -> list[Materia]:
    """Da de alta las carpetas de apuntes que existan y no estén registradas."""
    for slug, nombre, carpeta, cuadernillo in _CARPETAS_CONOCIDAS:
        if not Path(carpeta).is_dir():
            continue
        if buscar(slug, ruta) is None:
            alta(slug, nombre, carpeta, cuadernillo, ruta)
        else:
            reg = cargar_registro(ruta)
            datos = next((d for d in reg["materias"] if d.get("slug") == slug), None)
            if datos is not None and not datos.get("carpeta"):
                datos["carpeta"] = carpeta
                datos["cuadernillo"] = cuadernillo
                datos["nombre"] = nombre
                guardar_registro(reg, ruta)
    return materias(ruta)


def slug_libre(nombre: str, ruta: Path | None = None) -> str:
    """Un slug que no choque con las materias ya dadas de alta.

    «Historia» → «historia»; si ya existe, «historia_2».
    """
    base = slug_de(nombre)
    usados = {m.slug for m in materias(ruta)}
    if base not in usados:
        return base
    i = 2
    while f"{base}_{i}" in usados:
        i += 1
    return f"{base}_{i}"


def indice_vacio(slug: str, nombre: str = "") -> dict[str, Any]:
    """El índice de una materia recién creada, sin temas todavía."""
    return {
        "base": "",
        "exists": True,
        "materia": nombre,
        "slug": slug,
        "topics": [],
        "videos": [],
        "textos": [],
        "examenes": [],
    }
