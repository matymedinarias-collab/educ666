"""Tests del podcast conversado y de la explicación en voz de profesor."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QRadioButton

from educ.core.config import Config
from educ.services import ensenanza, podcast, voz
from educ.ui.controlador import Controlador
from educ.ui.ventana import Ventana

app = QApplication.instance() or QApplication([])

TEMA = {
    "title": "2_Cohesion_y_coherencia",
    "resumen": "La cohesión une las oraciones con marcas visibles. La coherencia "
    "hace que el texto se lea como una sola unidad.",
    "key_points": ["Los conectores son marcas de cohesión.", "La coherencia es global."],
    "definitions": [{"term": "Cohesión", "definition": "Marcas visibles que unen oraciones."}],
}


def test_guion_local_es_una_charla() -> None:
    """Alterna profesor y estudiante, y sale del material del tema."""
    turnos = podcast.guion(TEMA, "seminario")
    hablantes = [t["hablante"] for t in turnos]
    assert len(turnos) >= 8
    assert set(hablantes) == {podcast.PROFESOR, podcast.ESTUDIANTE}
    assert hablantes[0] == podcast.ESTUDIANTE
    assert all(a != b for a, b in zip(hablantes, hablantes[1:], strict=False))
    assert "cohesión" in " ".join(t["texto"] for t in turnos).lower()
    assert "conectores" in " ".join(t["texto"] for t in turnos).lower()


def test_guion_local_no_inventa_ejemplo() -> None:
    """Sin ejemplo en el apunte, el guion no inventa uno."""
    turnos = podcast.guion({"title": "1_Tema", "resumen": "Un apunte breve."}, "python")
    assert all("por ejemplo" not in t["texto"].lower() for t in turnos)


def test_parsear_conversacion_filtra_basura() -> None:
    """Sólo acepta turnos con los dos rótulos y descarta la charla del modelo."""
    txt = (
        "Acá va el guion:\nPROFESOR: Mirá, esto es lo importante.\n"
        "ESTUDIANTE: ¿Y esto otro?\nPROFESOR: Fijate en el apunte.\n"
        "ESTUDIANTE: Ah, listo.\n¡Espero que sirva!\n"
    )
    turnos = podcast.parsear_conversacion(txt)
    assert len(turnos) == 4
    assert {t["hablante"] for t in turnos} == {podcast.PROFESOR, podcast.ESTUDIANTE}
    assert podcast.parsear_conversacion("PROFESOR: hola") == []


def test_guion_con_ia_cae_si_no_contesta(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Sin IA no se inventa una charla nueva."""
    monkeypatch.setattr(
        podcast.ia,
        "crear_proveedor",
        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("sin clave")),
    )
    assert podcast.guion_con_ia(TEMA, "seminario") is None


def test_para_escuchar_quita_rotulos() -> None:
    """La voz lee frases, no rótulos ni viñetas de apunte."""
    texto = "IDEA\nMirá, la idea es esta.\nPASO A PASO: - Primero, mirá el enunciado."
    spoken = ensenanza.para_escuchar(texto)
    assert "IDEA" not in spoken
    assert "PASO A PASO" not in spoken
    assert "Primero, mirá el enunciado." in spoken


def test_dos_voces_en_el_podcast(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Cada hablante usa su voz fija y el resultado se guarda en un MP3."""
    usadas: list[str] = []

    async def falso(texto: str, ruta: Path, voz: str) -> bool:
        usadas.append(voz)
        ruta.write_bytes(b"x" * 2000)
        return True

    def falso_unir(partes: list[Path], salida: Path) -> bool:
        salida.write_bytes(b"y" * 3000)
        return True

    monkeypatch.setattr(voz, "_sintetizar_voz", falso)
    monkeypatch.setattr(voz, "_unir", falso_unir)
    turnos = podcast.guion(TEMA, "seminario")
    primero = voz.sintetizar_conversacion(turnos, tmp_path)
    assert primero.ok
    assert set(usadas) == {voz.VOZ_PROFESOR, voz.VOZ_ESTUDIANTE}
    assert usadas[0] == voz.VOZ_ESTUDIANTE
    cantidad = len(usadas)
    segundo = voz.sintetizar_conversacion(turnos, tmp_path)
    assert segundo.ok and not segundo.rehecha
    assert len(usadas) == cantidad


def test_pantalla_podcast_muestra_las_dos_voces() -> None:
    """La pantalla rotula quién habla en cada turno."""
    win = Ventana(Controlador(Config()))
    win.ir_a("podcast")
    pantalla = win._pantallas["podcast"]
    etiquetas = [e.text() for e in pantalla.findChildren(QLabel)]
    assert any(podcast.PROFESOR in t for t in etiquetas)
    assert any(podcast.ESTUDIANTE in t for t in etiquetas)


def test_escuchar_podcast_no_bloquea_la_ui(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """La síntesis va en un hilo y el reproductor se engancha por señal."""
    archivo = tmp_path / "charla.mp3"
    archivo.write_bytes(b"x" * 2000)
    win = Ventana(Controlador(Config()))
    win.ir_a("podcast")
    pantalla = win._pantallas["podcast"]
    monkeypatch.setattr(
        win.controlador,
        "audio_del_guion",
        lambda forzar=False: voz.ResultadoVoz(archivo),
    )
    pantalla._escuchar()
    assert pantalla._voz_pendiente is True
    bucle = QEventLoop()
    QTimer.singleShot(300, bucle.quit)
    bucle.exec()
    assert pantalla._voz_pendiente is False
    assert pantalla.reproductor is not None


def test_escuchar_explicacion_no_bloquea(tmp_path: Path, monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """La explicación en voz también se prepara fuera del hilo de la interfaz."""
    archivo = tmp_path / "profesor.mp3"
    archivo.write_bytes(b"x" * 2000)
    win = Ventana(Controlador(Config()))
    win.ir_a("clase")
    pantalla = win._pantallas["clase"]
    monkeypatch.setattr(
        win.controlador,
        "audio_de_explicacion",
        lambda numero: voz.ResultadoVoz(archivo),
    )
    numero = win.controlador.clase_actual().numero  # type: ignore[union-attr]
    pantalla._escuchar_explicacion(numero)
    bucle = QEventLoop()
    QTimer.singleShot(300, bucle.quit)
    bucle.exec()
    assert pantalla.audio_explicacion is not None


def test_preguntas_tienen_opciones_elegibles_y_nota() -> None:
    """Se puede clickear una opción y el resultado queda en pantalla."""
    win = Ventana(Controlador(Config()))
    win.ir_a("clase")
    pantalla = win._pantallas["clase"]
    radios = pantalla.findChildren(QRadioButton)
    assert radios
    assert not any(r.isChecked() for r in radios)
    radios[0].click()
    assert radios[0].isChecked()
    pantalla._corregir_preguntas()
    assert "nota" in pantalla._resultado_preguntas.text().lower()


def test_corregir_actividades_muestra_nota_final(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """El botón al final corrige todas y califica la clase."""
    ctrl = Controlador(Config())
    con_actividades = [
        t["title"] for t in ctrl.indice.get("topics", []) if t.get("actividades")
    ]
    assert con_actividades
    ctrl._tema = con_actividades[0]
    win = Ventana(ctrl)
    win.ir_a("clase")
    pantalla = win._pantallas["clase"]
    botones = [b for b in pantalla.findChildren(QPushButton) if "Corregir actividades" in b.text()]
    assert botones
    assert getattr(pantalla, "_campos_actividades", None)
    pantalla._campos_actividades[0][1].setPlainText("Una respuesta de prueba sobre el tema.")
    monkeypatch.setattr(
        pantalla.controlador,
        "corregir_actividades",
        lambda items: {1: {"nota": 8, "comentario": "Bien", "origen": "IA"}},
    )
    monkeypatch.setattr(pantalla.controlador, "subir_dominio_por_nota", lambda *a: None)
    pantalla._corregir_actividades()
    bucle = QEventLoop()
    QTimer.singleShot(300, bucle.quit)
    bucle.exec()
    texto = pantalla.resultado_actividades.text()
    assert "Actividad 1: 8/10" in texto
    assert "NOTA FINAL DE LA CLASE" in texto


def test_clase_tiene_boton_de_explicacion_hablada() -> None:
    """La sección APRENDE también se puede escuchar."""
    win = Ventana(Controlador(Config()))
    win.ir_a("clase")
    pantalla = win._pantallas["clase"]
    assert any(b.text() == "Escuchar explicación" for b in pantalla.findChildren(QPushButton))
    controlador = win.controlador
    sin_texto = controlador.audio_de_explicacion(9999)
    assert not sin_texto.ok and sin_texto.motivo
