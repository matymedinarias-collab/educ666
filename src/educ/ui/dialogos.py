"""Diálogos de la app: materia nueva y contenido de un tema.

Los diálogos juntan lo que el usuario escribe con lo que el controlador sabe
hacer; no tocan la lógica por su cuenta.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

if TYPE_CHECKING:  # pragma: no cover - solo para el type checker
    from educ.ui.controlador import Controlador

FILTRO_ARCHIVOS = (
    "Apuntes (*.pdf *.docx *.txt *.md *.html *.htm *.py *.csv *.json "
    "*.mp4 *.mkv *.webm *.avi *.mov)"
)


class DialogoMateriaNueva(QDialog):
    """Crear una materia: nombre, alcance y si los temas los arma la IA.

    Con «Armar con IA» se pide la lista de temas al modelo; con « Voy a subir
    mis apuntes» se crea la materia vacía y se abre el diálogo de contenido.
    """

    def __init__(self, controlador: Controlador, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controlador = controlador
        self.setWindowTitle("Materia nueva")
        self.setMinimumWidth(520)
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.addWidget(QLabel("Nombre de la materia"))
        self.nombre = QLineEdit()
        self.nombre.setPlaceholderText("por ejemplo: Historia del arte")
        layout.addWidget(self.nombre)
        layout.addWidget(QLabel("¿Qué entra? (opcional)"))
        self.alcance = QPlainTextEdit()
        self.alcance.setPlaceholderText("por ejemplo: hasta el Renacimiento")
        self.alcance.setMaximumHeight(70)
        layout.addWidget(self.alcance)
        layout.addWidget(QLabel("¿Cuántos temas querés?"))
        self.cantidad = QComboBox()
        self.cantidad.addItems(["6", "8", "10", "12", "15"])
        self.cantidad.setCurrentText("10")
        layout.addWidget(self.cantidad)
        self.estado = QLabel("")
        self.estado.setProperty("tenue", "1")
        layout.addWidget(self.estado)
        fila = QHBoxLayout()
        self.boton_ia = QPushButton("Armar con IA")
        self.boton_ia.setProperty("acento", "1")
        self.boton_ia.clicked.connect(self._crear_con_ia)
        fila.addWidget(self.boton_ia)
        self.boton_archivos = QPushButton("Voy a subir mis apuntes")
        self.boton_archivos.clicked.connect(self._crear_vacia)
        fila.addWidget(self.boton_archivos)
        cancelar = QPushButton("Cancelar", self)
        cancelar.clicked.connect(self.reject)
        fila.addWidget(cancelar)
        layout.addLayout(fila)

    def _datos(self) -> tuple[str, str, int]:
        """Lo que escribió el usuario, ya limpio."""
        return (
            self.nombre.text().strip(),
            self.alcance.toPlainText().strip(),
            int(self.cantidad.currentText()),
        )

    def _crear_con_ia(self) -> None:
        """Pide los temas a la IA y deja la materia lista."""
        nombre, alcance, cantidad = self._datos()
        if not nombre:
            self.estado.setText("Ponéle un nombre a la materia.")
            return
        self.estado.setText("pensando…")
        self.boton_ia.setEnabled(False)
        try:
            res = self.controlador.crear_materia(nombre, alcance, cantidad)
        finally:
            self.boton_ia.setEnabled(True)
        self.estado.setText(res.resumen())
        if not res.ok:
            return
        nueva = next(
            (m for m in self.controlador.lista_materias() if m.slug == res.slug), None
        )
        if nueva is not None:
            self.controlador.al_elegir_materia(nueva.slug)
        self.accept()

    def _crear_vacia(self) -> None:
        """Crea la materia sin temas y abre el diálogo para subir apuntes."""
        nombre, _alcance, _cantidad = self._datos()
        if not nombre:
            self.estado.setText("Ponéle un nombre a la materia.")
            return
        res = self.controlador.crear_materia(nombre)
        if not res.ok:
            self.estado.setText(res.resumen())
            return
        nueva = next(
            (m for m in self.controlador.lista_materias() if m.slug == res.slug), None
        )
        if nueva is not None:
            self.controlador.al_elegir_materia(nueva.slug)
        self.accept()
        DialogoContenido(self.controlador, self.parentWidget()).exec()


class DialogoContenido(QDialog):
    """Contenido de un tema: elegirlo de la lista o subir apuntes.

    Se usa tanto al crear una materia vacía como para meter un tema nuevo en
    una materia que ya existe.
    """

    def __init__(self, controlador: Controlador, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controlador = controlador
        self.setWindowTitle("Contenido del tema")
        self.setMinimumWidth(560)
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.addWidget(QLabel("Tema"))
        self.tema = QComboBox()
        self._llenar_temas()
        layout.addWidget(self.tema)
        self.nuevo_tema = QLineEdit()
        self.nuevo_tema.setPlaceholderText("o escribí un tema nuevo (ej.: 3_Guerra_fria)")
        layout.addWidget(self.nuevo_tema)
        self.solo_archivos = QCheckBox("El contenido está en los archivos que suba")
        self.solo_archivos.setChecked(True)
        layout.addWidget(self.solo_archivos)
        self.estado = QLabel("")
        self.estado.setProperty("tenue", "1")
        layout.addWidget(self.estado)
        fila = QHBoxLayout()
        self.boton_subir = QPushButton("Subir apuntes")
        self.boton_subir.setProperty("acento", "1")
        self.boton_subir.clicked.connect(self._subir)
        fila.addWidget(self.boton_subir)
        self.boton_ia = QPushButton("Generar con IA")
        self.boton_ia.clicked.connect(self._generar)
        fila.addWidget(self.boton_ia)
        cerrar = QPushButton("Cerrar", self)
        cerrar.clicked.connect(self.accept)
        fila.addWidget(cerrar)
        layout.addLayout(fila)

    def _llenar_temas(self) -> None:
        """Los temas de la materia, con el primero elegido."""
        self.tema.clear()
        self.tema.addItems(self.controlador.temas())
        if not self.controlador.temas():
            self.tema.addItem("(sin temas todavía)")

    def _titulo(self) -> str:
        """El tema elegido o el escrito a mano."""
        escrito = self.nuevo_tema.text().strip()
        if escrito:
            return escrito
        actual = self.tema.currentText()
        return "" if actual.startswith("(") else actual

    def _subir(self) -> None:
        """Junta los archivos elegidos y genera el contenido con IA."""
        titulo = self._titulo()
        if not titulo:
            self.estado.setText("Elegí o escribí un tema.")
            return
        rutas, _ = QFileDialog.getOpenFileNames(self, "Apuntes del tema", str(Path.home()), FILTRO_ARCHIVOS)
        if not rutas:
            return
        self.estado.setText("leyendo los apuntes…")
        self.boton_subir.setEnabled(False)
        try:
            self.controlador.generar_contenido_de_tema(titulo, archivos=rutas)
        finally:
            self.boton_subir.setEnabled(True)
        self.estado.setText(f"Listo: {titulo}")
        self._llenar_temas()
        self._aviso_ventana()

    def _generar(self) -> None:
        """Genera el contenido del tema con IA, sin archivos."""
        titulo = self._titulo()
        if not titulo:
            self.estado.setText("Elegí o escribí un tema.")
            return
        self.estado.setText("pensando…")
        self.boton_ia.setEnabled(False)
        try:
            self.controlador.generar_contenido_de_tema(titulo)
        finally:
            self.boton_ia.setEnabled(True)
        self.estado.setText(f"Listo: {titulo}")
        self._llenar_temas()
        self._aviso_ventana()

    def _aviso_ventana(self) -> None:
        """Avisa a la ventana para que reconstruya las pantallas."""
        ventana = self._ventana()
        if ventana is not None:
            ventana.marcar_sucia("panel", "clase", "niveles", "podcast", "repaso")
            ventana._llenar_materias()

    def _ventana(self) -> Any:
        """La ventana de la app, si el diálogo cuelga de ella."""
        actual: QWidget | None = self
        from educ.ui.ventana import Ventana

        while actual is not None:
            if isinstance(actual, Ventana):
                return actual
            actual = actual.parentWidget()
        return None
