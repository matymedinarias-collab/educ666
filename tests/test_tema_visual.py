"""Tests del cambio claro/oscuro."""
from __future__ import annotations

from educ.core.config import Config
from educ.ui.controlador import Controlador
from educ.ui.tema import CLARO, OSCURO, paleta


def test_paleta_por_nombre() -> None:
    assert paleta("claro") is CLARO
    assert paleta("oscuro") is OSCURO
    assert paleta("") is CLARO
    assert paleta("rarito") is CLARO


def test_cambiar_tema_visual_guarda_y_avisa(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    guardados: list[Config] = []
    monkeypatch.setattr("educ.ui.controlador.guardar", lambda cfg: guardados.append(cfg))
    cfg = Config(tema_visual="claro")
    controlador = Controlador(cfg)
    avisos: list[str] = []
    controlador.tema_visual_cambiado.connect(lambda nombre: avisos.append(nombre))
    controlador.cambiar_tema_visual("oscuro")
    assert cfg.tema_visual == "oscuro"
    assert avisos == ["oscuro"]
    assert guardados == [cfg]
    controlador.cambiar_tema_visual("oscuro")
    assert avisos == ["oscuro"]  # no avisa dos veces
