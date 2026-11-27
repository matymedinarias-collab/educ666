"""Tests de las clases, los niveles, los planes y el podcast."""

from __future__ import annotations

from educ.core import niveles, planes
from educ.core.clase import armar_clases
from educ.services import podcast


def _indice() -> dict:
    return {
        "topics": [
            {
                "title": "01_MODULO_1",
                "resumen": "texto uno",
                "definitions": [{"term": "Paratexto", "definition": "lo que acompaña"}],
                "actividades": [
                    {
                        "n": 1,
                        "titulo": "Actividad 1",
                        "consigna": "Explicá",
                        "modelo": "",
                        "pauta": "",
                    }
                ],
                "key_points": ["punto uno"],
                "text": "",
            },
            {
                "title": "02_MODULO_2",
                "resumen": "texto dos",
                "definitions": [],
                "actividades": [],
                "key_points": [],
                "text": "",
            },
        ],
        "videos": [{"modulo": "01", "nombre": "Clase 1.mp4", "ruta": "/x.mp4", "duracion": "60"}],
        "textos": [],
        "examenes": [],
    }


def test_clases_unen_nivel_y_contenido() -> None:
    """Cada clase junta el nivel con su video, tarjetas y actividades."""
    clases = armar_clases(_indice(), "seminario")
    assert [c.numero for c in clases] == [1, 2]
    assert clases[0].videos[0]["nombre"] == "Clase 1.mp4"
    assert clases[0].actividades[0]["n"] == 1
    assert clases[0].tarjetas


def test_ruta_de_la_clase_en_orden() -> None:
    """La ruta empieza por la explicación del texto y deja el video al final."""
    clase = armar_clases(_indice(), "seminario")[0]
    titulos = [p["titulo"] for p in clase.ruta()]
    assert titulos == [
        "Explicación",
        "Video",
        "Tarjetas",
        "Lectura",
        "Actividad",
        "Corregir con IA",
    ]


def test_nivel_de_tema() -> None:
    """Saca el número del título."""
    assert niveles.nivel_de_tema("01_MODULO_1") == 1
    assert niveles.nivel_de_tema("M4_Inecuaciones") == 4
    assert niveles.nivel_de_tema("sin numero") == 1


def test_progreso_nivel() -> None:
    """El dominio se promedia entre los temas del nivel."""
    indice = {"topics": [{"title": "01_A"}, {"title": "01_B"}, {"title": "02_C"}]}
    prog = niveles.progreso_nivel(indice, [{"topic": "01_A", "domain": 50, "minutes": 20}])
    # el nivel 1 tiene dos temas: uno al 50 y otro al 0
    assert prog[1]["dominio"] == 25
    assert prog[1]["temas"] == 2
    assert prog[1]["empezados"] == 1
    assert prog[2]["empezados"] == 0


def test_planes_fijos() -> None:
    """Los planes que vienen con la app."""
    nombres = [p.nombre for p in planes.planes_fijos()]
    assert "Pomodoro 25/5" in nombres
    assert "Junior (entrevista)" in nombres


def test_parsear_plan_de_la_ia() -> None:
    """Interpreta el plan que devuelve la IA."""
    txt = (
        "NOMBRE: Plan propio\nDETALLE: a tu ritmo\nTRABAJO: 40\n"
        "DESCANSO: 8\nCICLOS: 3\nTEMAS: A | B | C"
    )
    plan = planes._parsear_plan(txt, ["A", "B"])
    assert plan is not None
    assert plan.nombre == "Plan propio"
    assert plan.trabajo == 40
    assert plan.ciclos == 3
    assert plan.temas == ("A", "B", "C")


def test_plan_se_redispara_solo() -> None:
    """Los minutos quedan dentro de un rango razonable."""
    txt = "NOMBRE: X\nTRABAJO: 9999\nDESCANSO: 0\nCICLOS: 99"
    plan = planes._parsear_plan(txt, [])
    assert plan is not None
    assert plan.trabajo == 180
    assert plan.descanso == 1
    assert plan.ciclos == 12


def test_plan_y_desplan() -> None:
    """El plan se guarda y se recupera igual."""
    plan = planes.Plan("Mío", "detalle", 30, 5, 4, generado=True, temas=("A",))
    de = planes.plan_desde_dict(planes.plan_a_dict(plan))
    assert de.nombre == "Mío"
    assert de.temas == ("A",)


def test_podcast_por_materia() -> None:
    """El guion cambia según la materia."""
    topic = {"title": "T", "resumen": "r", "key_points": ["p"]}
    semi = podcast.guion(topic, "seminario")
    py = podcast.guion(topic, "python")
    assert any(
        t["tramo"] == "Error común" and "Con los textos" in t["texto"] for t in semi
    )
    assert any(
        t["tramo"] == "Error común" and "Acá la duda aparece" in t["texto"] for t in py
    )


def test_texto_completo_del_podcast() -> None:
    """El guion se puede pasar a un solo texto."""
    tramos = podcast.guion({"title": "T", "resumen": "r", "key_points": []}, "seminario")
    texto = podcast.texto_completo(tramos)
    assert "Estudiante:" in texto
    assert "Profesor:" in texto
    assert "Arranquemos" in texto
