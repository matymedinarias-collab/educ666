# educ

App de estudio de escritorio: niveles, tarjetas, podcast y corrección con IA.

Pensada para el ingreso a la universidad. Lee una carpeta de apuntes (una
subcarpeta por tema), arma clases con video, tarjetas, lectura, actividades y
corrección, y con el cuadernillo indexa textos y exámenes.

## Instalar

```bash
python -m pip install -e ".[dev]"
```

Requiere Python 3.12 o más nuevo y PySide6. En Wayland corre nativo; en X11
también funciona.

## Arrancar

```bash
educ
```

o bien `python -m educ.main`.

## Las materias

Las materias se dan de alta con su carpeta de apuntes desde la pantalla «Hoy».
Cada una guarda su índice en `~/.educ/data/<slug>.json` y su progreso en
~/.educ/data/<slug>-state.json`. El registro vive en `~/.educ/materias.json`.

### Materia nueva

El botón **Materia nueva** (en «Hoy») abre un diálogo con dos caminos:

- **Armar con IA**: ponés el nombre, el alcance y cuántos temas querés; la IA
  devuelve la lista de temas en orden de estudio.
- **Voy a subir mis apuntes**: crea la materia vacía y abre el diálogo de
  contenido, donde elegís un tema (o escribís uno nuevo) y subís PDF, DOCX,
  texto o video. La IA resume el apunte y arma las tarjetas, los puntos clave,
  las definiciones y las actividades.

En los dos casos el contenido queda en el índice de la materia y alimenta las
pantallas de Clase, Clases, Podcast, Repaso y las preguntas de verificación.

## Las pantallas

- **Hoy**: nivel, XP, racha y la ruta de la clase actual.
- **Clase**: video, tarjetas, lectura, actividad y corrección con IA, en orden.
  «APRENDE» explica como un profesor y también se puede escuchar.
- **Clases**: cada nivel con su dominio.
- **Podcast**: una charla en dos voces (profesor y estudiante) sobre el tema,
  para escuchar o leer por turnos.
- **Planes**: planes fijos y un plan generado con IA.
- **Repaso**: según la materia (textos, exámenes o minicódigo).
- **Configuración**: proveedor de IA, clave y plan de estudio.

## Desarrollo

```bash
python -m pytest -q
python -m ruff check .
python -m mypy src
```

## Licencia

MIT
