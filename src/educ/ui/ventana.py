"""Ventana principal: barra superior, pestañas y contenido."""

from __future__ import annotations

from typing import cast

from PySide6.QtCore import QTimer, Signal, Slot
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from educ.ui import pantallas
from educ.ui.controlador import Controlador
from educ.ui.tema import Paleta, paleta, qss

PESTANAS = (
    ("Hoy", "panel"),
    ("Clase", "clase"),
    ("Clases", "niveles"),
    ("Podcast", "podcast"),
    ("Planes", "planes"),
    ("Repaso", "repaso"),
    ("Configuración", "config"),
)


class Pomodoro(QWidget):
    """Cronómetro pomodoro con perfiles, en la barra superior.

    Muestra cuánto queda y si estás estudiando o descansando, y anota los
    minutos de estudio al terminar cada ciclo.
    """

    termino_ciclo = Signal(int, bool)

    PERFILES = {
        "Pomodoro 25/5": (25, 5),
        "50/10": (50, 10),
        "90/20": (90, 20),
        "15/3": (15, 3),
        "Junior (entrevista)": (45, 10),
    }

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("pomodoro")
        self._trabajo, self._descanso = self.PERFILES["Pomodoro 25/5"]
        self._restante = self._trabajo * 60
        self._en_descanso = False
        self._andando = False
        self._minutos_acumulados = 0.0
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        fila = QHBoxLayout()
        fila.setSpacing(6)
        self.lbl = QLabel(self._hhmm())
        self.lbl.setProperty("dorado", "1")
        fila.addWidget(self.lbl)
        self.estado = QLabel("estudiar")
        self.estado.setProperty("tenue", "1")
        fila.addWidget(self.estado)
        self.btn = QPushButton("Estudiar")
        self.btn.setFixedWidth(76)
        self.btn.clicked.connect(self.al_toggle)
        fila.addWidget(self.btn)
        layout.addLayout(fila)
        self.perfil = QComboBox()
        self.perfil.addItems(list(self.PERFILES))
        self.perfil.setCurrentText("Pomodoro 25/5")
        self.perfil.currentTextChanged.connect(self.al_cambiar_perfil)
        layout.addWidget(self.perfil)
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)

    def _hhmm(self) -> str:
        m, s = divmod(max(0, self._restante), 60)
        return f"{m:02d}:{s:02d}"

    def _pintar(self) -> None:
        """Deja el reloj y la etiqueta con el estado de ahora."""
        self.lbl.setText(self._hhmm())
        if not self._andando:
            self.estado.setText("pausado")
        elif self._en_descanso:
            self.estado.setText("descanso")
        else:
            self.estado.setText("estudiar")
        self.lbl.setProperty("dorado", "0" if self._en_descanso else "1")
        self.lbl.style().unpolish(self.lbl)
        self.lbl.style().polish(self.lbl)

    def al_cambiar_perfil(self, nombre: str) -> None:
        """Cambia el perfil y reinicia la cuenta."""
        self._trabajar_perfil(nombre)
        self._andando = False
        self._en_descanso = False
        self._minutos_acumulados = 0.0
        self._restante = self._trabajo * 60
        self.btn.setText("Estudiar")
        self._pintar()

    def _trabajar_perfil(self, nombre: str) -> None:
        """Pone los minutos del perfil sin tocar la cuenta."""
        self._trabajo, self._descanso = self.PERFILES.get(nombre, (25, 5))

    def aplicar_plan(self, nombre: str, trabajo: int = 0, descanso: int = 0) -> None:
        """Aplica el plan elegido en Configuración, si tiene minutos propios."""
        if trabajo <= 0 or descanso <= 0:
            self.PERFILES[nombre] = self.PERFILES.get(nombre, (25, 5))
        else:
            self.PERFILES[nombre] = (trabajo, descanso)
        if self.perfil.findText(nombre) < 0:
            self.perfil.addItem(nombre)
        self.perfil.setCurrentText(nombre)
        self.al_cambiar_perfil(nombre)

    def al_toggle(self) -> None:
        """Arranca o pausa el pomodoro."""
        self._andando = not self._andando
        self.btn.setText("Pausar" if self._andando else "Estudiar")
        if self._andando:
            self._timer.start()
        else:
            self._timer.stop()
        self._pintar()

    def _tick(self) -> None:
        if not self._andando:
            return
        self._restante -= 1
        if not self._en_descanso:
            self._minutos_acumulados += 1 / 60
        if self._restante > 0:
            self._pintar()
            return
        if not self._en_descanso:
            # terminó el tiempo de estudio: se anota y arranca el descanso
            self.termino_ciclo.emit(int(round(self._minutos_acumulados)), False)
            self._minutos_acumulados = 0.0
            self._en_descanso = True
            self._restante = self._descanso * 60
        else:
            self._en_descanso = False
            self._restante = self._trabajo * 60
            self._andando = False
            self.btn.setText("Estudiar")
        self._pintar()


class Ventana(QMainWindow):
    """La ventana de la app."""

    def __init__(self, controlador: Controlador) -> None:
        super().__init__()
        self.controlador = controlador
        self.setWindowTitle("educ")
        self.resize(1200, 760)
        self._pantallas: dict[str, QWidget] = {}
        self._sucias: set[str] = set()
        self._tema = paleta(controlador.config.tema_visual)
        self._construir()

    def _construir(self) -> None:
        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._barra_superior())
        # Apiladas, nunca sueltas: sacar una pantalla con setParent(None)
        # la convertía en una ventana top-level visible (con fondo negro).
        self._contenido = QStackedWidget()
        layout.addWidget(self._contenido, 1)
        self.ir_a("panel")

    def _barra_superior(self) -> QWidget:
        barra = QWidget()
        barra.setObjectName("barra")
        exterior = QVBoxLayout(barra)
        exterior.setContentsMargins(0, 0, 0, 0)
        exterior.setSpacing(2)
        fila1 = QHBoxLayout()
        fila1.setContentsMargins(12, 6, 12, 2)
        fila1.setSpacing(8)
        marca = QLabel("educ")
        marca.setProperty("titulo", "1")
        fila1.addWidget(marca)
        self.selector_materia = QComboBox()
        self.selector_materia.setMinimumWidth(150)
        self.selector_materia.currentTextChanged.connect(self._al_cambiar_materia)
        fila1.addWidget(self.selector_materia)
        self.pomodoro = Pomodoro()
        self.pomodoro.setMinimumWidth(210)
        fila1.addWidget(self.pomodoro)
        fila1.addStretch(1)
        self._boton_cerrar = QPushButton("Cerrar")
        self._boton_cerrar.setToolTip("Cerrar la pestaña actual")
        self._boton_cerrar.setFixedWidth(70)
        self._boton_cerrar.clicked.connect(self.cerrar_pestana_actual)
        fila1.addWidget(self._boton_cerrar)
        self.selector_pestanas = QComboBox()
        self.selector_pestanas.setToolTip("Pestañas cerradas: elegí una para reabrirla")
        self.selector_pestanas.setMinimumWidth(120)
        self.selector_pestanas.currentTextChanged.connect(self._al_reabrir_pestana)
        fila1.addWidget(self.selector_pestanas)
        exterior.addLayout(fila1)
        fila2 = QHBoxLayout()
        fila2.setContentsMargins(12, 2, 12, 6)
        fila2.setSpacing(6)
        fila2.addStretch(1)
        self.botones: dict[str, QPushButton] = {}
        for texto, clave in PESTANAS:
            boton = QPushButton(texto)
            boton.setCheckable(True)
            boton.clicked.connect(lambda _c=False, c=clave: self.ir_a(c))
            fila2.addWidget(boton)
            self.botones[clave] = boton
        fila2.addStretch(1)
        exterior.addLayout(fila2)
        self._llenar_pestanas_cerradas()
        self._llenar_materias()
        self.controlador.tema_cambiado.connect(self._al_cambiar_tema)
        self.controlador.tema_visual_cambiado.connect(self._al_tema_visual)
        self.controlador.clases_cambiadas.connect(self._al_cambiar_clases)
        self.controlador.vista_pedida.connect(self.ir_a)
        self.pomodoro.termino_ciclo.connect(self._al_terminar_ciclo)
        self._aplicar_plan()
        return barra

    def _al_terminar_ciclo(self, minutos: int, descanso: bool) -> None:
        """Anota los minutos de estudio y avisa a la pantalla de Hoy."""
        if descanso or minutos <= 0:
            return
        self.controlador.anotar_minutos(minutos)
        self.marcar_sucia("panel")
        clave = next((c for c, b in self.botones.items() if b.isChecked()), "panel")
        if clave == "panel":
            self.ir_a("panel")

    def _aplicar_plan(self) -> None:
        """Deja el pomodoro con el plan elegido en Configuración."""
        plan = self.controlador.plan_actual()
        if plan is None:
            return
        self.pomodoro.aplicar_plan(plan.nombre, plan.trabajo, plan.descanso)

    def _al_cambiar_clases(self) -> None:
        """Cambió el contenido: las pantallas se reconstruyen al entrar."""
        self._llenar_materias()
        self.marcar_sucia("panel", "clase", "niveles", "podcast", "repaso")
        clave = next((c for c, b in self.botones.items() if b.isChecked()), "panel")
        self.ir_a(clave)

    def _llenar_materias(self) -> None:
        """Pone las materias en el selector, sin disparar el cambio."""
        self.selector_materia.blockSignals(True)
        self.selector_materia.clear()
        for mat in self.controlador.lista_materias():
            self.selector_materia.addItem(mat.nombre or mat.slug, mat.slug)
        activo = self.controlador.materia_slug()
        if activo:
            i = self.selector_materia.findData(activo)
            if i >= 0:
                self.selector_materia.setCurrentIndex(i)
        self.selector_materia.blockSignals(False)

    def _al_cambiar_materia(self, texto: str) -> None:
        """La UI pidió otra materia: se la pasa al controlador y se repinta."""
        slug = self.selector_materia.currentData()
        if not slug:
            return
        self.controlador.al_elegir_materia(str(slug))
        self._llenar_materias()
        clave = next((c for c, b in self.botones.items() if b.isChecked()), "panel")
        self.ir_a(clave)

    def _al_cambiar_tema(self, _titulo: str) -> None:
        """El controlador cambió de tema o de clase: la clase se reconstruye."""
        clave = next((c for c, b in self.botones.items() if b.isChecked()), "panel")
        self.marcar_sucia("clase")
        self.ir_a(clave)

    @Slot(str)
    def _al_tema_visual(self, nombre: str) -> None:
        """Cambia claro/oscuro en toda la app."""
        self.aplicar_tema(paleta(nombre))

    @staticmethod
    def _pausar(pantalla: QWidget | None) -> None:
        """Pausa el reproductor de una pantalla antes de ocultarla o borrarla."""
        if pantalla is not None and hasattr(pantalla, "al_salir"):
            pantalla.al_salir()

    @Slot(str)
    def ir_a(self, clave: str) -> None:
        """Muestra la pantalla pedida, sin sacarla de la ventana."""
        actual = self._contenido.currentWidget()
        clave_actual = next((c for c, w in self._pantallas.items() if w is actual), "")
        if actual is not None and (clave_actual != clave or clave in self._sucias):
            self._pausar(actual)
        for boton in self.botones.values():
            boton.setChecked(False)
        if clave in self.botones:
            self.botones[clave].setChecked(True)
        pantalla = self._pantallas.get(clave)
        if pantalla is None or clave in self._sucias:
            if pantalla is not None:
                self._contenido.removeWidget(pantalla)
                pantalla.setParent(None)
                pantalla.deleteLater()
            pantalla = self._crear(clave)
            self._pantallas[clave] = pantalla
            self._contenido.addWidget(pantalla)
            self._sucias.discard(clave)
        self._contenido.setCurrentWidget(pantalla)

    def marcar_sucia(self, *claves: str) -> None:
        """Pide que esas pantallas se reconstruyan la próxima vez."""
        for clave in claves:
            self._sucias.add(clave)

    def cerrar_pestana_actual(self) -> None:
        """Cierra la pestaña que está abierta (nunca la de «Hoy»)."""
        clave = next((c for c, b in self.botones.items() if b.isChecked()), "panel")
        if clave == "panel":
            self._boton_cerrar.setToolTip("«Hoy» es la pestaña principal: no se cierra")
            return
        pantalla = self._pantallas.pop(clave, None)
        if pantalla is not None:
            self._pausar(pantalla)
            self._contenido.removeWidget(pantalla)
            pantalla.setParent(None)
            pantalla.deleteLater()
        self._sucias.discard(clave)
        self.botones[clave].setVisible(False)
        self._llenar_pestanas_cerradas()
        self.ir_a("panel")

    def abrir_pestana(self, clave: str) -> None:
        """Vuelve a mostrar una pestaña cerrada."""
        if clave in self.botones:
            self.botones[clave].setVisible(True)
        self.ir_a(clave)

    def _llenar_pestanas_cerradas(self) -> None:
        """Pone en el selector las pestañas que están cerradas."""
        self.selector_pestanas.blockSignals(True)
        self.selector_pestanas.clear()
        cerradas = [
            (texto, clave)
            for texto, clave in PESTANAS
            if clave in self.botones and not self.botones[clave].isVisible()
        ]
        self.selector_pestanas.addItem("Reabrir pestaña…", "")
        for texto, clave in cerradas:
            self.selector_pestanas.addItem(texto, clave)
        self.selector_pestanas.setEnabled(bool(cerradas))
        self.selector_pestanas.blockSignals(False)

    def _al_reabrir_pestana(self, _texto: str) -> None:
        """Reabre la pestaña elegida en el selector."""
        clave = self.selector_pestanas.currentData()
        if not clave:
            return
        self.selector_pestanas.setCurrentIndex(0)
        self.abrir_pestana(str(clave))
        self._llenar_pestanas_cerradas()

    def _crear(self, clave: str) -> QWidget:
        if clave == "panel":
            return pantallas.Panel(self.controlador)
        if clave == "clase":
            return pantallas.PantallaClase(self.controlador)
        if clave == "niveles":
            return pantallas.Niveles(self.controlador)
        if clave == "podcast":
            return pantallas.Podcast(self.controlador)
        if clave == "planes":
            return pantallas.Planes(self.controlador)
        if clave == "repaso":
            return pantallas.Repaso(self.controlador)
        if clave == "config":
            return pantallas.ConfigPantalla(self.controlador)
        return pantallas.Pantalla(self.controlador)

    def closeEvent(self, evento: object) -> None:
        """Frena audio/video antes de cerrar, para que Qt no destruya un player activo."""
        self._pausar(self._contenido.currentWidget())
        super().closeEvent(evento)  # type: ignore[arg-type]

    def aplicar_tema(self, p: Paleta) -> None:
        """Aplica la paleta a toda la app."""
        self._tema = p
        app = cast(QApplication | None, QApplication.instance())
        if app is not None:
            app.setStyleSheet(qss(p))
            app.setProperty("educ_fondo_video", p.superficie2)


def aplicar_tema_a_app(app: QApplication, p: Paleta) -> None:
    """Pone la hoja de estilos en la aplicación."""
    app.setStyleSheet(qss(p))
    app.setProperty("educ_fondo_video", p.superficie2)
