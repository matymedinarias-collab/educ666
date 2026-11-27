"""La clase: une nivel y tema en una sola cosa, con todo su contenido."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from educ.core import niveles
from educ.core.modelo import Tarjeta
from educ.services import material


@dataclass
class Clase:
    """Una clase es un nivel con su contenido: video, tarjetas, lectura, tarea."""

    numero: int
    titulo: str
    videos: list[dict[str, str]] = field(default_factory=list)
    tarjetas: list[Tarjeta] = field(default_factory=list)
    resumen: str = ""
    definiciones: list[dict[str, str]] = field(default_factory=list)
    puntos: list[str] = field(default_factory=list)
    actividades: list[dict[str, Any]] = field(default_factory=list)
    textos: list[dict[str, Any]] = field(default_factory=list)

    @property
    def nombre(self) -> str:
        """Nombre legible de la clase."""
        limpio = material.nombre_de_titulo(self.titulo) or self.titulo
        return f"Clase {self.numero} · {limpio}"

    def ruta(self) -> list[dict[str, str]]:
        """Los pasos de la clase, en orden."""
        pasos = [
            {
                "titulo": "Explicación",
                "detalle": "las definiciones del apunte",
                "boton": "Leer",
                "vista": "clase",
            }
        ]
        if self.videos:
            pasos.append(
                {
                    "titulo": "Video",
                    "detalle": self.videos[0]["nombre"],
                    "boton": "Ver",
                    "vista": "clase",
                }
            )
        pasos.append(
            {
                "titulo": "Tarjetas",
                "detalle": f"{len(self.tarjetas)}",
                "boton": "Abrir",
                "vista": "clase",
            }
        )
        if self.resumen:
            pasos.append(
                {"titulo": "Lectura", "detalle": "el apunte", "boton": "Leer", "vista": "clase"}
            )
        if self.actividades:
            pasos.append(
                {
                    "titulo": "Actividad",
                    "detalle": f"{len(self.actividades)} para hacer",
                    "boton": "Hacer",
                    "vista": "clase",
                }
            )
        pasos.append(
            {
                "titulo": "Corregir con IA",
                "detalle": "en qué mejorar",
                "boton": "Corregir",
                "vista": "clase",
            }
        )
        return pasos


def armar_clases(index: dict[str, Any] | None, slug: str = "") -> list[Clase]:
    """Agrupa los temas por nivel y les junta todo el contenido."""
    if not index:
        return []
    out: list[Clase] = []
    for n, temas in sorted(niveles.agrupar_por_nivel(index).items()):
        principal = temas[0]
        tarjetas: list[Tarjeta] = []
        definiciones: list[dict[str, str]] = []
        puntos: list[str] = []
        vistos: set[str] = set()
        for t in temas:
            if slug == "matematica":
                tarjetas += material.tarjetas_formulas(t)
            tarjetas += material.tarjetas(t)
            for d in material.definiciones_utiles(t):
                clave = material.normalizar(d["term"])
                if clave and clave not in vistos:
                    vistos.add(clave)
                    definiciones.append(d)
            for punto in (t.get("key_points") or [])[:6]:
                texto = re.sub(r"\s+", " ", str(punto)).strip()
                if re.search(r"ParaFrag|fontName|__tag__|'frags'|[\ue000-\uf8ff]", texto):
                    continue
                if 20 <= len(texto) <= 300 and texto not in puntos:
                    puntos.append(texto)
        out.append(
            Clase(
                numero=n,
                titulo=principal.get("title", ""),
                videos=[v for v in index.get("videos", []) if v.get("modulo") == f"{n:02d}"],
                tarjetas=tarjetas,
                resumen=str(principal.get("resumen", "")),
                definiciones=definiciones,
                puntos=puntos[:8],
                actividades=list(principal.get("actividades") or []),
            )
        )
    return out


def clase_de_numero(clases: list[Clase], n: int) -> Clase | None:
    """Busca una clase por su número."""
    return next((c for c in clases if c.numero == n), None)
