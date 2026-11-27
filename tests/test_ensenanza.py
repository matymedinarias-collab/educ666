"""Tests de la explicación que enseña, sin inventar contenido."""
from __future__ import annotations

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from educ.core.clase import Clase
from educ.core.config import Config
from educ.core.modelo import Tarjeta
from educ.services import ensenanza
from educ.ui.controlador import Controlador
from educ.ui.ventana import Ventana

app = QApplication.instance() or QApplication([])


def _clase() -> Clase:
    return Clase(
        numero=1,
        titulo="M1_Alfabetizacion",
        resumen="Leer y escribir se aprenden participando en una disciplina.",
        definiciones=[{"term": "Alfabetización", "definition": "Proceso de participación."}],
        tarjetas=[Tarjeta("Alfabetización", "Proceso de participación.")],
    )


def test_desde_apunte_no_inventa() -> None:
    texto = ensenanza.desde_apunte(_clase())
    assert "IDEA" in texto
    assert "Alfabetización" in texto
    assert "Proceso de participación." in texto
    assert "EJEMPLO" not in texto  # el apunte no trae ejemplo: no lo inventa


def test_explicar_cae_al_apunte_sin_ia(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    monkeypatch.setattr(
        ensenanza.ia, "crear_proveedor", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("sin clave"))
    )
    resultado = ensenanza.explicar(_clase())
    assert resultado.origen == "apunte"
    assert "Proceso de participación." in resultado.texto


def test_explicar_con_ia_usa_el_material(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    class ProveedorFalso:
        def chat(self, prompt: str, max_tokens: int = 700) -> str:
            assert "Alfabetización" in prompt
            return "IDEA: ...\nPASO A PASO: - ...\nEJEMPLO: ...\nERROR COMÚN: ..."

    monkeypatch.setattr(ensenanza.ia, "crear_proveedor", lambda *a, **k: ProveedorFalso())
    resultado = ensenanza.explicar(_clase())
    assert resultado.origen == "ia"
    assert "ERROR COMÚN" in resultado.texto


def test_clase_muestra_el_boton_de_ensenanza() -> None:
    win = Ventana(Controlador(Config()))
    win.ir_a("clase")
    pantalla = win._pantallas["clase"]
    assert pantalla.explicacion is not None
    assert any(
        b.text() == "Enséñame este tema" for b in pantalla.findChildren(QPushButton)
    )


def test_boton_ensenanza_actualiza_y_guarda(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    controlador = Controlador(Config())
    monkeypatch.setattr(controlador, "guardar_state", lambda: None)
    controlador.state["explicaciones"] = {}
    monkeypatch.setattr(
        ensenanza,
        "explicar",
        lambda *a, **k: ensenanza.ResultadoEnsenanza("IDEA: de prueba", "apunte"),
    )
    numero = controlador.clases()[0].numero
    etiqueta = QLabel("")
    controlador.ensenar_clase(numero, etiqueta)
    bucle = QEventLoop()
    QTimer.singleShot(1500, bucle.quit)
    bucle.exec()
    assert etiqueta.text() == "IDEA: de prueba"
    assert controlador.explicacion_de_clase(numero) == "IDEA: de prueba"


def test_explicar_con_solo_texto_no_llama_a_la_ia(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """La explicación de la clase sale de las definiciones del apunte."""
    def sin_ia(*a: object, **k: object) -> None:
        raise AssertionError("no se debe llamar a la IA")

    monkeypatch.setattr(ensenanza.ia, "crear_proveedor", sin_ia)
    clase = Clase(
        numero=1,
        titulo="M1_Texto",
        definiciones=[
            {
                "term": "Cohesión",
                "definition": "son las marcas visibles que unen las oraciones del texto",
            }
        ],
        puntos=["La coherencia hace que el texto se lea como una unidad."],
    )
    resultado = ensenanza.explicar(clase, solo_texto=True)
    assert resultado.origen == "texto"
    assert "DEFINICIONES DEL TEXTO" in resultado.texto
    assert "Cohesión" in resultado.texto
    assert "PUNTOS CLAVE" in resultado.texto


def test_clase_muestra_las_definiciones_al_abrir(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """No hace falta apretar ningún botón para ver la explicación del texto."""
    ctrl = Controlador(Config())
    monkeypatch.setattr(ctrl, "explicacion_de_clase", lambda numero: "")
    win = Ventana(ctrl)
    win.ir_a("clase")
    texto = win._pantallas["clase"].explicacion.text()
    assert "IDEA" in texto or "DEFINICIONES DEL TEXTO" in texto
    assert "Todavía no hay explicación" not in texto
