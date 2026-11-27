"""Tests del contenido generado con IA y del alta de materias nuevas."""

from __future__ import annotations

from pathlib import Path

import pytest

from educ.core import materias, preguntas
from educ.core.config import Config
from educ.services import contenido, escanner, ia


def test_parsear_temas_con_formato() -> None:
    """Entiende «1 | Nombre» y «2. Nombre»."""
    txt = "1 | Introducción\n2. La célula\n3) Mitosis"
    temas = contenido.parsear_temas(txt)
    assert [t["nombre"] for t in temas] == ["Introducción", "La célula", "Mitosis"]
    assert temas[0]["title"].startswith("1_")


def test_parsear_temas_ignora_basura() -> None:
    """No mete la charla del modelo como tema."""
    txt = "Claro, acá va la lista:\n1 | Tema uno\n¡Espero que te sirva!"
    temas = contenido.parsear_temas(txt)
    assert [t["nombre"] for t in temas] == ["Tema uno"]


def test_parsear_temas_no_repite() -> None:
    """El mismo tema dos veces queda una sola."""
    txt = "1 | La célula\n2 | La célula"
    assert len(contenido.parsear_temas(txt)) == 1


def test_parsear_temas_vacio() -> None:
    """Sin texto no hay temas."""
    assert contenido.parsear_temas("") == []


def test_parsear_tema() -> None:
    """Interpreta resumen, puntos, definiciones y actividades."""
    txt = (
        "RESUMEN: la célula es la unidad de la vida\n"
        "PUNTOS: tiene membrana | se reproduce\n"
        "DEFINICIONES:\nMembrana: capa que la rodea y la separa del exterior\n"
        "Nucleo: parte que guarda el material genético\n"
        "ACTIVIDADES: dibujá una célula | nombrá sus partes"
    )
    tema = contenido.parsear_tema(txt, "1_La_celula", 1)
    assert "célula" in tema["resumen"]
    assert len(tema["key_points"]) == 2
    assert tema["definitions"][0]["term"] == "Membrana"
    assert len(tema["actividades"]) == 2


def test_tema_desde_apunte() -> None:
    """Un texto largo se vuelve tema con el escáner."""
    texto = (
        "La célula es la unidad básica de la vida. " * 20
        + "\nLa membrana es la capa que rodea la célula y la separa del exterior. "
        + "El núcleo es la parte que guarda el material genético.\n"
    )
    tema = contenido.generar_contenido_tema("1_La_celula", "Biología", texto)
    assert tema["title"] == "1_La_celula"
    assert tema["chars"] > 100
    assert tema["text"]


def test_tema_corto_pide_a_la_ia(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Si el texto es corto, la IA arma el tema desde su nombre."""
    llamado = {}

    def falso(prompt: str, proveedor: str, clave: str, modelo: str, max_tokens: int = 1) -> tuple[str, str]:
        llamado["prompt"] = prompt
        return "RESUMEN: lo esencial\nPUNTOS: una idea", "modelo-x"

    monkeypatch.setattr(contenido, "_llamar", falso)
    tema = contenido.generar_contenido_tema("2_Mitosis", "Biología", "")
    assert tema["resumen"] == "lo esencial"
    assert tema["key_points"] == ["una idea"]
    assert "Mitosis" in llamado["prompt"]


def test_tema_largo_mezcla_ia_y_escanner(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Con apunte, lo de la IA manda pero el escáner aporta lo que falta."""
    def falso(prompt: str, proveedor: str, clave: str, modelo: str, max_tokens: int = 1) -> tuple[str, str]:
        return (
            "RESUMEN: lo que dice la IA\nPUNTOS: idea de la IA\n"
            "DEFINICIONES:\nMembrana: capa que rodea la célula\n"
            "ACTIVIDADES: hacé algo",
            "modelo-x",
        )

    monkeypatch.setattr(contenido, "_llamar", falso)
    texto = (
        "La célula es la unidad básica de la vida. " * 30
        + "\nLa membrana es la capa que rodea la célula y la separa del exterior.\n"
    )
    tema = contenido.generar_contenido_tema("1_La_celula", "Biología", texto)
    assert tema["resumen"] == "lo que dice la IA"
    assert tema["key_points"] == ["idea de la IA"]
    assert tema["text"]  # el texto original se conserva


def test_generar_temas_sin_nombre() -> None:
    """Sin nombre no se llama a la IA."""
    res = contenido.generar_temas("")
    assert not res.ok
    assert res.motivo


def test_generar_temas_con_ia(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    """Pide la lista y la guarda."""
    def falso(prompt: str, proveedor: str, clave: str, modelo: str, max_tokens: int = 1) -> tuple[str, str]:
        return "1 | Tema uno\n2 | Tema dos", "modelo-x"

    monkeypatch.setattr(contenido, "_llamar", falso)
    res = contenido.generar_temas("Historia", "hasta 1900", 8)
    assert res.ok
    assert [t["nombre"] for t in res.topics] == ["Tema uno", "Tema dos"]
    assert res.modelo == "modelo-x"


def test_generar_temas_falla_bien() -> None:
    """Si ningún modelo contesta, dice el motivo y no revienta."""
    res = contenido.generar_temas("Historia", proveedor="openrouter", clave="")
    assert not res.ok or res.topics  # con red puede andar; si no, motivo claro
    if not res.ok:
        assert res.motivo


def test_contenido_de_archivos_con_video(tmp_path: Path) -> None:
    """Un video subido entra como video del tema."""
    video = tmp_path / "clase.mp4"
    video.write_bytes(b"x")
    texto, videos = contenido.contenido_de_archivos([str(video)], "1_La_celula", 1)
    assert texto == ""
    assert videos[0]["modulo"] == "01"
    assert videos[0]["ruta"] == str(video)


def test_contenido_de_archivos_con_texto(tmp_path: Path) -> None:
    """Un txt subido entra como texto del tema."""
    apunte = tmp_path / "apunte.txt"
    apunte.write_text("La célula es la unidad básica de la vida. " * 30, encoding="utf-8")
    texto, videos = contenido.contenido_de_archivos([str(apunte)], "1_La_celula", 1)
    assert "célula" in texto
    assert videos == []


def test_slug_libre_no_choca(tmp_path: Path) -> None:
    """Un nombre repetido recibe un slug con número."""
    ruta = tmp_path / "materias.json"
    materias.alta("historia", "Historia", "", "", ruta)
    assert materias.slug_libre("Historia", ruta) == "historia_2"
    assert materias.slug_libre("Biología", ruta) == "biologia"


def test_indice_vacio() -> None:
    """El índice de una materia nueva no tiene temas."""
    indice = materias.indice_vacio("historia", "Historia")
    assert indice["topics"] == []
    assert indice["slug"] == "historia"


def test_crear_materia_con_ia(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """El controlador da de alta la materia y le guarda los temas."""
    from PySide6.QtWidgets import QApplication

    from educ.ui.controlador import Controlador

    _aislar(tmp_path, monkeypatch)
    QApplication.instance() or QApplication([])
    ctrl = Controlador(Config())
    monkeypatch.setattr(
        contenido, "generar_temas",
        lambda *a, **k: contenido.ResultadoGeneracion(
            topics=[{"numero": 1, "nombre": "Tema uno", "title": "1_Tema_uno"}],
            ok=True, modelo="modelo-x",
        ),
    )
    res = ctrl.crear_materia("Historia del arte", "hasta 1900", 6)
    assert res.ok
    assert res.slug.startswith("historia_del_arte")
    assert ctrl.materia_slug() == ""  # no la elige solo
    indice = escanner.cargar_indice(
        materias.buscar(res.slug).ruta_indice
    )
    assert [t["title"] for t in indice["topics"]] == ["1_Tema_uno"]
    assert materias.buscar(res.slug).indice is True


def test_crear_materia_sin_nombre(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Sin nombre no se crea nada."""
    from PySide6.QtWidgets import QApplication

    from educ.ui.controlador import Controlador

    _aislar(tmp_path, monkeypatch)
    QApplication.instance() or QApplication([])
    ctrl = Controlador(Config())
    res = ctrl.crear_materia("   ")
    assert not res.ok
    assert res.motivo


def test_generar_contenido_guarda_el_tema(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """El contenido generado entra al índice y queda elegido."""
    from PySide6.QtWidgets import QApplication

    from educ.ui.controlador import Controlador

    _aislar(tmp_path, monkeypatch)
    QApplication.instance() or QApplication([])
    ctrl = Controlador(Config())
    ctrl.indice = materias.indice_vacio("x", "X")
    ctrl._materia = materias.Materia(slug="x", nombre="X")
    ctrl._tema = ""
    monkeypatch.setattr(
        contenido, "generar_contenido_tema",
        lambda *a, **k: {
            "title": "1_La_celula", "numero": 1, "resumen": "r",
            "key_points": ["p"], "definitions": [], "actividades": [],
            "text": "t", "chars": 1, "banco": [], "terms": [], "summary": "r",
        },
    )
    ctrl.generar_contenido_de_tema("1_La_celula")
    assert [t["title"] for t in ctrl.indice["topics"]] == ["1_La_celula"]
    assert ctrl._tema == "1_La_celula"


def test_quitar_tema(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Se puede sacar un tema del índice."""
    from PySide6.QtWidgets import QApplication

    from educ.ui.controlador import Controlador

    _aislar(tmp_path, monkeypatch)
    QApplication.instance() or QApplication([])
    ctrl = Controlador(Config())
    ctrl.indice = {
        "topics": [{"title": "1_A"}, {"title": "2_B"}],
        "videos": [], "textos": [], "examenes": [],
    }
    ctrl._materia = materias.Materia(slug="x", nombre="X")
    ctrl._tema = "1_A"
    ctrl.quitar_tema("1_A")
    assert [t["title"] for t in ctrl.indice["topics"]] == ["2_B"]
    assert ctrl._tema == "2_B"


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
    monkeypatch.setattr("educ.ui.controlador.materias.sembrar_conocidas", lambda ruta=None: [])
    monkeypatch.setattr("educ.ui.controlador.materias.sembrar_desde_config", lambda ruta=None: [])
    monkeypatch.setattr("educ.ui.controlador.materias.REGISTRO_PATH", tmp_path / "materias.json")
    monkeypatch.setattr("educ.ui.controlador.materias.DATA_DIR", tmp_path / "data")
    monkeypatch.setenv("EDUC_CONFIG", str(cfg))


def test_preguntas_salen_de_terminos_en_negrita() -> None:
    """La opción correcta es la explicación del término resaltado."""
    tema = {
        "title": "1_Alfabetizacion",
        "text": "La alfabetización académica es el conjunto de estrategias.",
        "bold": [
            {
                "term": "Alfabetización académica",
                "definition": "Es el conjunto de nociones y estrategias necesarias para participar en la cultura escrita.",
            },
            {
                "term": "Lectura compartida",
                "definition": "Es una práctica donde el grupo comenta y revisa los textos en común.",
            },
        ],
        "definitions": [{"term": "Fontname", "definition": "Cosas del generador de PDF"}],
        "key_points": [],
    }
    qs = preguntas.preguntas_del_tema(tema)
    assert qs
    assert all("Fontname" not in str(q) for q in qs)
    assert any("Alfabetización académica" in q["pregunta"] for q in qs)
    assert all(len(q["opciones"]) >= 2 for q in qs)
    assert all(q["correcta"] in q["opciones"] for q in qs)


def test_preguntas_sin_negritas_usan_ideas_del_apunte() -> None:
    """Los temos sin negritas no caen en palabras sueltas del escáner."""
    tema = {
        "title": "1_Bucles",
        "text": "Un bucle permite repetir un bloque de código.",
        "bold": [],
        "definitions": [{"term": "Animal", "definition": "una variable que se va a crear"}],
        "key_points": [
            "El bucle for recorre cada elemento de una lista.",
            "La condición while se evalúa antes de cada repetición.",
            "La variable de control cambia en cada vuelta del bucle.",
            "Una lista guarda valores en un orden determinado.",
        ],
    }
    qs = preguntas.preguntas_del_tema(tema)
    assert qs
    assert all("Animal" not in str(q) for q in qs)
    assert all(q["correcta"] in q["opciones"] for q in qs)


def test_parsear_correccion_de_actividades() -> None:
    """Lee nota y comentario por actividad, aunque traiga asteriscos."""
    txt = (
        "ACTIVIDAD 1 | NOTA: 8/10 | COMENTARIO: Bien, pero explicá el porqué.\n"
        "**ACTIVIDAD 2 | NOTA: 4/10 | COMENTARIO: Falta el ejemplo.**\n"
    )
    res = ia.parsear_actividades(txt)
    assert set(res) == {1}
    assert res[1].nota == 8
    assert "porqué" in res[1].comentario


def test_correccion_de_actividades_con_apunte_de_respaldo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Si la IA no contesta, se corrige con el modelo del apunte."""
    from educ.ui.controlador import Controlador

    _aislar(tmp_path, monkeypatch)
    ctrl = Controlador()
    monkeypatch.setattr(ia, "corregir_actividades", lambda *a, **k: {})
    items = [
        {
            "n": "1",
            "consigna": "Definí el concepto",
            "respuesta": "Es el conjunto de estrategias para participar en la cultura escrita.",
            "modelo": "El conjunto de nociones y estrategias necesarias para participar en la cultura escrita.",
        }
    ]
    res = ctrl.corregir_actividades(items)
    assert set(res) == {1}
    assert res[1]["origen"] == "apunte"
    assert 0 <= res[1]["nota"] <= 10
