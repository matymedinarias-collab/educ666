"""Tests del pomodoro y de que el plan elegido manda."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from educ.core import planes
from educ.core.config import Config
from educ.ui.controlador import Controlador
from educ.ui.ventana import Ventana

app = QApplication.instance() or QApplication([])


def test_pomodoro_arranca_en_25(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """El perfil por defecto es 25/5."""
    _aislar_config(tmp_path, monkeypatch)
    win = Ventana(Controlador(Config()))
    assert win.pomodoro._trabajo == 25
    assert win.pomodoro._descanso == 5
    assert win.pomodoro.lbl.text() == "25:00"


def test_pomodoro_toma_el_plan_de_la_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Al arrancar, el pomodoro queda con el plan elegido."""
    _aislar_config(tmp_path, monkeypatch)
    win = Ventana(Controlador(Config(plan="50/10")))
    assert win.pomodoro.perfil.currentText() == "50/10"
    assert win.pomodoro._trabajo == 50
    assert win.pomodoro.lbl.text() == "50:00"


def test_aplicar_plan_con_minutos_propios(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Un plan generado con otros minutos se impone."""
    _aislar_config(tmp_path, monkeypatch)
    plan = planes.Plan("Plan propio", "detalle", 40, 8, 3, generado=True)
    win = Ventana(Controlador(Config()))
    win.pomodoro.aplicar_plan(plan.nombre, plan.trabajo, plan.descanso)
    assert win.pomodoro._trabajo == 40
    assert win.pomodoro._descanso == 8
    assert win.pomodoro.perfil.findText("Plan propio") >= 0
    assert win.pomodoro.lbl.text() == "40:00"


def test_guardar_config_mueve_el_pomodoro(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Guardar en Configuración deja el pomodoro con ese plan."""
    _aislar_config(tmp_path, monkeypatch)
    ctrl = Controlador(Config())
    win = Ventana(ctrl)
    win.ir_a("config")
    pantalla = win._pantallas["config"]
    pantalla.plan.setCurrentText("90/20")
    pantalla._guardar()
    assert ctrl.plan_actual().nombre == "90/20"
    assert win.pomodoro._trabajo == 90
    assert win.pomodoro.lbl.text() == "90:00"


def test_pomodoro_muestra_estado(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """El pomodoro dice si estás estudiando, descansando o en pausa."""
    _aislar_config(tmp_path, monkeypatch)
    win = Ventana(Controlador(Config()))
    assert win.pomodoro.estado.text() == "pausado"
    win.pomodoro.al_toggle()
    assert win.pomodoro.estado.text() == "estudiar"
    win.pomodoro._en_descanso = True
    win.pomodoro._pintar()
    assert win.pomodoro.estado.text() == "descanso"
    win.pomodoro.al_toggle()
    assert win.pomodoro.estado.text() == "pausado"


def test_pomodoro_termina_ciclo_y_anota(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Al terminar el tiempo de estudio anota los minutos y pasa a descanso."""
    _aislar_config(tmp_path, monkeypatch)
    ctrl = Controlador(Config())
    win = Ventana(ctrl)
    ganados = []
    win.pomodoro.termino_ciclo.connect(lambda m, d: ganados.append((m, d)))
    win.pomodoro._trabajo, win.pomodoro._descanso = 1, 1
    win.pomodoro._restante = 1
    win.pomodoro._andando = True
    win.pomodoro._minutos_acumulados = 25
    win.pomodoro._tick()
    assert ganados == [(25, False)]
    assert win.pomodoro._en_descanso is True
    assert win.pomodoro.lbl.text() == "01:00"


def test_anotar_minutos_suma_xp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Anotar minutos sube el XP, los minutos de hoy y deja la sesión."""
    _aislar_config(tmp_path, monkeypatch)
    ctrl = Controlador(Config())
    ctrl.anotar_minutos(25)
    assert ctrl.progreso.minutos_hoy == 25
    assert ctrl.progreso.xp == 25
    assert ctrl.progreso.nivel == 1
    assert ctrl.state["sesiones"][0]["minutos"] == 25


def test_anotar_minutos_no_acepta_negativos(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No se pueden anotar minutos de más ni de menos."""
    _aislar_config(tmp_path, monkeypatch)
    ctrl = Controlador(Config())
    ctrl.anotar_minutos(10)
    ctrl.anotar_minutos(-5)
    assert ctrl.progreso.minutos_hoy == 10


def test_marcar_clase_completa_suba_el_dominio(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Marcar una clase la deja en 100 y lo guarda."""
    _aislar_config(tmp_path, monkeypatch)
    ctrl = Controlador(Config())
    ctrl.marcar_clase_completa(1)
    assert ctrl.dominio_de(1) == 100
    assert ctrl.state["clases"]["1"] == 100


def test_el_dominio_no_baja_con_nota_baja(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Una nota baja después de completar no baja el dominio."""
    _aislar_config(tmp_path, monkeypatch)
    ctrl = Controlador(Config())
    ctrl.marcar_clase_completa(1)
    ctrl.subir_dominio_por_nota(1, 2)
    assert ctrl.dominio_de(1) == 100


def test_cerrar_pestana_y_reabrirla(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Se puede cerrar una pestaña y reabrirla desde el selector."""
    _aislar_config(tmp_path, monkeypatch)
    win = Ventana(Controlador(Config()))
    win.show()
    app.processEvents()
    win.ir_a("podcast")
    assert win.botones["podcast"].isVisible()
    win.cerrar_pestana_actual()
    assert not win.botones["podcast"].isVisible()
    assert win.botones["panel"].isChecked()
    assert win.selector_pestanas.isEnabled()
    win.abrir_pestana("podcast")
    assert win.botones["podcast"].isVisible()
    assert win.botones["podcast"].isChecked()


def test_no_se_cierra_la_pestana_principal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """«Hoy» es la pestaña principal y no se cierra."""
    _aislar_config(tmp_path, monkeypatch)
    win = Ventana(Controlador(Config()))
    win.show()
    app.processEvents()
    win.cerrar_pestana_actual()
    assert win.botones["panel"].isVisible()
    assert win.botones["panel"].isChecked()


def test_plan_por_nombre(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Busca entre los fijos y el generado."""
    _aislar_config(tmp_path, monkeypatch)
    ctrl = Controlador(Config())
    assert ctrl.plan_por_nombre("50/10") is not None
    assert ctrl.plan_por_nombre("no existe") is None


def _aislar_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Apunta la config a un archivo temporal para no tocar la del usuario."""
    cfg = tmp_path / "config.json"
    cfg.write_text("{}", encoding="utf-8")
    monkeypatch.setattr("educ.core.config.CONFIG_PATH", cfg)
    monkeypatch.setattr("educ.core.materias.REGISTRO_PATH", tmp_path / "materias.json")
    monkeypatch.setattr("educ.core.materias.DATA_DIR", tmp_path / "data")
    monkeypatch.setattr("educ.core.estado.DATA_DIR", tmp_path / "data")
    monkeypatch.setattr("educ.core.estado.STATE_PATH", tmp_path / "data" / "state.json")
    monkeypatch.setattr("educ.ui.controlador.DATA_DIR", tmp_path / "data")
    monkeypatch.setenv("EDUC_CONFIG", str(cfg))
