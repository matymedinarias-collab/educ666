"""Controlador: media entre la interfaz y la lógica. No conoce widgets."""

from __future__ import annotations

from pathlib import Path
from re import search
from threading import Thread
from typing import Any

from PySide6.QtCore import Q_ARG, QMetaObject, QObject, Qt, Signal, Slot
from PySide6.QtWidgets import QLabel

from educ.core import dominio, estado, materias, migrar, niveles, planes
from educ.core.clase import Clase, armar_clases
from educ.core.config import Config, cargar, guardar
from educ.core.modelo import Progreso, Tarjeta
from educ.services import contenido, ensenanza, escanner, ia, material, podcast, voz
from educ.ui.widgets import MazoTarjetas

SUBTITULOS = {
    "seminario": "Un texto de lectura y un examen, corregidos con IA.",
    "matematica": "Exámenes: fórmulas, cuentas y resultados.",
    "python": "Un minicódigo para desarrollar con lo visto.",
}
TEXTO_REPASO = {
    "seminario": "Elegís un texto, lo leés y respondés las consignas del "
    "cuadernillo. La IA te corrige la comprensión.",
    "matematica": "Abrís un examen, lo resolvés y comprobás el resultado. "
    "También podés mandar una foto de tu cuenta.",
    "python": "Escribís un minicódigo sobre el tema, lo probás y la IA te corrige.",
}
DATA_DIR = Path.home() / ".educ" / "data"


def _clave_tema(titulo: Any) -> tuple[int, str]:
    """Clave de orden de un tema: su número de módulo y luego su nombre.

    «P2_Tipos» queda antes que «P10_Ejercicios»; «00_GUIA» primero. Acepta
    tanto el título suelto como el diccionario del tema.
    """
    if isinstance(titulo, dict):
        titulo = titulo.get("title", "")
    m = search(r"(\d{1,3})", titulo or "")
    return (int(m.group(1)) if m else 0, titulo or "")


class Controlador(QObject):
    """Recibe las intenciones de la UI y devuelve datos, nunca widgets."""

    tema_cambiado = Signal(str)
    estado_cambiado = Signal()
    clases_cambiadas = Signal()
    vista_pedida = Signal(str)
    tema_visual_cambiado = Signal(str)

    def __init__(self, config: Config | None = None) -> None:
        super().__init__()
        self.config = config or cargar()
        self._registro = materias.cargar_registro()
        self._materias: list[materias.Materia] = materias.sembrar_desde_config()
        self._materias = materias.sembrar_conocidas()
        self._materia = self._elegir_materia_inicial()
        self._cargar_materia()
        self._plan: planes.Plan | None = None
        self._mazo: list[Tarjeta] = []
        self._i = 0
        self._clases: list[Clase] = []
        self._clases_sucias = True
        self._cache_tarjetas: list[Tarjeta] = []
        self._tarjetas_tema = ""
        self.mazo = MazoTarjetas()
        self.mazo.voltear_pedido.connect(self.mazo.voltear)
        self.mazo.siguiente_pedido.connect(self._siguiente)

    # -- materias ---------------------------------------------------
    def _elegir_materia_inicial(self) -> materias.Materia | None:
        """La materia activa: la de la config si está dada de alta."""
        if self.config.materia:
            encontrada = materias.buscar(self.config.materia)
            if encontrada is not None:
                return encontrada
        return self._materias[0] if self._materias else None

    def _cargar_materia(self) -> None:
        """Carga el índice y el estado de la materia activa."""
        if self._materia is None:
            self.indice = {}
            self.state = {}
            self._tema = ""
            self._clase = 0
            self._mazo = []
            self._i = 0
            self._clases_sucias = True
            self._cache_tarjetas = []
            self._tarjetas_tema = ""
            return
        self.config.materia = self._materia.slug
        self.config.carpeta = self._materia.carpeta
        self.config.cuadernillo = self._materia.cuadernillo
        self.indice = escanner.cargar_indice(self._ruta_indice())
        self.state = estado.cargar_state(self._ruta_state())
        self.state = migrar.migrar_uno(self.materia_slug(), self.state)
        self.state = dominio.migrar_dominio(self.state, list(self.state.get("rows", [])))
        self.progreso = Progreso(
            nivel=int(self.state.get("nivel", self.state.get("level", 1))),
            xp=int(self.state.get("xp", 0)),
            racha=int(self.state.get("racha", 0)),
        )
        self._tema = self.config.tema if self._existe_tema(self.config.tema) else self._primer_tema()
        self._clase = 0
        self._mazo = []
        self._i = 0
        self._clases_sucias = True
        self._cache_tarjetas = []
        self._tarjetas_tema = ""

    def _existe_tema(self, titulo: str) -> bool:
        """Dice si el título está entre los temas de la materia activa."""
        return any(t.get("title") == titulo for t in self.indice.get("topics", []))

    def lista_materias(self) -> list[materias.Materia]:
        """Las materias dadas de alta, para el selector."""
        return list(self._materias)

    def materia_slug(self) -> str:
        """El slug de la materia activa ("" si no hay ninguna)."""
        return self._materia.slug if self._materia else ""

    def materia_nombre(self) -> str:
        """El nombre de la materia activa ("" si no hay ninguna)."""
        return self._materia.nombre if self._materia else ""

    def _materia_nombre(self) -> str:
        """Nombre para la IA: el de la materia o el guardado en el estado."""
        return self.materia_nombre() or str(self.state.get("subject", ""))

    def guardar_state(self) -> None:
        """Volca el estado de la materia activa a su archivo."""
        self.state["xp"] = self.progreso.xp
        self.state["nivel"] = self.progreso.nivel
        self.state["racha"] = self.progreso.racha
        self.state["subject"] = self._materia_nombre()
        estado.guardar_state(self.state, self._ruta_state())

    def anotar_minutos(self, minutos: int) -> None:
        """Anota una sesión de estudio: suma XP, minutos y racha."""
        minutos = max(0, int(minutos))
        if minutos <= 0:
            return
        self.progreso.minutos_hoy += minutos
        self.progreso.sumar_xp(minutos)
        self.state = estado.registrar_sesion(self.state, self._tema, minutos)
        self.state["xp"] = self.progreso.xp
        self.state["nivel"] = self.progreso.nivel
        self.guardar_state()

    def marcar_clase_completa(self, numero: int) -> None:
        """Anota la clase como completada (dominio 100) y la guarda."""
        dominio.marcar_clase_completa(self.state, numero)
        self.guardar_state()

    def subir_dominio_por_nota(self, numero: int, nota: float) -> None:
        """Sube el dominio de la clase según la nota de una corrección."""
        dominio.subir_dominio(self.state, numero, dominio.dominio_para_nota(nota))
        self.guardar_state()

    # -- enseñanza --------------------------------------------------
    def explicacion_de_clase(self, numero: int) -> str:
        """La explicación ya guardada de esa clase, si la hay."""
        guardadas = self.state.get("explicaciones", {})
        return str(guardadas.get(str(numero), "")) if isinstance(guardadas, dict) else ""

    def ensenar_clase(self, numero: int, etiqueta: QLabel) -> None:
        """Explica el tema con IA (o con el apunte), sin trabar la interfaz."""
        guardada = self.explicacion_de_clase(numero)
        if guardada:
            etiqueta.setText(guardada)
            return
        clase = next((c for c in self.clases() if c.numero == numero), None)
        if clase is None:
            etiqueta.setText("Elegí un tema para ver su explicación.")
            return
        etiqueta.setText("armando la explicación…")
        hilo = Thread(
            target=self._hilo_ensenanza, args=(clase, numero, etiqueta), daemon=True
        )
        hilo.start()

    def _hilo_ensenanza(self, clase: Clase, numero: int, etiqueta: QLabel) -> None:
        """Arma la explicación del texto fuera del hilo de la interfaz."""
        try:
            resultado = ensenanza.explicar(
                clase,
                self._materia_nombre(),
                self.config.proveedor,
                self.config.clave,
                self.config.modelo,
                solo_texto=True,
            )
        except Exception as exc:  # noqa: BLE001
            texto = f"No pude armar la explicación: {str(exc)[:90]}"
            QMetaObject.invokeMethod(
                etiqueta, "setText", Qt.ConnectionType.QueuedConnection, Q_ARG(str, texto)
            )
            return
        QMetaObject.invokeMethod(
            self,
            "_guardar_ensenanza",
            Qt.ConnectionType.QueuedConnection,
            Q_ARG(int, numero),
            Q_ARG(str, resultado.texto),
            Q_ARG(str, resultado.origen),
        )
        QMetaObject.invokeMethod(
            etiqueta,
            "setText",
            Qt.ConnectionType.QueuedConnection,
            Q_ARG(str, resultado.texto),
        )

    @Slot(int, str, str)
    def _guardar_ensenanza(self, numero: int, texto: str, origen: str) -> None:
        """Guarda la explicación en el estado de la materia activa."""
        self.state.setdefault("explicaciones", {})[str(numero)] = texto
        self.state.setdefault("origenes_explicacion", {})[str(numero)] = origen
        self.guardar_state()

    def dominio_de(self, numero: int) -> int:
        """El dominio guardado de una clase."""
        return dominio.dominio_de(self.state, numero)

    def dominio_total(self) -> int:
        """El dominio promedio de las clases de la materia activa."""
        return dominio.dominio_total(self.state, niveles.niveles_de(self.indice))

    def preguntas_de_clase(self, numero: int) -> list[dict[str, Any]]:
        """Las preguntas de verificación de los temas de una clase."""
        import random

        from educ.core import preguntas as preg

        temas = self.temas_de_clase(numero)
        if not temas:
            return []
        titulo = temas[0]
        topic = next(
            (t for t in self.indice.get("topics", []) if t.get("title") == titulo), None
        )
        if topic is None:
            return []
        azar = random.Random(f"{self._slug()}:{titulo}")
        return preg.preguntas_del_tema(topic, azar)

    def corregir_actividades(self, items: list[dict[str, str]]) -> dict[int, dict[str, Any]]:
        """Corrige las actividades al final: IA primero, apunte de respaldo."""
        resultado = ia.corregir_actividades(
            items,
            self._materia_nombre(),
            self._tema,
            proveedor=self.config.proveedor,
            clave=self.config.clave,
            modelo=self.config.modelo,
        )
        out: dict[int, dict[str, Any]] = {}
        for item in items:
            n = int(item.get("n", 0) or 0)
            correccion = resultado.get(n)
            if correccion is not None:
                out[n] = {
                    "nota": correccion.nota,
                    "comentario": correccion.comentario,
                    "origen": "IA",
                }
                continue
            nota, observaciones = material.corregir_respuesta(
                item.get("respuesta", ""),
                item.get("modelo") or item.get("resumen") or "",
            )
            out[n] = {
                "nota": nota,
                "comentario": " ".join(observaciones)[:300],
                "origen": "apunte",
            }
        return out

    @Slot(str)
    def al_elegir_materia(self, slug: str) -> None:
        """Cambia de materia y recarga su índice y su progreso."""
        elegida = materias.buscar(slug)
        if elegida is None or elegida.slug == self.materia_slug():
            return
        self.guardar_state()
        self._materia = elegida
        self.config.tema = ""
        self._cargar_materia()
        guardar(self.config)
        self.clases_cambiadas.emit()
        self.tema_cambiado.emit(self._tema)

    def registrar_materia(self, slug: str, nombre: str, carpeta: str,
                          cuadernillo: str = "") -> materias.Materia:
        """Da de alta una materia y la deja lista para elegirla."""
        mat = materias.alta(slug, nombre, carpeta, cuadernillo)
        self._materias = materias.materias()
        return mat

    def crear_materia(self, nombre: str, alcance: str = "",
                       cantidad: int = 10) -> contenido.ResultadoGeneracion:
        """Crea una materia nueva y le genera los temas con IA.

        La da de alta con un slug libre y deja el índice vacío; si la IA
        contesta, se guardan los temas. No la elige: el llamador decide.
        """
        nombre = (nombre or "").strip()
        if not nombre:
            return contenido.ResultadoGeneracion(ok=False, motivo="falta el nombre")
        slug = materias.slug_libre(nombre)
        mat = self.registrar_materia(slug, nombre, "")
        indice = materias.indice_vacio(slug, nombre)
        res = contenido.generar_temas(
            nombre, alcance, cantidad, self.config.proveedor, self.config.clave,
            self.config.modelo,
        )
        res.slug = slug
        if res.ok:
            indice["topics"] = list(res.topics)
        escanner.guardar_indice(indice, mat.ruta_indice)
        materias.marcar_indice(slug, bool(indice["topics"]))
        self._materias = materias.materias()
        return res

    def generar_contenido_de_tema(self, titulo: str, archivos: list[str] | None = None,
                                   texto: str = "") -> dict[str, Any]:
        """Genera el contenido de un tema con IA y lo guarda en el índice.

        Si se pasan archivos, se juntan sus textos y sus videos; si no, la IA
        arma el tema desde su nombre.
        """
        videos: list[dict[str, str]] = []
        if archivos:
            texto, videos = contenido.contenido_de_archivos(archivos, titulo)
        tema = contenido.generar_contenido_tema(
            titulo, self._materia_nombre(), texto,
            self.config.proveedor, self.config.clave, self.config.modelo,
        )
        self.indice.setdefault("topics", [])
        temas = [t for t in self.indice["topics"] if t.get("title") != titulo]
        temas.append(tema)
        temas.sort(key=_clave_tema)
        self.indice["topics"] = temas
        if videos:
            self.indice["videos"] = [
                v for v in self.indice.get("videos", []) if v.get("ruta") not in {x["ruta"] for x in videos}
            ] + videos
        self._clases_sucias = True
        self._cache_tarjetas = []
        self._tarjetas_tema = ""
        escanner.guardar_indice(self.indice, self._ruta_indice())
        # el tema recién hecho pasa a ser el elegido, para que se vea
        self._tema = titulo
        self.config.tema = titulo
        guardar(self.config)
        return tema

    def quitar_tema(self, titulo: str) -> None:
        """Saca un tema del índice de la materia activa."""
        temas = [t for t in self.indice.get("topics", []) if t.get("title") != titulo]
        self.indice["topics"] = temas
        self._clases_sucias = True
        self._cache_tarjetas = []
        self._tarjetas_tema = ""
        escanner.guardar_indice(self.indice, self._ruta_indice())
        if self._tema == titulo:
            self._tema = self._primer_tema()
        self.clases_cambiadas.emit()

    def quitar_materia(self, slug: str) -> None:
        """La saca del registro y, si era la activa, pasa a otra."""
        materias.baja(slug)
        self._materias = materias.materias()
        if self.materia_slug() == slug:
            self._materia = self._materias[0] if self._materias else None
            self.config.tema = ""
            self._cargar_materia()
            self.clases_cambiadas.emit()

    def rescanear(self) -> int:
        """Vuelve a escanear la carpeta de la materia activa."""
        if self._materia is None:
            return 0
        carpeta = self._materia.carpeta
        if not carpeta:
            return 0
        nueva = escanner.scan(carpeta, self._materia.cuadernillo or None)
        self.indice = nueva
        self._clases_sucias = True
        self._cache_tarjetas = []
        self._tarjetas_tema = ""
        escanner.guardar_indice(nueva, self._ruta_indice())
        materias.marcar_indice(self._materia.slug, bool(nueva.get("topics")))
        self._materias = materias.materias()
        if not self._existe_tema(self._tema):
            self._tema = self._primer_tema()
        self.clases_cambiadas.emit()
        return len(nueva.get("topics", []))

    # -- rutas y materia --------------------------------------------
    def _ruta_indice(self) -> Path:
        slug = self.materia_slug() or "general"
        return DATA_DIR / f"{slug}.json"

    def _ruta_state(self) -> Path:
        slug = self.materia_slug() or "general"
        return DATA_DIR / f"{slug}-state.json"

    def _slug(self) -> str:
        return self.materia_slug()

    def _primer_tema(self) -> str:
        temas = [t["title"] for t in self.indice.get("topics", [])]
        return temas[0] if temas else ""

    def _orden_temas(self) -> list[str]:
        """Los temas en orden de estudio: por número de módulo y luego nombre."""
        return sorted(
            (t["title"] for t in self.indice.get("topics", [])), key=_clave_tema
        )

    # -- carga ------------------------------------------------------
    def escanear(self, carpeta: str, cuadernillo: str = "") -> int:
        """Escanea la carpeta y guarda el índice. Devuelve cuántos temas salió."""
        self.config.carpeta = carpeta
        self.config.cuadernillo = cuadernillo
        guardar(self.config)
        self.indice = escanner.scan(carpeta, cuadernillo or None)
        self._clases_sucias = True
        self._cache_tarjetas = []
        self._tarjetas_tema = ""
        escanner.guardar_indice(self.indice, self._ruta_indice())
        if self._materia is not None:
            materias.marcar_indice(self._materia.slug, bool(self.indice.get("topics")))
            self._materias = materias.materias()
        self._tema = self._primer_tema()
        self.clases_cambiadas.emit()
        return len(self.indice.get("topics", []))

    # -- datos para la UI -------------------------------------------
    def temas(self) -> list[str]:
        """Temas de la materia activa, en orden de estudio."""
        return self._orden_temas()

    def clases(self) -> list[Clase]:
        """Las clases (niveles con su contenido), calculadas una sola vez."""
        if self._clases_sucias:
            self._clases = armar_clases(self.indice, self._slug())
            self._clases_sucias = False
        return list(self._clases)

    def clase_actual(self) -> Clase | None:
        """La clase que está elegida ahora."""
        if self._clase:
            return next((c for c in self.clases() if c.numero == self._clase), None)
        topic = self._topic()
        if not topic:
            return None
        return next(
            (c for c in self.clases() if c.numero == niveles.nivel_de_tema(topic.get("title", ""))),
            None,
        )

    def _topic(self) -> dict[str, Any]:
        for t in self.indice.get("topics", []):
            if isinstance(t, dict) and t.get("title") == self._tema:
                return t
        return {}

    def estadisticas(self) -> dict[str, Any]:
        """Números para las tarjetas de estado."""
        return {
            "nivel": self.progreso.nivel,
            "xp": self.progreso.xp,
            "racha": self.progreso.racha,
            "minutos_hoy": self.progreso.minutos_hoy,
        }

    def ruta_hoy(self) -> list[dict[str, str]]:
        """Los pasos de la clase actual, en orden."""
        clase = self.clase_actual()
        return clase.ruta() if clase else []

    def subtitulo_repaso(self) -> str:
        """Subtítulo del repaso según la materia."""
        return SUBTITULOS.get(self._slug(), "Las tarjetas de los temas que tocan.")

    def texto_repaso(self) -> str:
        """Explicación del repaso según la materia."""
        return TEXTO_REPASO.get(self._slug(), "Elegí un tema y repasá.")

    def tarjetas_del_tema(self) -> list[Tarjeta]:
        """Tarjetas del tema actual, según la materia (cacheadas por tema)."""
        topic = self._topic()
        if not topic:
            return []
        clave = topic.get("title", "")
        if self._tarjetas_tema != clave:
            if self._slug() == "matematica":
                self._cache_tarjetas = material.tarjetas_formulas(topic) + material.tarjetas(topic)
            else:
                self._cache_tarjetas = material.tarjetas(topic)
            self._tarjetas_tema = clave
        return list(self._cache_tarjetas)

    def mazo_tarjetas(self) -> list[Tarjeta]:
        """Las tarjetas que tiene el mazo ahora mismo."""
        return list(self._mazo)

    def temas_de_clase(self, numero: int) -> list[str]:
        """Los temas que caen en esa clase (nivel)."""
        return [
            t["title"]
            for t in self.indice.get("topics", [])
            if niveles.nivel_de_tema(t.get("title", "")) == numero
        ]

    def dominio_de_clase(self, numero: int) -> int:
        """Dominio promedio de la clase, según el estado guardado."""
        return self.dominio_de(numero)

    def guion_del_tema(self) -> list[dict[str, str]]:
        """El guion del podcast para el tema actual."""
        return podcast.guion(self._topic(), self._slug())

    def consigna_python(self) -> str:
        """La consigna del minicódigo, hecha con el tema actual."""
        return material.consigna_python(self._topic())

    def ejemplo_python(self) -> str:
        """Un ejemplo de arranque sacado del apunte, si hay."""
        return material.ejemplo_python(self._topic())

    def audio_del_guion(self, forzar: bool = False) -> voz.ResultadoVoz:
        """Genera (o reutiliza) el podcast: charla en dos voces si hay IA."""
        tramos = self.guion_del_tema()
        if not tramos:
            return voz.ResultadoVoz(None, "este tema no tiene guion")
        mejor = podcast.guion_con_ia(
            self._topic(),
            self._slug(),
            self.config.proveedor,
            self.config.clave,
            self.config.modelo,
        )
        if mejor is not None:
            tramos = mejor
        return voz.sintetizar_conversacion(tramos, forzar=forzar)

    def audio_de_explicacion(self, numero: int) -> voz.ResultadoVoz:
        """Pone la explicación de la clase en voz de profesor."""
        texto = self.explicacion_de_clase(numero)
        if not texto.strip():
            return voz.ResultadoVoz(None, "primero generá la explicación del tema")
        return voz.sintetizar(
            ensenanza.para_escuchar(texto), voz=voz.VOZ_PROFESOR
        )

    def textos_de_lectura(self) -> list[dict[str, Any]]:
        """Los textos de lectura del cuadernillo."""
        return list(self.indice.get("textos", []))

    def examenes(self) -> list[dict[str, Any]]:
        """Los exámenes del cuadernillo."""
        return [e for e in self.indice.get("examenes", []) if e.get("tipo") == "enunciado"]

    def niveles_progreso(self) -> dict[int, dict[str, Any]]:
        """Dominio por nivel, según el dominio evaluado por clase."""
        base = niveles.progreso_nivel(self.indice, list(self.state.get("rows", [])))
        for n, datos in base.items():
            datos["dominio"] = dominio.dominio_de(self.state, n)
        return base

    # -- planes -----------------------------------------------------
    def planes_disponibles(self) -> list[planes.Plan]:
        """Los planes fijos más el generado, si hay."""
        propios = list(planes.planes_fijos())
        if self._plan is not None:
            propios.insert(0, self._plan)
        return propios

    def plan_actual(self) -> planes.Plan | None:
        """El plan elegido (el generado, si hay; si no, el fijo)."""
        if self._plan is not None:
            return self._plan
        return planes.plan_por_nombre(self.config.plan)

    def nombre_plan(self) -> str:
        """Nombre del plan elegido."""
        actual = self.plan_actual()
        return actual.nombre if actual else self.config.plan

    def plan_por_nombre(self, nombre: str) -> planes.Plan | None:
        """Busca un plan por su nombre, entre los fijos y el generado."""
        if self._plan is not None and self._plan.nombre == nombre:
            return self._plan
        return planes.plan_por_nombre(nombre)

    def generar_plan_con_ia(self, objetivo: str) -> planes.Plan | None:
        """Pide a la IA un plan hecho a medida del material."""
        temas = self.temas()
        if not temas:
            return None
        plan = planes.generar_plan(
            temas, self._materia_nombre(), objetivo, self.config.proveedor, self.config.clave
        )
        if plan is not None:
            self._plan = plan
            self.config.plan = plan.nombre
            guardar(self.config)
        return plan

    # -- intenciones de la UI ---------------------------------------
    @Slot(str)
    def al_elegir_tema(self, titulo: str) -> None:
        """Cambia el tema y avisa a la UI."""
        self._tema = titulo
        self._clase = 0
        self.config.tema = titulo
        guardar(self.config)
        self.tema_cambiado.emit(titulo)

    @Slot(int)
    def al_elegir_clase(self, numero: int) -> None:
        """Cambia la clase elegida y avisa a la UI para que se reconstruya."""
        self._clase = numero
        self.tema_cambiado.emit(self._tema)

    def ir(self, vista: str) -> None:
        """Navega a una vista. La ventana conecta esta llamada."""
        self._vista_pedida = vista
        self.vista_pedida.emit(vista)

    def _siguiente(self) -> None:
        """Pasa a la siguiente tarjeta del mazo."""
        if not self._mazo:
            return
        self._i = (self._i + 1) % len(self._mazo)
        t = self._mazo[self._i]
        self.mazo.mostrar(t.frente, t.reverso, f"{self._i + 1} de {len(self._mazo)} · {t.tipo}")

    def _cargar_mazo(self) -> None:
        """Deja el mazo con las tarjetas del tema actual."""
        self._mazo = self.tarjetas_del_tema()
        self._i = 0
        if self._mazo:
            t = self._mazo[0]
            self.mazo.mostrar(t.frente, t.reverso, f"1 de {len(self._mazo)} · {t.tipo}")
        else:
            self.mazo.mostrar("Sin tarjetas en este tema", "", "0 de 0")

    # -- configuración ----------------------------------------------
    def proveedor(self) -> str:
        """Proveedor de IA configurado."""
        return self.config.proveedor

    def clave(self) -> str:
        """Clave guardada (puede ser vacía)."""
        return self.config.clave

    def tema_visual(self) -> str:
        """Apariencia guardada: claro u oscuro."""
        return self.config.tema_visual

    @Slot(str)
    def cambiar_tema_visual(self, nombre: str) -> None:
        """Guarda la apariencia y avisa a la ventana para que la aplique."""
        nombre = nombre if nombre == "oscuro" else "claro"
        if self.config.tema_visual == nombre:
            return
        self.config.tema_visual = nombre
        guardar(self.config)
        self.tema_visual_cambiado.emit(nombre)

    @Slot(str, str, str)
    def guardar_config(self, proveedor: str, clave: str, plan: str) -> None:
        """Guarda los ajustes."""
        self.config.proveedor = proveedor
        self.config.clave = clave
        self.config.plan = plan
        guardar(self.config)

    @Slot(str, str, object)
    def probar_ia(self, proveedor: str, clave: str, etiqueta: QLabel) -> None:
        """Prueba la conexión con la IA y muestra el resultado."""
        modelo = ia.PROVEEDORES[proveedor].modelos[0]
        ok, msg = ia.probar(proveedor, modelo, clave)
        _pintar_etiqueta(etiqueta, msg, ok)

    @Slot(str, object)
    def corregir_texto(self, texto: str, etiqueta: QLabel) -> None:
        """Corrige una respuesta con la IA y muestra el resultado."""
        if len(texto.strip()) < 10:
            etiqueta.setText("Escribí unas líneas primero.")
            return
        etiqueta.setText("pensando…")
        res = ia.corregir(
            self._tema,
            texto,
            self._materia_nombre(),
            proveedor=self.config.proveedor,
            clave=self.config.clave,
            modelo=self.config.modelo,
        )
        if res is None:
            etiqueta.setText("No pude corregir ahora (¿la IA está caída?).")
            return
        clase = self.clase_actual()
        if clase is not None:
            self.subir_dominio_por_nota(clase.numero, res.nota)
        etiqueta.setText(f"Nota: {res.nota}/10 · {res.comentario[:160]}")

    @Slot(str, object)
    def corregir_imagen(self, ruta: str, etiqueta: QLabel) -> None:
        """Corrige una foto de una cuenta, sin trabar la interfaz."""
        etiqueta.setText("leyendo la foto…")
        hilo = Thread(target=self._hilo_imagen, args=(ruta, etiqueta))
        hilo.start()

    def _hilo_imagen(self, ruta: str, etiqueta: QLabel) -> None:
        """Trabajo pesado: se corre fuera del hilo de la interfaz."""
        try:
            res = ia.corregir_imagen(
                ruta, self._materia_nombre(), self.config.proveedor, self.config.clave
            )
        except Exception as exc:  # noqa: BLE001
            QMetaObject.invokeMethod(
                etiqueta,
                "setText",
                Qt.ConnectionType.QueuedConnection,
                Q_ARG(str, f"no se pudo: {exc}"[:90]),
            )
            return
        texto = (
            f"Nota: {res.nota}/10 · {res.comentario[:160]}"
            if res
            else "No pude leer la foto (¿la IA está caída?)."
        )
        QMetaObject.invokeMethod(
            etiqueta, "setText", Qt.ConnectionType.QueuedConnection, Q_ARG(str, texto)
        )


def _pintar_etiqueta(etiqueta: QLabel, texto: str, ok: bool) -> None:
    """Pone el texto y el color según el resultado."""
    etiqueta.setText(texto)
    etiqueta.setProperty("dorado", "1" if ok else "0")
    etiqueta.style().unpolish(etiqueta)
    etiqueta.style().polish(etiqueta)
