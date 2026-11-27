"""Reproductor del video o del audio de un tema, dentro de la app.

Antes el video se abría con mpv en una ventana aparte, que no se podía cerrar
desde educ. Ahora se reproduce en un widget propio, con play, pausa,
pantalla completa, mini reproductor y cierre.

El video se crea recién cuando se aprieta «Reproducir»: un widget vacío
pinta un rectángulo negro grande en Wayland y hacía que la app pareciera
colgada apenas se abría la pestaña Clase.

En Wayland/Hyprland, QVideoWidget crea una surface nativa: el frame sale
estirado, el texto se duplica y el resto de la ventana queda negro. Por eso
los frames se pintan con QPainter en un QWidget común (LienzoVideo), sin
surface nativa ni ventanas hijas. El mismo lienzo se mueve a una ventana
aparte para pantalla completa o mini, sin crear otro reproductor.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer, QVideoFrame, QVideoSink
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

FONDO = "#241B2E"


def _fondo() -> str:
    """El color del lienzo sigue al tema claro/oscuro de la app."""
    app = QApplication.instance()
    if app is None:
        return FONDO
    color = app.property("educ_fondo_video")
    return str(color) if color else FONDO


class LienzoVideo(QWidget):
    """Muestra frames de video dibujados a mano, sin surface nativa."""

    def __init__(
        self,
        parent: QWidget | None = None,
        al_doble_clic: object = None,
    ) -> None:
        super().__init__(parent)
        self._al_doble_clic = al_doble_clic
        self._imagen = QImage()
        self.setMinimumHeight(220)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setStyleSheet(f"background-color: {_fondo()}; border-radius: 8px;")

    def mostrar(self, frame: QVideoFrame) -> None:
        """Guarda el frame si es de software y legible; si no, lo descarta.

        Llamar a ``toImage()`` sobre un frame de hardware (RhiTextureHandle)
        puede terminar en SIGSEGV dentro de Qt antes de que Python pueda
        atrapar nada. Con el decode por software los frames llegan sin handle.
        """
        if not frame.isValid() or not frame.isReadable():
            return
        if frame.handleType() != QVideoFrame.HandleType.NoHandle:
            return
        try:
            imagen = frame.toImage()
        except Exception:  # noqa: BLE001 -Qt puede fallar al convertir
            return
        if imagen.isNull():
            return
        self._imagen = imagen.copy()
        self.update()

    def limpiar(self) -> None:
        """Saca el último frame al cerrar el video."""
        self._imagen = QImage()
        self.update()

    def paintEvent(self, evento: object) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(_fondo()))
        if not self._imagen.isNull():
            marco = self._imagen.scaled(
                self.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            x = (self.width() - marco.width()) // 2
            y = (self.height() - marco.height()) // 2
            painter.drawImage(x, y, marco)
        painter.end()

    def mouseDoubleClickEvent(self, evento: object) -> None:
        """Doble clic: alterna pantalla completa, como en YouTube."""
        if self._al_doble_clic is not None:
            self._al_doble_clic()  # type: ignore[operator]


def _hhmm(ms: int) -> str:
    segundos = max(0, ms // 1000)
    return f"{segundos // 60:02d}:{segundos % 60:02d}"


class VentanaVideo(QWidget):
    """Ventana flotante: pantalla completa o mini, con controles visibles."""

    def __init__(
        self,
        lienzo: LienzoVideo,
        al_cerrar: object,
        reproductor: Reproductor,
    ) -> None:
        super().__init__(None)
        self.setWindowTitle("Video")
        self._al_cerrar = al_cerrar
        self._repro = reproductor
        self._arrastrando = False
        disposicion = QVBoxLayout(self)
        disposicion.setContentsMargins(0, 0, 0, 0)
        disposicion.setSpacing(0)
        disposicion.addWidget(lienzo, 1)
        barra = QWidget(self)
        barra.setStyleSheet("background-color: #1B1522;")
        fila = QHBoxLayout(barra)
        fila.setContentsMargins(10, 6, 10, 6)
        fila.setSpacing(6)
        atras = QPushButton("−10 s")
        atras.clicked.connect(self._repro.retroceder)
        fila.addWidget(atras)
        self._boton_play = QPushButton("Pausa")
        self._boton_play.clicked.connect(self._repro.alternar_play)
        fila.addWidget(self._boton_play)
        adelante = QPushButton("+10 s")
        adelante.clicked.connect(self._repro.avanzar)
        fila.addWidget(adelante)
        self._barra = QSlider(Qt.Orientation.Horizontal)
        self._barra.setRange(0, max(0, reproductor.duracion() // 1000))
        self._barra.sliderPressed.connect(self._empezo_arrastre)
        self._barra.sliderReleased.connect(self._termino_arrastre)
        fila.addWidget(self._barra, 1)
        self._tiempo = QLabel("0:00 / 0:00")
        self._tiempo.setStyleSheet("color: #F7F3FA;")
        fila.addWidget(self._tiempo)
        salir = QPushButton("Salir")
        salir.clicked.connect(self._cerrar)
        fila.addWidget(salir)
        disposicion.addWidget(barra)
        medio = reproductor.medio
        medio.positionChanged.connect(self._al_posicion)
        medio.durationChanged.connect(self._al_duracion)

    def _cerrar(self) -> None:
        self._al_cerrar()  # type: ignore[operator]

    def _empezo_arrastre(self) -> None:
        self._arrastrando = True

    def _termino_arrastre(self) -> None:
        self._arrastrando = False
        self._repro.saltar_a_segundo(self._barra.value())

    def _al_duracion(self, ms: int) -> None:
        self._barra.setRange(0, max(0, ms // 1000))

    def _al_posicion(self, ms: int) -> None:
        if not self._arrastrando:
            self._barra.blockSignals(True)
            self._barra.setValue(ms // 1000)
            self._barra.blockSignals(False)
        estado = self._repro.medio.playbackState()
        en_play = estado == QMediaPlayer.PlaybackState.PlayingState
        self._boton_play.setText("Pausa" if en_play else "Reproducir")
        self._tiempo.setText(f"{_hhmm(ms)} / {_hhmm(self._repro.duracion())}")

    def keyPressEvent(self, evento: object) -> None:
        if evento.key() == Qt.Key.Key_Escape:  # type: ignore[attr-defined]
            self._cerrar()
        elif evento.key() == Qt.Key.Key_Space:  # type: ignore[attr-defined]
            self._repro.alternar_play()
        elif evento.key() == Qt.Key.Key_Left:  # type: ignore[attr-defined]
            self._repro.retroceder()
        elif evento.key() == Qt.Key.Key_Right:  # type: ignore[attr-defined]
            self._repro.avanzar()
        else:
            super().keyPressEvent(evento)  # type: ignore[arg-type]

    def closeEvent(self, evento: object) -> None:
        self._al_cerrar()  # type: ignore[operator]
        super().closeEvent(evento)  # type: ignore[arg-type]


class Reproductor(QFrame):
    """Video o audio con controles: play, pausa, full, mini y cerrar."""

    def __init__(self, ruta: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("tarjeta")
        self.setProperty("borde", "1")
        self._ruta = ruta
        self._es_audio = ruta.lower().endswith((".mp3", ".wav", ".ogg", ".m4a", ".flac"))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)
        self._salida: LienzoVideo | None = None
        self._placeholder: QLabel | None = None
        self._ventana: VentanaVideo | None = None
        self._modo = ""
        self._medio = QMediaPlayer(self)
        self._audio = QAudioOutput(self)
        self._medio.setAudioOutput(self._audio)
        self._audio.setVolume(0.8)
        self._sink: QVideoSink | None = None
        if not self._es_audio:
            self._sink = QVideoSink(self)
            self._sink.videoFrameChanged.connect(self._mostrar_frame)
            self._medio.setVideoSink(self._sink)
        if self._es_audio:
            aviso = QLabel("audio: " + Path(ruta).name)
            aviso.setProperty("tenue", "1")
            layout.addWidget(aviso)
            self._medio.setSource(QUrl.fromLocalFile(str(Path(ruta).resolve())))
        else:
            self._placeholder = self._label_espera()
            layout.addWidget(self._placeholder)
        fila = QHBoxLayout()
        self._btn_play = QPushButton("Reproducir")
        self._btn_play.setFixedWidth(90)
        self._btn_play.clicked.connect(self.al_play)
        fila.addWidget(self._btn_play)
        self._btn_pausa = QPushButton("Pausa")
        self._btn_pausa.setFixedWidth(70)
        self._btn_pausa.clicked.connect(self.al_pausa)
        fila.addWidget(self._btn_pausa)
        self._btn_atras = QPushButton("−10 s")
        self._btn_atras.clicked.connect(self.retroceder)
        fila.addWidget(self._btn_atras)
        self._btn_adelante = QPushButton("+10 s")
        self._btn_adelante.clicked.connect(self.avanzar)
        fila.addWidget(self._btn_adelante)
        self._btn_full = QPushButton("Pantalla completa")
        self._btn_full.clicked.connect(self.al_pantalla_completa)
        fila.addWidget(self._btn_full)
        self._btn_mini = QPushButton("Mini")
        self._btn_mini.setFixedWidth(60)
        self._btn_mini.clicked.connect(self.al_mini)
        fila.addWidget(self._btn_mini)
        fila.addStretch(1)
        layout.addLayout(fila)
        self._error: str | None = None
        self._medio.errorChanged.connect(self._al_error)

    def _label_espera(self) -> QLabel:
        """El hueco del video antes de que se pida reproducirlo."""
        etiqueta = QLabel("Video listo. Presioná «Reproducir» para verlo.")
        etiqueta.setProperty("tenue", "1")
        etiqueta.setAlignment(Qt.AlignmentFlag.AlignCenter)
        etiqueta.setMinimumHeight(220)
        return etiqueta

    def _mostrar_frame(self, frame: QVideoFrame) -> None:
        """Entrega el frame al lienzo, si ya existe."""
        if self._salida is not None:
            self._salida.mostrar(frame)

    def _asegurar_salida(self) -> None:
        """Crea el lienzo recién cuando hace falta, sin negro permanente."""
        if self._es_audio or self._salida is not None:
            return
        salida = LienzoVideo(self, al_doble_clic=self._alternar_full)
        layout = self.layout()
        assert isinstance(layout, QVBoxLayout)
        if self._placeholder is not None:
            layout.replaceWidget(self._placeholder, salida)
            self._placeholder.hide()
            self._placeholder.setParent(None)
            self._placeholder.deleteLater()
            self._placeholder = None
        else:
            layout.insertWidget(0, salida)
        self._salida = salida
        self._medio.setSource(QUrl.fromLocalFile(str(Path(self._ruta).resolve())))

    def _al_error(self) -> None:
        """Anota el error de Qt para poder mostrarlo."""
        self._error = self._medio.errorString()

    @property
    def error(self) -> str | None:
        """El error de reproducción, si lo hubo."""
        return self._error

    def al_play(self) -> None:
        """Arranca o reanuda."""
        self._asegurar_salida()
        self._medio.play()

    def al_pausa(self) -> None:
        """Pausa."""
        self._medio.pause()

    def al_salir(self) -> None:
        """Al cambiar de pantalla: trae el lienzo y pausa, sin soltar el source."""
        self.al_volver()
        self._medio.pause()

    @property
    def medio(self) -> QMediaPlayer:
        """El reproductor de Qt, para conectar controles externos."""
        return self._medio

    def duracion(self) -> int:
        """Duración en milisegundos (0 si aún no se conoce)."""
        return max(0, self._medio.duration())

    def saltar_a_segundo(self, segundo: int) -> None:
        """Va a un segundo del video."""
        self._medio.setPosition(max(0, min(self.duracion(), segundo * 1000)))

    def retroceder(self) -> None:
        """Retrocede 10 segundos."""
        self.saltar_a_segundo(self._medio.position() // 1000 - 10)

    def avanzar(self) -> None:
        """Avanza 10 segundos."""
        self.saltar_a_segundo(self._medio.position() // 1000 + 10)

    def alternar_play(self) -> None:
        """Reproducir/Pausa con un solo botón."""
        if self._medio.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.al_pausa()
        else:
            self.al_play()

    def _alternar_full(self) -> None:
        """Doble clic en el video: entra o sale de pantalla completa."""
        self.al_pantalla_completa()

    def al_pantalla_completa(self) -> None:
        """Pasa el video a pantalla completa, o lo devuelve."""
        self._mover("full")

    def al_mini(self) -> None:
        """Pasa el video a una ventanita flotante, o lo devuelve."""
        self._mover("mini")

    def _mover(self, modo: str) -> None:
        """Mueve el mismo lienzo a una ventana full/mini o lo trae de vuelta."""
        if self._es_audio:
            return
        if self._ventana is not None and self._modo == modo:
            self.al_volver()
            return
        self.al_volver()
        self._asegurar_salida()
        lienzo = self._salida
        if lienzo is None:
            return
        layout = self.layout()
        assert isinstance(layout, QVBoxLayout)
        layout.removeWidget(lienzo)
        lienzo.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        ventana = VentanaVideo(lienzo, self.al_volver, self)
        self._ventana = ventana
        self._modo = modo
        if modo == "full":
            ventana.showFullScreen()
        else:
            ventana.setWindowFlags(
                Qt.WindowType.Window | Qt.WindowType.WindowStaysOnTopHint
            )
            ventana.resize(400, 260)
            ventana.show()
        self._btn_full.setText(
            "Salir de pantalla completa" if modo == "full" else "Pantalla completa"
        )
        self._btn_mini.setText("Volver" if modo == "mini" else "Mini")

    def al_volver(self) -> None:
        """Trae el lienzo de vuelta a la tarjeta de la clase."""
        ventana = self._ventana
        if ventana is None:
            return
        self._ventana = None
        self._modo = ""
        lienzo = self._salida
        if lienzo is not None:
            flotante = ventana.layout()
            assert isinstance(flotante, QVBoxLayout)
            flotante.removeWidget(lienzo)
            lienzo.setParent(None)
            lienzo.setSizePolicy(
                QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
            )
            layout = self.layout()
            assert isinstance(layout, QVBoxLayout)
            layout.insertWidget(0, lienzo)
        ventana.close()
        ventana.deleteLater()
        self._btn_full.setText("Pantalla completa")
        self._btn_mini.setText("Mini")

    def cerrar(self) -> None:
        """Frena y suelta el reproductor."""
        self.al_volver()
        self._medio.stop()
        self._medio.setSource(QUrl())
        if self._salida is not None:
            salida = self._salida
            self._salida = None
            salida.limpiar()
            layout = self.layout()
            assert isinstance(layout, QVBoxLayout)
            layout.removeWidget(salida)
            salida.setParent(None)
            salida.deleteLater()
        if not self._es_audio and self._placeholder is None:
            self._placeholder = self._label_espera()
            layout = self.layout()
            assert isinstance(layout, QVBoxLayout)
            layout.insertWidget(0, self._placeholder)


def mpv_disponible() -> bool:
    """Dice si mpv está instalado (para el modo externo, si se pide)."""
    return bool(shutil.which("mpv"))
