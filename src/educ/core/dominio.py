"""Dominio por clase: se evalúa al completar y nunca baja.

Regla: cada clase tiene un dominio (0-100). Se sube cuando el alumno marca la
clase como hecha o cuando la IA corrige su respuesta con una nota alta. El
dominio es «lo mejor que llegaste»: nunca baja, solo sube o se mantiene.

El estado guarda `clases` (dominio por número de clase) y `filas` (dominio por
tema), pero la fuente de verdad es `clases`: el dominio de una clase es el que
se muestra y el que se promedia en el total.
"""

from __future__ import annotations

from typing import Any

# Cuánto sube el dominio según la nota de la corrección (0-10).
NOTA_CIEN = 9.0
NOTA_CINCUENTA = 5.0


def dominio_para_nota(nota: float) -> int:
    """Dominio que merece una nota de corrección.

    9 o más → 100; 5 o más → proporcional entre 50 y 100; menos → poco.
    """
    try:
        nota = float(nota)
    except (TypeError, ValueError):
        return 0
    if nota >= NOTA_CIEN:
        return 100
    if nota >= NOTA_CINCUENTA:
        return int(round(50 + (nota - NOTA_CINCUENTA) / (NOTA_CIEN - NOTA_CINCUENTA) * 50))
    return int(round(max(0.0, nota) / NOTA_CINCUENTA * 50))


def subir_dominio(state: dict[str, Any], numero: int, valor: int) -> dict[str, Any]:
    """Sube el dominio de una clase sin bajarlo nunca.

    Recibe el estado y devuelve el mismo estado modificado (para encadenar).
    """
    valor = max(0, min(100, int(valor)))
    clases = state.setdefault("clases", {})
    clave = str(int(numero))
    actual = int(clases.get(clave, 0) or 0)
    clases[clave] = max(actual, valor)
    return state


def marcar_clase_completa(state: dict[str, Any], numero: int) -> dict[str, Any]:
    """Anota la clase como completada: dominio 100."""
    return subir_dominio(state, numero, 100)


def dominio_de(state: dict[str, Any], numero: int) -> int:
    """El dominio guardado de una clase (0 si nunca se tocó)."""
    clases = state.get("clases") or {}
    try:
        return int(clases.get(str(int(numero)), 0) or 0)
    except (TypeError, ValueError):
        return 0


def dominio_total(state: dict[str, Any], numeros: list[int]) -> int:
    """El dominio promedio de las clases dadas (0 si no hay ninguna)."""
    if not numeros:
        return 0
    valores = [dominio_de(state, n) for n in numeros]
    return round(sum(valores) / len(valores))


def migrar_dominio(state: dict[str, Any], filas: list[dict[str, Any]]) -> dict[str, Any]:
    """Deja el dominio en 0 si nunca se evaluó.

    El dominio empieza en 0 y sube cuando el alumno verifica o completa. El
    dominio viejo (por tema, de Astra PC) ya no se traspasa: era un valor
    inventado que no decía nada. Si `clases` ya tiene datos, se respeta.
    """
    if state.get("clases"):
        return state
    if filas:
        # había progreso viejo: se conserva el estado pero el dominio arranca en 0
        state.setdefault("clases", {})
    return state
