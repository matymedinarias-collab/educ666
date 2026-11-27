"""Widgets de la interfaz. Solo dibujan: emiten señales, no tocan la lógica."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class Tarjeta(QFrame):
    """Tarjeta con borde redondeado, hecha con layout (sin coordenadas fijas)."""

    def __init__(self, parent: QWidget | None = None, borde: bool = True) -> None:
        super().__init__(parent)
        self.setObjectName("tarjeta")
        self.setProperty("borde", "1" if borde else "0")
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(16, 14, 16, 14)
        self._layout.setSpacing(10)

    def agregar(self, widget: QWidget) -> None:
        """Añade un widget a la tarjeta."""
        self._layout.addWidget(widget)

    def agregar_layout(self, layout: QVBoxLayout | QHBoxLayout) -> None:
        """Añade un layout a la tarjeta."""
        self._layout.addLayout(layout)


class TarjetaClase(QFrame):
    """Cabecera de una clase: número grande, nombre y dominio, bien visible."""

    def __init__(self, numero: int, nombre: str, dominio: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("tarjeta")
        self.setProperty("borde", "1")
        self.setProperty("clase", "1")
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(18, 14, 18, 14)
        self._layout.setSpacing(10)
        cabeza = QHBoxLayout()
        cabeza.setSpacing(14)
        circulo = QLabel(f"{numero:02d}")
        circulo.setObjectName("numero_clase")
        circulo.setProperty("dorado", "1" if dominio >= 80 else "0")
        cabeza.addWidget(circulo)
        columna = QVBoxLayout()
        columna.setSpacing(4)
        titulo = QLabel(nombre)
        titulo.setProperty("titulo", "1")
        columna.addWidget(titulo)
        barra = Barra(self, alto=10)
        barra.setValue(dominio)
        columna.addWidget(barra)
        columna.addWidget(Etiqueta(f"dominio {dominio}%", "tenue"))
        cabeza.addLayout(columna, 1)
        self._layout.addLayout(cabeza)

    def agregar(self, widget: QWidget) -> None:
        """Añade un widget debajo de la cabecera, ocupando todo el ancho."""
        self._layout.addWidget(widget)

    def agregar_layout(self, layout: QVBoxLayout | QHBoxLayout) -> None:
        """Añade un layout debajo de la cabecera."""
        self._layout.addLayout(layout)


class Seccion(QFrame):
    """Una sección de la clase: rótulo propio y contenido, separada del resto."""

    COLORES = ("acento", "dorado", "acento", "dorado", "acento")

    def __init__(self, rotulo: str, parent: QWidget | None = None, color: str = "acento") -> None:
        super().__init__(parent)
        self.setObjectName("tarjeta")
        self.setProperty("borde", "1")
        self.setProperty("seccion", "1")
        self.setProperty("color", color)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(16, 12, 16, 14)
        self._layout.setSpacing(10)
        cabeza = QHBoxLayout()
        cabeza.setSpacing(8)
        paso = QLabel(rotulo.split("·")[0].strip())
        paso.setProperty("dorado", "1")
        paso.setProperty("paso", "1")
        cabeza.addWidget(paso)
        titulo = QLabel(rotulo.split("·", 1)[1].strip() if "·" in rotulo else "")
        titulo.setProperty("seccion_titulo", "1")
        cabeza.addWidget(titulo)
        cabeza.addStretch(1)
        self._layout.addLayout(cabeza)
        self._linea = QFrame(self)
        self._linea.setObjectName("linea_seccion")
        self._linea.setFixedHeight(1)
        self._layout.addWidget(self._linea)

    def agregar(self, widget: QWidget) -> None:
        """Añade contenido a la sección."""
        self._layout.addWidget(widget)

    def agregar_layout(self, layout: QVBoxLayout | QHBoxLayout) -> None:
        """Añade un layout a la sección."""
        self._layout.addLayout(layout)


class Grilla(QWidget):
    """Columnas de tarjetas, con separación visible entre ellas.

    `columnas` dice cuántas columnas hay; por defecto dos.
    """

    def __init__(self, parent: QWidget | None = None, columnas: int = 2) -> None:
        super().__init__(parent)
        self._columnas = max(1, int(columnas))
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        self._layouts: list[QVBoxLayout] = []
        for _ in range(self._columnas):
            columna = QVBoxLayout()
            columna.setSpacing(14)
            layout.addLayout(columna, 1)
            self._layouts.append(columna)

    def agregar(self, widget: QWidget, columna: int = 0) -> None:
        """Pone una tarjeta en la columna dicha (0 = izquierda)."""
        self._layouts[columna % self._columnas].addWidget(widget)

    def agregar_layout(self, layout: QVBoxLayout | QHBoxLayout, columna: int = 0) -> None:
        """Pone un layout en la columna dicha."""
        self._layouts[columna % self._columnas].addLayout(layout)


class Etiqueta(QLabel):
    """Texto con estilo por nombre de propiedad."""

    def __init__(
        self, texto: str = "", estilo: str = "normal", parent: QWidget | None = None
    ) -> None:
        super().__init__(texto, parent)
        if estilo == "titulo":
            self.setProperty("titulo", "1")
            fuente = QFont(self.font())
            fuente.setPointSize(19)
            fuente.setBold(True)
            self.setFont(fuente)
        elif estilo == "tenue":
            self.setProperty("tenue", "1")
        elif estilo == "dorado":
            self.setProperty("dorado", "1")


class Boton(QPushButton):
    """Botón con variante de color (normal, acento, peligro)."""

    def __init__(
        self,
        texto: str,
        parent: QWidget | None = None,
        variante: str = "normal",
        callback: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(texto, parent)
        self.setProperty("acento", "1" if variante == "acento" else "0")
        self.setProperty("peligro", "1" if variante == "peligro" else "0")
        if callback is not None:
            self.clicked.connect(callback)


class Barra(QProgressBar):
    """Barra de progreso, sin texto por defecto."""

    def __init__(self, parent: QWidget | None = None, alto: int = 8) -> None:
        super().__init__(parent)
        self.setObjectName("barra")
        self.setFixedHeight(alto)
        self.setTextVisible(False)
        self.setValue(0)


class MazoTarjetas(QWidget):
    """Una tarjeta a la vez, con voltear y siguiente."""

    voltear_pedido = Signal()
    siguiente_pedido = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self._texto = Etiqueta("")
        self._texto.setWordWrap(True)
        self._texto.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self._texto.setMinimumHeight(90)
        layout.addWidget(self._texto)
        self._ayuda = Etiqueta("", "tenue")
        layout.addWidget(self._ayuda)
        fila = QHBoxLayout()
        fila.addWidget(Boton("Voltear", self, "normal", self.voltear_pedido.emit))
        fila.addWidget(Boton("Siguiente", self, "acento", self.siguiente_pedido.emit))
        fila.addStretch(1)
        layout.addLayout(fila)

    def mostrar(self, frente: str, reverso: str, pie: str) -> None:
        """Muestra el frente y guarda el reverso."""
        self._frente = frente
        self._reverso = reverso
        self._volteada = False
        self._texto.setText(frente)
        self._texto.setProperty("dorado", "0")
        self._texto.style().unpolish(self._texto)
        self._texto.style().polish(self._texto)
        self._ayuda.setText(pie)

    def voltear(self) -> None:
        """Da vuelta la tarjeta."""
        self._volteada = not self._volteada
        self._texto.setText(self._reverso if self._volteada else self._frente)
        self._texto.setProperty("dorado", "1" if self._volteada else "0")
        self._texto.style().unpolish(self._texto)
        self._texto.style().polish(self._texto)
        self._ayuda.setText("¿te la sabías?" if self._volteada else "tocá para dar vuelta")
