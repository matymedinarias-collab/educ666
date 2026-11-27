"""Pantallas de la app. Cada una recibe el controlador y emite intenciones."""

from __future__ import annotations

import re
from functools import partial
from pathlib import Path
from textwrap import wrap
from threading import Thread
from typing import TYPE_CHECKING, Any, cast

from PySide6.QtCore import QTimer, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QPlainTextEdit,
    QRadioButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from educ.ui.widgets import (
    Barra,
    Boton,
    Etiqueta,
    Grilla,
    Seccion,
    Tarjeta,
    TarjetaClase,
)

if TYPE_CHECKING:  # pragma: no cover - solo para el type checker
    from educ.ui.controlador import Controlador
    from educ.ui.ventana import Ventana

from educ.core import preguntas
from educ.services import ensenanza, material, podcast, voz
from educ.services.reproducir import Reproductor


def material_nombre(titulo: str) -> str:
    """Nombre bonito de un título de tema, sin importar el material de nuevo."""
    return material.nombre_de_titulo(titulo)


class Pantalla(QWidget):
    """Base de todas las pantallas."""

    def __init__(self, controlador: Controlador, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.controlador = controlador
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(12)
        self._scroll = QScrollArea(self)
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self._centro = QWidget()
        centro_layout = QHBoxLayout(self._centro)
        centro_layout.setContentsMargins(0, 0, 0, 0)
        centro_layout.addStretch(1)
        self._cuerpo = QWidget()
        self._cuerpo.setMaximumWidth(1000)
        self._cuerpo_layout = QVBoxLayout(self._cuerpo)
        self._cuerpo_layout.setContentsMargins(4, 4, 4, 4)
        self._cuerpo_layout.setSpacing(14)
        self._cuerpo_layout.addStretch(1)
        centro_layout.addWidget(self._cuerpo)
        centro_layout.addStretch(1)
        self._scroll.setWidget(self._centro)
        layout.addWidget(self._scroll)

    def agregar(self, widget: QWidget) -> None:
        """Inserta un widget antes del estiramiento final."""
        self._cuerpo_layout.insertWidget(self._cuerpo_layout.count() - 1, widget)

    def agregar_layout(self, layout: QHBoxLayout | QVBoxLayout) -> None:
        """Inserta un layout antes del estiramiento final."""
        self._cuerpo_layout.insertLayout(self._cuerpo_layout.count() - 1, layout)

    def encabezado(self, titulo: str, subtitulo: str = "") -> None:
        """Pone el título y el selector de tema de la pantalla."""
        self.agregar(Etiqueta(titulo, "titulo"))
        if subtitulo:
            self.agregar(Etiqueta(subtitulo, "tenue"))
        self.agregar(self._selector_tema())

    def _selector_tema(self) -> QWidget:
        fila = QWidget()
        layout = QHBoxLayout(fila)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(Etiqueta("Tema:", "tenue"))
        self.tema_selector = QComboBox()
        self.tema_selector.addItems(self.controlador.temas())
        self.tema_selector.currentTextChanged.connect(self.controlador.al_elegir_tema)
        layout.addWidget(self.tema_selector)
        layout.addStretch(1)
        return fila


class Panel(Pantalla):
    """La pantalla de inicio: estado y ruta de hoy."""

    def __init__(self, controlador: Controlador, parent: QWidget | None = None) -> None:
        super().__init__(controlador, parent)
        self.encabezado("Hoy", "tu ruta de estudio")
        self._boton_materia_nueva()
        self._tarjetas_estado()
        self._ruta_hoy()
        self._cargar_carpeta()

    def _boton_materia_nueva(self) -> None:
        """El botón de siempre: crear una materia con IA."""
        tarjeta = Tarjeta()
        tarjeta.agregar(Etiqueta("¿Falta una materia?", "dorado"))
        tarjeta.agregar(
            Etiqueta(
                "Ponéle el nombre y la IA te arma los temas. Después podés "
                "subir tus apuntes para que el contenido quede con tu material.",
                "tenue",
            )
        )
        tarjeta.agregar(
            Boton("Materia nueva", variante="acento", callback=self._materia_nueva)
        )
        self.agregar(tarjeta)

    def _materia_nueva(self) -> None:
        """Abre el diálogo de materia nueva."""
        from educ.ui.dialogos import DialogoMateriaNueva

        DialogoMateriaNueva(self.controlador, self).exec()

    def _tarjetas_estado(self) -> None:
        stats = self.controlador.estadisticas()
        fila = Grilla(columnas=4)
        for i, (titulo, valor) in enumerate(
            (
                ("NIVEL", str(stats.get("nivel", 1))),
                ("XP", str(stats.get("xp", 0))),
                ("RACHA", str(stats.get("racha", 0))),
                ("MINUTOS HOY", str(stats.get("minutos_hoy", 0))),
            )
        ):
            tarjeta = Tarjeta()
            tarjeta.agregar(Etiqueta(titulo, "tenue"))
            tarjeta.agregar(Etiqueta(valor, "dorado"))
            fila.agregar(tarjeta, i)
        self.agregar(fila)
        total = self.controlador.dominio_total()
        tarjeta_total = Tarjeta()
        tarjeta_total.agregar(Etiqueta("DOMINIO DE LA MATERIA", "tenue"))
        barra = Barra(self, alto=12)
        barra.setValue(total)
        tarjeta_total.agregar(barra)
        tarjeta_total.agregar(Etiqueta(f"{total}% · se evalúa al completar cada clase", "tenue"))
        self.agregar(tarjeta_total)

    def _ruta_hoy(self) -> None:
        self.agregar(Etiqueta("RUTA DE HOY", "tenue"))
        tarjeta = Tarjeta()
        for paso in self.controlador.ruta_hoy():
            fila = QHBoxLayout()
            fila.addWidget(Etiqueta(paso["titulo"]))
            fila.addWidget(Etiqueta(paso.get("detalle", ""), "tenue"))
            fila.addStretch(1)
            fila.addWidget(
                Boton(
                    paso["boton"],
                    variante="acento",
                    callback=partial(self.controlador.ir, str(paso["vista"])),
                )
            )
            tarjeta.agregar_layout(fila)
        self.agregar(tarjeta)

    def _cargar_carpeta(self) -> None:
        """Si falta material o índice, ofrece elegir carpeta o escanear."""
        if not self.controlador.lista_materias():
            self.agregar(Etiqueta("Todavía no hay ninguna materia.", "tenue"))
            self.agregar(Boton("Dar de alta una materia", variante="acento", callback=self._alta))
            return
        if self.controlador.config.carpeta and self.controlador.temas():
            return
        tarjeta = Tarjeta()
        if not self.controlador.config.carpeta:
            tarjeta.agregar(Etiqueta("Todavía no hay material", "tenue"))
            tarjeta.agregar(
                Boton("Elegir carpeta de estudio", variante="acento", callback=self._elegir_carpeta)
            )
        else:
            tarjeta.agregar(
                Etiqueta(
                    f"La carpeta está elegida pero falta escanearla "
                    f"({self.controlador.config.carpeta}).",
                    "tenue",
                )
            )
            tarjeta.agregar(
                Boton("Escanear ahora", variante="acento", callback=self._escanear)
            )
            tarjeta.agregar(
                Boton("Elegir otra carpeta", variante="normal", callback=self._elegir_carpeta)
            )
        self.agregar(tarjeta)

    def _escanear(self) -> None:
        """Escanea la carpeta de la materia activa y repinta el panel."""
        self.controlador.rescanear()

    def _elegir_carpeta(self) -> None:
        ruta = QFileDialog.getExistingDirectory(self, "Carpeta de la materia")
        if ruta:
            self.controlador.escanear(ruta)

    def _alta(self) -> None:
        """Da de alta una materia con su carpeta."""
        carpeta = QFileDialog.getExistingDirectory(self, "Carpeta de la materia")
        if not carpeta:
            return
        slug = self._slug_de(carpeta)
        nombre = self._nombre_de(carpeta)
        self.controlador.registrar_materia(slug, nombre, carpeta)
        self.controlador.al_elegir_materia(slug)
        self.controlador.rescanear()

    @staticmethod
    def _slug_de(carpeta: str) -> str:
        """Slug a partir de la carpeta: sin tildes ni espacios."""
        base = Path(carpeta.rstrip("/")).name.lower()
        for mal, bien in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"),
                          ("ñ", "n"), ("ü", "u")):
            base = base.replace(mal, bien)
        base = re.sub(r"[^a-z0-9]+", "_", base).strip("_")
        return base or "materia"

    @staticmethod
    def _nombre_de(carpeta: str) -> str:
        """Nombre bonito a partir de la carpeta."""
        base = Path(carpeta.rstrip("/")).name
        return base.replace("_", " ").strip() or base


class PantallaClase(Pantalla):
    """La clase entera: video, tarjetas, lectura, actividad y corrección."""

    voz_lista = Signal(object)
    actividades_lista = Signal(object)

    def __init__(self, controlador: Controlador, parent: QWidget | None = None) -> None:
        super().__init__(controlador, parent)
        self.reproductor: Reproductor | None = None
        self._voz_pendiente = False
        self.voz_lista.connect(self._voz_lista)
        self.actividades_lista.connect(self._mostrar_actividades)
        self.controlador._cargar_mazo()
        self.encabezado("Clase", "todo lo que toca, en orden")
        self._cabecera()
        self._ensenanza()
        self._video()
        clase = self.controlador.clase_actual()
        if clase is not None:
            self._preguntas(clase.numero)
        self._tarjetas()
        self._lectura()
        self._actividades()
        self._correccion()

    def _cabecera(self) -> None:
        """Tarjeta grande con el número, el nombre y el dominio de la clase."""
        clase = self.controlador.clase_actual()
        if clase is None:
            self.agregar(Etiqueta("Elegí un tema para ver su clase.", "tenue"))
            return
        dominio = self.controlador.dominio_de_clase(clase.numero)
        nombre = material_nombre(clase.titulo) or clase.titulo
        self.agregar(TarjetaClase(clase.numero, nombre, dominio))
        temas = self.controlador.temas_de_clase(clase.numero)
        if len(temas) > 1:
            self.agregar(Etiqueta(" · ".join(temas), "tenue"))
        self.agregar(
            Boton(
                "Ya la hice" if dominio < 100 else "Completada",
                variante="acento" if dominio < 100 else "normal",
                callback=lambda: self._marcar_completa(clase.numero),
            )
        )
        self.agregar(
            Boton(
                "Verificar con preguntas",
                variante="normal",
                callback=lambda: self._verificar(clase.numero),
            )
        )

    def _preguntas(self, numero: int) -> None:
        """Sección con las preguntas de verificación de la clase."""
        seccion = Seccion("3 · VERIFICAR CON PREGUNTAS", color="acento")
        self._seccion_preguntas = seccion
        preguntas = self.controlador.preguntas_de_clase(numero)
        if not preguntas:
            seccion.agregar(Etiqueta("Este nivel no tiene preguntas todavía.", "tenue"))
            self.agregar(seccion)
            return
        seccion.agregar(
            Etiqueta("Elegí una opción en cada pregunta y después corregí.", "tenue")
        )
        self._respuestas = []
        for i, p in enumerate(preguntas, 1):
            tarjeta = Tarjeta()
            tarjeta.agregar(Etiqueta(f"{i}. {p['pregunta']}", "dorado"))
            grupo = QButtonGroup(self)
            for opcion in p["opciones"]:
                boton = QRadioButton("\n".join(wrap(opcion, 68)) or opcion)
                boton.setToolTip("Clic para elegir esta respuesta")
                boton.setProperty("valor", opcion)
                grupo.addButton(boton)
                tarjeta.agregar(boton)
            self._respuestas.append((p, grupo))
            seccion.agregar(tarjeta)
        seccion.agregar(
            Boton("Corregir preguntas", variante="acento", callback=self._corregir_preguntas)
        )
        self._resultado_preguntas = Etiqueta("", "normal")
        seccion.agregar(self._resultado_preguntas)
        self.agregar(seccion)

    def _corregir_preguntas(self) -> None:
        """Compara lo elegido con lo correcto y sube el dominio."""
        if not self._respuestas:
            return
        bien = 0
        for p, grupo in self._respuestas:
            elegido = grupo.checkedButton()
            if elegido is not None and elegido.property("valor") == p["correcta"]:
                bien += 1
        nota = preguntas.nota_de([True] * bien + [False] * (len(self._respuestas) - bien))
        clase = self.controlador.clase_actual()
        if clase is not None:
            self.controlador.subir_dominio_por_nota(clase.numero, nota)
        self._resultado_preguntas.setText(
            f"{bien} de {len(self._respuestas)} bien · nota {nota}/10"
        )

    def _marcar_completa(self, numero: int) -> None:
        """Anota la clase como completada y repinta la cabecera."""
        self.controlador.marcar_clase_completa(numero)
        self.controlador.tema_cambiado.emit(self.controlador._tema)

    def _verificar(self, numero: int) -> None:
        """Lleva la vista a las preguntas, sin reconstruir la pantalla."""
        seccion = getattr(self, "_seccion_preguntas", None)
        if seccion is not None:
            QTimer.singleShot(0, lambda: self._scroll.ensureWidgetVisible(seccion))

    def _video(self) -> None:
        seccion = Seccion("2 · VIDEO (opcional)", color="acento")
        clase = self.controlador.clase_actual()
        if clase and clase.videos:
            seccion.agregar(Etiqueta(clase.videos[0]["nombre"]))
            self.reproductor = Reproductor(clase.videos[0]["ruta"])
            seccion.agregar(self.reproductor)
            seccion.agregar(
                Boton("Cerrar video", variante="normal", callback=self._cerrar_video)
            )
        else:
            seccion.agregar(Etiqueta("Este nivel no tiene video.", "tenue"))
        self.agregar(seccion)

    def _ensenanza(self) -> None:
        """Explicación del tema antes de evaluar: enseñar, no solo preguntar."""
        seccion = Seccion("1 · APRENDE", color="dorado")
        seccion.agregar(
            Etiqueta(
                "La explicación sale de las definiciones del apunte, no del video "
                "ni del audio. Primero entendé, después respondé.",
                "tenue",
            )
        )
        clase = self.controlador.clase_actual()
        numero = clase.numero if clase else 0
        guardada = self.controlador.explicacion_de_clase(numero)
        if not guardada and clase is not None:
            guardada = ensenanza.desde_definiciones(clase)
        self.explicacion = Etiqueta(guardada or "Todavía no hay explicación de este tema.")
        self.explicacion.setWordWrap(True)
        seccion.agregar(self.explicacion)
        seccion.agregar(
            Boton(
                "Enséñame este tema",
                variante="acento",
                callback=lambda: self.controlador.ensenar_clase(numero, self.explicacion),
            )
        )
        self.estado_audio = Etiqueta("", "tenue")
        seccion.agregar(self.estado_audio)
        seccion.agregar(
            Boton(
                "Escuchar explicación",
                variante="normal",
                callback=lambda: self._escuchar_explicacion(numero),
            )
        )
        self._seccion_ensenanza = seccion
        self.audio_explicacion: Reproductor | None = None
        self.agregar(seccion)

    def _escuchar_explicacion(self, numero: int) -> None:
        """Pone la explicación en voz de profesor, o la frena si ya suena."""
        if self.audio_explicacion is not None:
            self.audio_explicacion.cerrar()
            self.audio_explicacion.setParent(None)
            self.audio_explicacion = None
            self.estado_audio.setText("")
            return
        if self._voz_pendiente:
            return
        self._voz_pendiente = True
        self.estado_audio.setText("preparando la voz del profesor…")
        Thread(target=self._hilo_explicacion, args=(numero,), daemon=True).start()

    def _hilo_explicacion(self, numero: int) -> None:
        """Síntesis fuera del hilo de la interfaz."""
        try:
            resultado = self.controlador.audio_de_explicacion(numero)
        except Exception as exc:  # noqa: BLE001
            resultado = voz.ResultadoVoz(None, str(exc)[:100])
        self.voz_lista.emit(resultado)

    def _voz_lista(self, resultado: object) -> None:
        """Engancha la explicación ya sintetizada al reproductor."""
        res = cast(voz.ResultadoVoz, resultado)
        self._voz_pendiente = False
        if not res.ok or res.ruta is None:
            self.estado_audio.setText(f"No pude poner la voz: {res.motivo}")
            return
        reproductor = Reproductor(str(res.ruta))
        self._seccion_ensenanza.agregar(reproductor)
        self.audio_explicacion = reproductor
        reproductor.al_play()
        self.estado_audio.setText("el profesor te lo está explicando")

    def _cerrar_video(self) -> None:
        """Frena y saca el video de la pantalla."""
        reproductor = getattr(self, "reproductor", None)
        if reproductor is not None:
            reproductor.cerrar()
            reproductor.setParent(None)
            self.reproductor = None
        self.controlador.tema_cambiado.emit(self.controlador._tema)

    def al_salir(self) -> None:
        """Pausa el video y la explicación al dejar la pantalla."""
        if self.reproductor is not None:
            self.reproductor.al_salir()
        if self.audio_explicacion is not None:
            self.audio_explicacion.al_salir()

    def _tarjetas(self) -> None:
        seccion = Seccion("4 · TARJETAS", color="dorado")
        tarjetas = self.controlador.mazo_tarjetas()
        if tarjetas:
            seccion.agregar(Etiqueta(f"{len(tarjetas)} tarjetas del tema", "tenue"))
            seccion.agregar(self.controlador.mazo)
        else:
            seccion.agregar(Etiqueta("Este nivel no tiene tarjetas.", "tenue"))
        self.agregar(seccion)

    def _lectura(self) -> None:
        seccion = Seccion("5 · LECTURA", color="acento")
        clase = self.controlador.clase_actual()
        texto = (clase.resumen if clase else "") or "Este nivel no trae apunte."
        visor = QPlainTextEdit()
        visor.setPlainText(texto[:4000])
        visor.setReadOnly(True)
        visor.setMinimumHeight(180)
        seccion.agregar(visor)
        if clase and clase.definiciones:
            seccion.agregar(Etiqueta("Términos", "dorado"))
            for d in clase.definiciones[:8]:
                seccion.agregar(Etiqueta(d["term"], "dorado"))
                seccion.agregar(Etiqueta(d["definition"]))
        self.agregar(seccion)

    def _actividades(self) -> None:
        seccion = Seccion("6 · ACTIVIDAD", color="exito")
        clase = self.controlador.clase_actual()
        acts = clase.actividades if clase else []
        if not acts:
            seccion.agregar(Etiqueta("Este nivel no trae actividades.", "tenue"))
            self.agregar(seccion)
            return
        grilla = Grilla()
        self._campos_actividades: list[tuple[dict[str, Any], QPlainTextEdit]] = []
        for i, a in enumerate(acts[:4]):
            tarjeta = Tarjeta()
            tarjeta.agregar(Etiqueta(f"Actividad {a['n']} — {a['titulo']}", "dorado"))
            tarjeta.agregar(Etiqueta(a["consigna"]))
            campo = QPlainTextEdit()
            campo.setPlaceholderText("Escribí acá tu respuesta…")
            campo.setMinimumHeight(90)
            tarjeta.agregar(campo)
            self._campos_actividades.append((a, campo))
            grilla.agregar(tarjeta, i % 2)
        seccion.agregar(grilla)
        seccion.agregar(
            Etiqueta(
                "Escribí las cuatro respuestas y usá el botón de abajo: "
                "corrige todo junto al final de la clase."
            )
        )
        seccion.agregar(
            Boton(
                "Corregir actividades y calificar",
                variante="acento",
                callback=self._corregir_actividades,
            )
        )
        self.resultado_actividades = Etiqueta("", "normal")
        seccion.agregar(self.resultado_actividades)
        self.agregar(seccion)

    def _corregir_actividades(self) -> None:
        """Manda las respuestas a corregir fuera del hilo de la interfaz."""
        if not getattr(self, "_campos_actividades", None):
            return
        self.resultado_actividades.setText("corrigiendo actividades…")
        clase = self.controlador.clase_actual()
        items = [
            {
                "n": str(a["n"]),
                "consigna": str(a.get("consigna", "")),
                "respuesta": campo.toPlainText(),
                "modelo": str(a.get("modelo", "")),
                "resumen": str(clase.resumen) if clase else "",
            }
            for a, campo in self._campos_actividades
        ]

        def worker() -> None:
            try:
                res = self.controlador.corregir_actividades(items)
            except Exception as exc:  # noqa: BLE001
                self.actividades_lista.emit({"error": str(exc)[:120]})
                return
            self.actividades_lista.emit(res)

        Thread(target=worker, daemon=True).start()

    def _mostrar_actividades(self, res: dict[Any, Any]) -> None:
        """Muestra nota por actividad y nota final; actualiza el dominio."""
        if "error" in res:
            self.resultado_actividades.setText(f"No se pudo corregir: {res['error']}")
            return
        if not res:
            self.resultado_actividades.setText("No se pudo corregir ahora.")
            return
        lineas = []
        notas = []
        for n, corr in sorted(res.items(), key=lambda x: int(x[0])):
            nota = int(corr["nota"])
            notas.append(nota)
            lineas.append(
                f"Actividad {n}: {nota}/10 · {corr['comentario'][:110]} "
                f"({corr['origen']})"
            )
        final = round(sum(notas) / len(notas))
        lineas.append(f"NOTA FINAL DE LA CLASE: {final}/10")
        self.resultado_actividades.setText("\n".join(lineas))
        clase = self.controlador.clase_actual()
        if clase is not None:
            self.controlador.subir_dominio_por_nota(clase.numero, final)

    def _correccion(self) -> None:
        seccion = Seccion("7 · CORREGIR AL FINAL DE LA CLASE", color="peligro")
        seccion.agregar(
            Etiqueta(
                "Escribí tu respuesta de la clase y la corrige un modelo, con nota "
                "y en qué mejorar."
            )
        )
        self.campo = QPlainTextEdit()
        self.campo.setPlaceholderText("Tu respuesta…")
        self.campo.setMinimumHeight(120)
        seccion.agregar(self.campo)
        self.resultado = Etiqueta("", "normal")
        seccion.agregar(self.resultado)
        seccion.agregar(
            Boton(
                "Corregir con IA",
                variante="acento",
                callback=lambda: self.controlador.corregir_texto(
                    self.campo.toPlainText(), self.resultado
                ),
            )
        )
        self.agregar(seccion)


class Niveles(Pantalla):
    """Las clases con su dominio, en la misma pantalla."""

    def __init__(self, controlador: Controlador, parent: QWidget | None = None) -> None:
        super().__init__(controlador, parent)
        self.encabezado("Clases", "nivel y contenido, juntos")
        progreso = controlador.niveles_progreso()
        grilla = Grilla()
        for i, n in enumerate(sorted(progreso)):
            p = progreso[n]
            tarjeta = TarjetaClase(p["numero"], p["nombre"], p["dominio"])
            tarjeta.agregar_layout(self._linea(p))
            tarjeta.agregar(
                Boton(
                    "Abrir clase",
                    variante="acento",
                    callback=partial(self._abrir_clase, controlador, n),
                )
            )
            grilla.agregar(tarjeta, i % 2)
        if not progreso:
            self.agregar(Etiqueta("Elegí una carpeta para ver tus clases.", "tenue"))
            return
        self.agregar(grilla)

    def _abrir_clase(self, controlador: Controlador, numero: int) -> None:
        """Elige la clase y navega a la pantalla Clase."""
        controlador.al_elegir_clase(numero)
        controlador.ir("clase")

    def _linea(self, p: dict[str, Any]) -> QHBoxLayout:
        """Una línea con el avance y el botón, separada del título."""
        fila = QHBoxLayout()
        fila.setSpacing(12)
        fila.addWidget(
            Etiqueta(f"{p['empezados']}/{p['temas']} temas · dominio {p['dominio']}%", "tenue")
        )
        fila.addStretch(1)
        return fila


class Podcast(Pantalla):
    """El guion de la charla, por turnos, con dos voces."""

    voz_lista = Signal(object)

    def __init__(self, controlador: Controlador, parent: QWidget | None = None) -> None:
        super().__init__(controlador, parent)
        self.encabezado(
            "Podcast", "una charla entre el profesor y una estudiante"
        )
        self.estado_voz = Etiqueta("Dos voces: Tomas (profesor) y Elena (estudiante).", "tenue")
        self.agregar(self.estado_voz)
        self.reproductor: Reproductor | None = None
        self._voz_pendiente = False
        self.voz_lista.connect(self._voz_lista)
        fila = QHBoxLayout()
        fila.addWidget(Boton("Escuchar", variante="acento", callback=self._escuchar))
        fila.addWidget(
            Boton("Volver a generar", variante="normal", callback=self._regenerar)
        )
        fila.addWidget(Boton("Cerrar audio", variante="normal", callback=self._cerrar_audio))
        fila.addStretch(1)
        self.agregar_layout(fila)
        tramos = controlador.guion_del_tema()
        for tramo in tramos:
            tarjeta = Tarjeta()
            hablante = tramo.get("hablante", podcast.PROFESOR)
            color = "dorado" if hablante == podcast.PROFESOR else "acento"
            tarjeta.agregar(Etiqueta(f"{hablante} · {tramo['tramo']}", color))
            tarjeta.agregar(Etiqueta(tramo["texto"]))
            self.agregar(tarjeta)
        if not tramos:
            self.agregar(Etiqueta("Elegí una carpeta para tener podcast.", "tenue"))

    def _cerrar_audio(self) -> None:
        """Frena y saca el audio de la pantalla."""
        if self.reproductor is not None:
            self.reproductor.cerrar()
            self.reproductor.setParent(None)
            self.reproductor = None
        self.estado_voz.setText("")

    def al_salir(self) -> None:
        """Pausa el audio al dejar el podcast."""
        if self.reproductor is not None:
            self.reproductor.al_salir()

    def _escuchar(self) -> None:
        """Pide la charla en segundo plano: la app sigue respondiendo."""
        self._pedir_voz(forzar=False)

    def _regenerar(self) -> None:
        """Descarta el cache y vuelve a pedir la charla."""
        self._pedir_voz(forzar=True)

    def _pedir_voz(self, forzar: bool) -> None:
        if self._voz_pendiente:
            return
        self._voz_pendiente = True
        self.estado_voz.setText("generando la charla… (podés seguir usando la app)")
        Thread(
            target=self._hilo_voz, args=(forzar,), daemon=True
        ).start()

    def _hilo_voz(self, forzar: bool) -> None:
        """Trabajo pesado: IA, edge-tts y ffmpeg, fuera del hilo de la interfaz."""
        try:
            resultado = self.controlador.audio_del_guion(forzar=forzar)
        except Exception as exc:  # noqa: BLE001
            resultado = voz.ResultadoVoz(None, str(exc)[:100])
        self.voz_lista.emit(resultado)

    def _voz_lista(self, resultado: object) -> None:
        """La charla ya está: se engancha al reproductor dentro de la UI."""
        res = cast(voz.ResultadoVoz, resultado)
        self._voz_pendiente = False
        if not res.ok or res.ruta is None:
            self.estado_voz.setText(f"No pude generar la voz: {res.motivo}")
            return
        self._cerrar_audio()
        self.reproductor = Reproductor(str(res.ruta))
        self.agregar(self.reproductor)
        self.reproductor.al_play()
        estado = "recién generada" if res.rehecha else "ya estaba lista"
        self.estado_voz.setText(f"sonando ({estado}): {res.ruta.name}")


class Planes(Pantalla):
    """Planes de estudio: los fijos y los generados con IA."""

    def __init__(self, controlador: Controlador, parent: QWidget | None = None) -> None:
        super().__init__(controlador, parent)
        self.encabezado("Planes de estudio", "cómo repartir el tiempo")
        for plan in controlador.planes_disponibles():
            tarjeta = Tarjeta()
            tarjeta.agregar(Etiqueta(plan.nombre, "dorado"))
            tarjeta.agregar(Etiqueta(plan.detalle))
            tarjeta.agregar(
                Etiqueta(
                    f"{plan.trabajo} min de estudio + {plan.descanso} de descanso, "
                    f"{plan.ciclos} ciclos",
                    "tenue",
                )
            )
            self.agregar(tarjeta)
        tarjeta = Tarjeta()
        tarjeta.agregar(Etiqueta("Plan propio con IA", "dorado"))
        tarjeta.agregar(Etiqueta("La IA arma un plan con tus temas. Necesita la clave."))
        self.objetivo = QPlainTextEdit()
        self.objetivo.setPlaceholderText("¿Qué querés lograr? (ej.: llegar al parcial preparado)")
        self.objetivo.setMaximumHeight(70)
        tarjeta.agregar(self.objetivo)
        self.estado_plan = Etiqueta("", "tenue")
        tarjeta.agregar(self.estado_plan)
        tarjeta.agregar(Boton("Generar plan con IA", variante="acento", callback=self._generar))
        self.agregar(tarjeta)

    def _generar(self) -> None:
        self.estado_plan.setText("pensando…")
        plan = self.controlador.generar_plan_con_ia(self.objetivo.toPlainText().strip())
        if plan is None:
            self.estado_plan.setText(
                "No pude generar el plan (¿la IA está caída o falta la clave?)."
            )
            return
        self.estado_plan.setText(
            f"{plan.nombre}: {plan.trabajo}/{plan.descanso}, {plan.ciclos} ciclos"
        )


class Repaso(Pantalla):
    """Repaso según la materia."""

    def __init__(self, controlador: Controlador, parent: QWidget | None = None) -> None:
        super().__init__(controlador, parent)
        self.encabezado("Repaso", controlador.subtitulo_repaso())
        self.agregar(Etiqueta(controlador.texto_repaso(), "tenue"))
        slug = controlador.config.materia or ""
        if slug == "seminario":
            self._repaso_seminario()
        elif slug == "matematica":
            self._repaso_matematica()
        elif slug == "python":
            self._repaso_python()
        else:
            self.agregar(Etiqueta("Elegí una materia para repasar.", "tenue"))

    def _repaso_seminario(self) -> None:
        textos = self.controlador.textos_de_lectura()
        self.agregar(Etiqueta("TEXTO PARA LEER", "tenue"))
        if not textos:
            self.agregar(Etiqueta("No hay textos en el cuadernillo.", "tenue"))
            return
        selector = QComboBox()
        selector.addItems([t["nombre"] for t in textos])
        self.agregar(selector)
        visor = QPlainTextEdit()
        visor.setPlainText(str(textos[0].get("texto", ""))[:6000])
        visor.setReadOnly(True)
        visor.setMinimumHeight(220)
        self.agregar(visor)
        selector.currentIndexChanged.connect(
            lambda i: visor.setPlainText(str(textos[i].get("texto", ""))[:6000])
        )

    def _repaso_matematica(self) -> None:
        examenes = self.controlador.examenes()
        self.agregar(Etiqueta("EXÁMENES", "tenue"))
        if not examenes:
            self.agregar(Etiqueta("No hay exámenes en el cuadernillo.", "tenue"))
            return
        selector = QComboBox()
        selector.addItems([e.get("nombre", "") for e in examenes])
        self.agregar(selector)
        visor = QPlainTextEdit()
        visor.setPlainText(str(examenes[0].get("texto", ""))[:6000])
        visor.setReadOnly(True)
        visor.setMinimumHeight(220)
        self.agregar(visor)
        selector.currentIndexChanged.connect(
            lambda i: visor.setPlainText(str(examenes[i].get("texto", ""))[:6000])
        )
        self.agregar(Etiqueta("¿Está bien el resultado?", "tenue"))
        self.resultado = Etiqueta("", "normal")
        self.agregar(self.resultado)
        self.agregar(
            Boton("Mandar una foto de mi cuenta", variante="acento", callback=self._mandar_foto)
        )

    def _mandar_foto(self) -> None:
        ruta, _ = QFileDialog.getOpenFileName(self, "Foto de la cuenta")
        if not ruta:
            return
        self.resultado.setText("leyendo la foto…")
        self.controlador.corregir_imagen(ruta, self.resultado)

    def _repaso_python(self) -> None:
        self.agregar(Etiqueta("MINICÓDIGO", "tenue"))
        tarjeta = Tarjeta()
        tarjeta.agregar(Etiqueta(self.controlador.consigna_python()))
        ejemplo = self.controlador.ejemplo_python()
        if ejemplo:
            tarjeta.agregar(Etiqueta("Del apunte, para arrancar", "dorado"))
            visor = QPlainTextEdit()
            visor.setPlainText(ejemplo)
            visor.setReadOnly(True)
            visor.setMaximumHeight(140)
            tarjeta.agregar(visor)
        self.codigo = QPlainTextEdit()
        self.codigo.setPlaceholderText("# tu código acá")
        self.codigo.setMinimumHeight(140)
        tarjeta.agregar(self.codigo)
        self.salida = QPlainTextEdit()
        self.salida.setReadOnly(True)
        self.salida.setPlaceholderText("la salida del programa")
        tarjeta.agregar(self.salida)
        self.estado = Etiqueta("", "normal")
        tarjeta.agregar(self.estado)
        fila = QHBoxLayout()
        fila.addWidget(Boton("Probar", variante="acento", callback=self._probar))
        fila.addWidget(Boton("Corregir con IA", variante="normal", callback=self._corregir))
        fila.addStretch(1)
        tarjeta.agregar_layout(fila)
        self.agregar(tarjeta)

    def _probar(self) -> None:
        from educ.services.ejecutar import ejecutar

        ok, salida = ejecutar(self.codigo.toPlainText())
        self.salida.setPlainText(salida)
        self.estado.setText("anduvo" if ok else "error de ejecución")

    def _corregir(self) -> None:
        self.estado.setText("pensando…")
        self.controlador.corregir_texto(self.codigo.toPlainText(), self.estado)


class ConfigPantalla(Pantalla):
    """Ajustes: proveedor de IA, clave y plan de estudio."""

    def __init__(self, controlador: Controlador, parent: QWidget | None = None) -> None:
        super().__init__(controlador, parent)
        self.encabezado("Configuración", "la IA que corrige y el plan")
        tarjeta = Tarjeta()
        tarjeta.agregar(Etiqueta("Proveedor", "tenue"))
        self.proveedor = QComboBox()
        self.proveedor.addItems(listado_proveedores())
        self.proveedor.setCurrentText(controlador.proveedor())
        tarjeta.agregar(self.proveedor)
        tarjeta.agregar(Etiqueta("Clave (vacío = usar la del sistema)", "tenue"))
        self.clave = QComboBox()
        self.clave.setEditable(True)
        self.clave.setCurrentText(controlador.clave())
        tarjeta.agregar(self.clave)
        tarjeta.agregar(Etiqueta("Plan de estudio", "tenue"))
        self.plan = QComboBox()
        self.plan.setEditable(True)
        self.plan.addItems([p.nombre for p in controlador.planes_disponibles()])
        self.plan.setCurrentText(controlador.nombre_plan())
        tarjeta.agregar(self.plan)
        tarjeta.agregar(Etiqueta("Apariencia", "tenue"))
        self.apariencia = QComboBox()
        self.apariencia.addItems(["Claro", "Oscuro"])
        self.apariencia.setCurrentText(
            "Oscuro" if controlador.tema_visual() == "oscuro" else "Claro"
        )
        self.apariencia.currentTextChanged.connect(
            lambda nombre: controlador.cambiar_tema_visual(nombre.lower())
        )
        tarjeta.agregar(self.apariencia)
        self.estado = Etiqueta("", "tenue")
        tarjeta.agregar(self.estado)
        fila = QHBoxLayout()
        fila.addWidget(
            Boton(
                "Guardar",
                variante="normal",
                callback=lambda: self._guardar(),
            )
        )
        fila.addWidget(
            Boton(
                "Guardar y probar",
                variante="acento",
                callback=lambda: controlador.probar_ia(
                    self.proveedor.currentText(), self.clave.currentText(), self.estado
                ),
            )
        )
        fila.addStretch(1)
        tarjeta.agregar_layout(fila)
        self.agregar(tarjeta)

    def _guardar(self) -> None:
        """Guarda los ajustes y deja el pomodoro con el plan elegido."""
        self.controlador.guardar_config(
            self.proveedor.currentText(), self.clave.currentText(), self.plan.currentText()
        )
        plan = self.controlador.plan_por_nombre(self.plan.currentText())
        if plan is not None:
            self._ventana().pomodoro.aplicar_plan(plan.nombre, plan.trabajo, plan.descanso)
        self.estado.setText("guardado")

    def _ventana(self) -> Ventana:
        """La ventana de la app, para tocar el pomodoro."""
        from educ.ui.ventana import Ventana as _Ventana

        actual: QWidget | None = self
        while actual is not None:
            if isinstance(actual, _Ventana):
                return actual
            actual = actual.parentWidget()
        raise RuntimeError("la pantalla no cuelga de una Ventana")


def listado_proveedores() -> list[str]:
    """Proveedores disponibles, en orden."""
    from educ.services.ia import PROVEEDORES

    return list(PROVEEDORES)
