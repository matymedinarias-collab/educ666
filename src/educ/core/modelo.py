"""Modelo de dominio: las piezas con las que trabaja la app."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Tarjeta:
    """Una tarjeta de estudio: frente y reverso."""

    frente: str
    reverso: str
    tipo: str = "definicion"
    termino: str = ""


@dataclass(frozen=True)
class Nivel:
    """Un nivel (clase) con su progreso."""

    numero: int
    nombre: str
    temas: tuple[str, ...] = ()
    dominio: int = 0
    empezados: int = 0

    @property
    def color(self) -> str:
        """Color del nivel según su progreso."""
        if self.dominio >= 80:
            return "dorado"
        if self.dominio >= 40:
            return "acento"
        return "apagado"


@dataclass
class Progreso:
    """Estado de estudio del alumno."""

    nivel: int = 1
    xp: int = 0
    racha: int = 0
    minutos_hoy: int = 0
    sesiones: list[dict[str, Any]] = field(default_factory=list)
    repasos: list[dict[str, Any]] = field(default_factory=list)

    def sumar_xp(self, cantidad: int) -> int:
        """Suma XP y devuelve el nivel resultante."""
        self.xp += max(0, cantidad)
        self.nivel = self.nivel_para(self.xp)
        return self.nivel

    @staticmethod
    def nivel_para(xp: int) -> int:
        """Nivel según el XP acumulado (cada 100 XP sube uno)."""
        return xp // 100 + 1


@dataclass(frozen=True)
class ResultadoCorreccion:
    """Lo que devuelve la IA al corregir una respuesta."""

    nota: int
    errores: str = ""
    faltantes: str = ""
    comentario: str = ""
    modelo: str = ""
