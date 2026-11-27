"""Tests de la pantalla Clase y del mazo: lo que el usuario ve y toca."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication, QPushButton

from educ.core.config import Config
from educ.ui.controlador import Controlador
from educ.ui.ventana import Ventana

app = QApplication.instance() or QApplication([])


def test_temas_en_orden_de_estudio(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Python arranca en P1, no en P10."""
    _aislar(tmp_path, monkeypatch)
    ctrl = Controlador(Config())
    ctrl.indice = {
        "topics": [{"title": t} for t in ("P10_Ejercicios", "P2_Tipos", "P1_Intro", "00_GUIA")]
    }
    assert ctrl.temas() == ["00_GUIA", "P1_Intro", "P2_Tipos", "P10_Ejercicios"]


def test_mazo_arranca_con_las_tarjetas_del_tema(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """El mazo tiene tarjetas y Siguiente/Voltear responden."""
    _aislar(tmp_path, monkeypatch)
    ctrl = Controlador(Config())
    ctrl.indice = {
        "topics": [
            {
                "title": "P1_Intro",
                "definitions": [
                    {"term": "Variable", "definition": "un nombre que guarda un valor"},
                    {"term": "Funcion", "definition": "un bloque de código con un nombre"},
                ],
                "key_points": ["Una variable guarda un valor que cambia solo cuando se lo asigna de nuevo"],
                "text": "variable funcion asignar valor",
            }
        ]
    }
    ctrl._tema = "P1_Intro"
    ctrl._cargar_mazo()
    assert len(ctrl.mazo_tarjetas()) > 0
    primero = ctrl.mazo._ayuda.text()
    ctrl.mazo.siguiente_pedido.emit()
    app.processEvents()
    assert ctrl.mazo._ayuda.text() != primero
    ctrl.mazo.voltear_pedido.emit()
    app.processEvents()
    assert ctrl.mazo._ayuda.text() == "¿te la sabías?"


def test_cambiar_de_tema_recarga_el_mazo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Al cambiar de tema, el mazo queda con las tarjetas del nuevo tema."""
    _aislar(tmp_path, monkeypatch)
    ctrl = Controlador(Config())
    ctrl.indice = {
        "topics": [
            {
                "title": "P1_Intro",
                "definitions": [
                    {"term": "Variable", "definition": "un nombre que guarda un valor"}
                ],
                "key_points": [],
                "text": "variable",
            },
            {
                "title": "P2_Tipos",
                "definitions": [
                    {"term": "Entero", "definition": "un número sin decimales ni comillas"}
                ],
                "key_points": [],
                "text": "entero",
            },
        ]
    }
    ctrl._tema = "P1_Intro"
    ctrl._cargar_mazo()
    n1 = len(ctrl.mazo_tarjetas())
    ctrl.al_elegir_tema("P2_Tipos")
    ctrl._cargar_mazo()
    assert len(ctrl.mazo_tarjetas()) == n1
    assert ctrl.clase_actual().numero == 2


def test_abrir_clase_navega_a_la_pantalla(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Tocar «Abrir clase» elige la clase y lleva a la pantalla Clase."""
    _aislar(tmp_path, monkeypatch)
    ctrl = Controlador(Config())
    ctrl.indice = {"topics": [{"title": "P1_Intro"}, {"title": "P2_Tipos"}]}
    win = Ventana(ctrl)
    win.show()
    app.processEvents()
    win.ir_a("niveles")
    app.processEvents()
    botones = [
        b for b in win._pantallas["niveles"].findChildren(QPushButton) if b.text() == "Abrir clase"
    ]
    assert botones
    botones[1].click()
    app.processEvents()
    assert ctrl.clase_actual().numero == 2
    assert win.botones["clase"].isChecked()


def test_clases_no_se_recaculan_cada_llamada(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Las clases se calculan una sola vez hasta que cambia el índice."""
    _aislar(tmp_path, monkeypatch)
    ctrl = Controlador(Config())
    ctrl.indice = {"topics": [{"title": "P1_Intro"}]}
    assert ctrl.clases()
    assert not ctrl._clases_sucias
    ctrl.clases()
    assert not ctrl._clases_sucias
    ctrl.rescanear()
    assert ctrl._clases_sucias


def _aislar(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Apunta la config y los datos a una carpeta temporal."""
    cfg = tmp_path / "config.json"
    cfg.write_text("{}", encoding="utf-8")
    monkeypatch.setattr("educ.core.config.CONFIG_PATH", cfg)
    monkeypatch.setattr("educ.core.materias.REGISTRO_PATH", tmp_path / "materias.json")
    monkeypatch.setattr("educ.core.materias.DATA_DIR", tmp_path / "data")
    monkeypatch.setattr("educ.core.estado.DATA_DIR", tmp_path / "data")
    monkeypatch.setattr("educ.core.estado.STATE_PATH", tmp_path / "data" / "state.json")
    monkeypatch.setattr("educ.ui.controlador.DATA_DIR", tmp_path / "data")
    monkeypatch.setenv("EDUC_CONFIG", str(cfg))
