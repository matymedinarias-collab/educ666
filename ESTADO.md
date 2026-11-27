# educ — estado y plan

Proyecto: /home/daty/educ  (sucesor de Astra PC, en /home/daty/astra-pc)
Interfaz: PySide6 6.12. Python 3.14 en el venv del agente.
Datos: ~/.educ/config.json y ~/.educ/data/<materia>.json

## Por dónde iba

Hecho y verificado (72 tests en verde, ruff limpio, mypy sin errores en 22
archivos, las 7 pantallas navegan, el paquete se construye y el entry point
`educ` arranca la ventana):
- Estructura profesional: src layout, pyproject.toml (PEP 621), py.typed,
  ruff + mypy --strict + pytest. 4.200 líneas en 22 módulos.
- Capas separadas: core (config, estado, modelo, niveles, planes, clase,
  materias), services (ia, material, escanner, podcast, ejecutar, reproducir),
  ui (tema, widgets, pantallas, controlador, ventana).
- MVC con signal/slot; los servicios no conocen Qt.
- Contenido de Astra PC portado: escáner (PDF, DOCX, HTML, videos, cuadernillo,
  exámenes, actividades, banco), tarjetas por materia, guion por materia.
- Clase y nivel unidos en una sola entidad (Clase): video, tarjetas, lectura,
  actividades y corrección, con su ruta en orden.
- Planes: 5 fijos + generador con IA (probado: devolvió plan de 4 semanas).
- Podcast: pestaña nueva con el guion por tramos.
- Pantallas: Hoy, Clase, Clases, Podcast, Planes, Repaso, Configuración.

Verificado con las tres materias: seminario 16 temas / 13 clases / 12 videos /
15 textos / 5 exámenes; matemática 10 / 10 / 10 / 16; python 22 / 22 / 22.

## Arranque automático y selector de materia (hecho)

- `core/materias.py`: registro en `~/.educ/materias.json` (permisos 600) con
  `Materia(slug, nombre, carpeta, cuadernillo, indice)`. Cada materia guarda su
  índice en `~/.educ/data/<slug>.json` y su progreso en
  `~/.educ/data/<slug>-state.json`.
- `sembrar_conocidas()` da de alta las tres carpetas de apuntes si existen;
  `sembrar_desde_config()` migra la config vieja una sola vez.
- El controlador arranca con la materia de la config (o la primera) y **carga
  el índice y el progreso sin escanear a mano**.
- Selector de materia en la barra superior (`QComboBox` con el slug en `userData`).
  Al cambiar, `al_elegir_materia` guarda el estado, recarga índice/progreso,
  emite `clases_cambiadas` y la ventana reconstruye las pantallas.
- `guardar_state()` se llama al cambiar de materia y al cerrar la app
  (`aboutToQuit`). `rescanear()` reescanea la carpeta de la materia activa.
- El Panel ofrece «Escanear ahora» si la carpeta está elegida pero el índice
  falta, y «Dar de alta una materia» si no hay ninguna.

## Contenido y acabado (hecho)

- **Escáner del cuadernillo**: `parse_textos` parte `textos.pdf` por el rótulo
  `TEXTO N` (15 textos) y `parse_consignas` saca las consignas de los exámenes.
  Los exámenes enunciado también aportan sus consignas como actividades del tema.
- **Videos por carpeta**: si el archivo no dice el módulo, se usa la subcarpeta
  (`_modulo_de(fn) or _modulo_de(carpeta)`). Verificado: 12 / 10 / 22 videos.
- **Repaso de python**: la consigna se arma con el tema y sus puntos clave
  (`material.consigna_python`) y se muestra un ejemplo del apunte
  (`material.ejemplo_python`).
- **Corrección con imagen**: probada de punta a punta con
  `nvidia/nemotron-3.5-super-vl:free` (nota 10 en una ecuación de muestra) y
  desde la pantalla Repaso, con el hilo que actualiza la etiqueta.
- **Migración de Astra PC**: `core/migrar.py` vuelca `topics` (pct) a `rows` y
  `spaced` a `repasos`. Idempotente: ya corrió sobre las tres materias.
- **Podcast con voz**: `services/voz.py` sintetiza con edge-tts
  (`es-AR-ElenaNeural`) a `~/.educ/archivos/audio/guion-<hash>.mp3`, lo reutiliza y lo
  abre con mpv `--no-video`. Botones «Escuchar» y «Volver a generar».
- **Pomodoro por plan**: `Pomodoro.aplicar_plan()` toma los minutos del plan
  elegido; se aplica al arrancar y al guardar en Configuración.
- **Archivos propios (esta sesión)**: todo lo que genera educ vive en
  `~/.educ/archivos/` — `audio/` (5 MP3 migrados, con `~/.educ/audio` como
  enlace al nuevo lugar por compatibilidad) y `contenido/` (antes `/tmp/educ-contenido`,
  ahora `services/escanner.carpeta_plana()` copia ahí los archivos sueltos).
  Backup de los MP3 originales en `~/.educ/backup-20261126-210705/audio/`.
  Verificado: 153 tests, ruff y mypy limpios; los JSON de `~/.educ/data/`
  quedaron con el mismo hash antes y después de la suite.
- **Empaquetado**: `python -m build` produce el whl con los 22 módulos; el entry
  point `educ` instalado arranca la ventana (1200x760 flotante).

## Clase: divisiones, diseño y cuelgues (hecho)

- **El «cuelgue» de Clases**: `al_elegir_clase` cambiaba la clase pero nunca
  avisaba a la ventana, así que la pantalla no se reconstruía. Ahora
  `Controlador.ir()` emite `vista_pedida` y la ventana navega; el botón
  «Abrir clase» elige la clase y va a la pantalla Clase.
- **Temas en orden de estudio**: `temas()` ordena por número de módulo
  (`_clave_tema`), así Python arranca en P1 y no en P10.
- **Mazo usable**: `_cargar_mazo()` deja las tarjetas del tema en `_mazo`;
  antes `_tarjetas` estaba siempre vacío y Siguiente/Voltear no hacían nada.
  Se recarga al cambiar de tema y al entrar a la pantalla Clase.
- **Rendimiento**: `clases()` regeneraba todo el contenido (5,7 s con el índice
  de 4 MB de seminario). Ahora se calcula una vez (`_clases_sucias`) y
  `tarjetas_del_tema()` se cachea por tema. Pantalla Clase: de 22,9 s a 0,3 s.
- **Diseño**: `TarjetaClase` (número grande, nombre, barra de dominio) y
  `Seccion` (rótulo con borde izquierdo de acento y línea divisora). El cuerpo
  tiene ancho máximo de 860 px y va centrado. QSS nuevo para tarjetas, secciones,
  número de clase y barra.
- 77 tests en verde (5 nuevos en `test_clase_pantalla.py`), ruff y mypy limpios.

## Dominio, pomodoro, pestañas y color (hecho)

- **Dominio evaluado** (`core/dominio.py`): el dominio por clase se guarda en
  `state["clases"]` y **nunca baja** (`subir_dominio` toma el máximo). Sube al
  marcar la clase como hecha (100) o al corregir con la IA (nota 9+ → 100,
  5-9 → 50-100, menos → menos). `migrar_dominio` pasa el dominio viejo por tema
  a por clase una sola vez. El total es el promedio de las clases.
- **Botón «Ya la hice»** en la cabecera de la Clase; pasa a «Completada ✓».
- **Pomodoro**: muestra el estado (estudiar / descanso / pausado), el reloj se
  pone en dorado al estudiar y se apaga en el descanso, y al terminar el ciclo
  anota los minutos (`anotar_minutos` → XP, minutos hoy y `sesiones`). La barra
  superior pasó a dos filas para que no se desborde.
- **Pestañas con cierre**: botón ✕ que cierra la pestaña actual (nunca «Hoy») y
  un selector «Reabrir pestaña…» para volver a abrirla.
- **Reproductor dentro de la app** (`services/reproducir.py`): el video y el
  audio se reproducen con QtMultimedia, con play, pausa y cierre. Antes se
  abría mpv en una ventana aparte que no se podía cerrar desde educ.
- **Podcast**: `voz.sintetizar` devuelve un `ResultadoVoz` con el motivo del
  fallo, reintenta 3 veces con timeout y dice si el audio era nuevo o ya estaba.
  Los botones quedaron arriba, siempre a la vista.
- **Color y columnas**: `Grilla` de N columnas (4 en las tarjetas de estado, 2
  en Clases y en las actividades). Cada sección de la Clase tiene el borde
  izquierdo de un color (acento, dorado, acento, éxito, peligro). Cuerpo de
  1000 px centrado.
- 99 tests en verde (25 nuevos en `test_dominio.py`, `test_clase_pantalla.py` y
  `test_pomodoro.py`), ruff y mypy limpios.

## Sin símbolos, sombras, dominio en 0 y preguntas (hecho)

- **Símbolos fuera**: los botones ya dicen «Estudiar», «Pausar», «Cerrar»,
  «Reproducir», «Pausa» y «Completada», en vez de ▶, ❚❚, ✕, ✓ y ◆. El rombo
  del logo también se sacó.
- **Sombras**: `sombra()` en `widgets.py` le pone `QGraphicsDropShadowEffect` a
  las tarjetas (desenfoque 30, alfa 200, desplazadas 6 px). Las tarjetas pasaron
  a `superficie2` para que el contraste las recorte del fondo.
- **Dominio en 0**: `migrar_dominio` ya no traspasa el 50 % de Astra PC; el
  dominio arranca en 0 y sube al verificar o completar. Los estados de las tres
  materias quedaron en `clases: {}`, `xp: 0`, `nivel: 1`.
- **Preguntas de verificación** (`core/preguntas.py`): sección «6 · VERIFICAR
  CON PREGUNTAS» en la Clase, con 5 preguntas de opción múltiple (¿qué es X? y
  cuál palabra se explica). Al corregir, la nota sube el dominio de la clase
  (nunca lo baja). Las preguntas salen de las tarjetas del tema, que ya filtran
  los términos basura del escáner.
- 106 tests en verde (7 nuevos en `test_preguntas.py`), ruff y mypy limpios.

## Materia nueva con IA (hecho)

- **Botón «Materia nueva»** en la pantalla Hoy, primero, con la tarjeta
  «¿Falta una materia?». Abre `DialogoMateriaNueva` (`ui/dialogos.py`).
- **Dos caminos**: «Armar con IA» pide el nombre, el alcance y la cantidad de
  temas, y la IA devuelve la lista en orden; «Voy a subir mis apuntes» crea la
  materia vacía y abre `DialogoContenido`.
- **`services/contenido.py`**: `generar_temas` (lista de temas con IA),
  `generar_contenido_tema` (resumen, puntos, definiciones y actividades), y
  `contenido_de_archivos` (junta el texto de PDF/DOCX/txt y los videos).
  `parsear_temas` y `parsear_tema` entienden la salida del modelo; si la IA no
  contesta, devuelve el motivo y no inventa nada.
- **El escáner sigue aportando**: con un apunte largo, la IA resume y el
  escáner aporta las definiciones y los puntos que la IA dejó pasar, sin
  repetir (`_definiciones_unidas`).
- **`core/materias.py`**: `slug_de`, `slug_libre` («Historia» → `historia_2`
  si ya existe) e `indice_vacio`.
- **El controlador**: `crear_materia`, `generar_contenido_de_tema` (guarda el
  tema y lo deja elegido) y `quitar_tema`.
- Verificado con la IA real: «Historia del arte» → 8 temas; «Biología» con un
  apunte subido → 6 tarjetas, 5 preguntas, clase con lectura y guion.
- 120 tests en verde (19 en `test_contenido.py`), ruff y mypy limpios.

## Pantallas en negro y ventana duplicada (arreglado)

- **Síntoma**: al abrir Clase o navegar, la app quedaba casi toda negra y
  aparecía una segunda ventana «educ» de 1200x642 (el área de contenido)
  superpuesta; el OCR mostraba las tarjetas de «Clases» en esa ventana suelta.
- **Causa 1**: `Ventana.ir_a()` sacaba la pantalla anterior con
  `setParent(None)`. En Wayland esa pantalla podía quedar como ventana
  top-level visible con fondo negro, mientras la ventana principal se quedaba
  sin contenido. Ahora las pantallas viven en un `QStackedWidget` y solo se
  cambia `setCurrentWidget`; `cerrar_pestana_actual` también las saca del
  apilado y las libera.
- **Causa 2**: `Reproductor` creaba un `QVideoWidget` con fondo `#000000` apenas
  se abría la pestaña Clase; en Wayland pintaba un rectángulo negro enorme
  antes de reproducir. Ahora el video se crea recién al apretar «Reproducir»,
  con altura fija y un cartel de espera con el tema.
- **Verificado en vivo**: una instancia nueva en el workspace 1 muestra una
  sola ventana (1200x760) y 0,3–0,6 % de píxeles negros; entrar a Clase ya no
  pone negra la app, y el video renderiza al reproducirlo. 127 tests
  recolectados (126 en verde, 1 salteado; 3 nuevos en `test_estabilidad_ui.py`),
  ruff y mypy limpios.
- Nota: los tests con `QT_QPA_PLATFORM=offscreen` pueden terminar en segfault
  al salir (también pasaba con el código anterior); con Wayland real pasan.

## Video sin surface nativa y sección que enseña (hecho)

- **Bug del video en Wayland/Hyprland**: con `QVideoWidget` el frame salía
  estirado, el texto se duplicaba y la ventana de educ quedaba hasta 66 % en
  negro (verificado por captura: 12 % negro al abrir, 58–66 % después de
  reproducir). `services/reproducir.py` ahora usa `QVideoSink` + `LienzoVideo`,
  un `QWidget` que pinta cada `QVideoFrame` con `QPainter`: no hay surface
  nativa ni ventana hija. Verificado: 1280×720 recibidos, 0,36 % de negro con
  el video sonando, y el placeholder vuelve al cerrar.
- **Sección «2 · APRENDE» en la Clase**: antes la app solo evaluaba (video,
  tarjetas, preguntas). `services/ensenanza.py` arma una explicación con IDEA,
  PASO A PASO, EJEMPLO y ERROR COMÚN a partir del material de la clase; si la
  IA no contesta, cae al apunte sin inventar datos. Se genera en un hilo, se
  guarda en `state["explicaciones"][numero]` y se reutiliza. Botón «Enséñame
  este tema». Las preguntas pasaron al final (sección 7) para que la
  explicación quede antes de la evaluación.
- 132 tests recolectados (131 en verde, 1 salteado), ruff y mypy limpios.

## Apariencia clara y video full/mini (hecho)

- **Tema claro por defecto**: `Config.tema_visual` (nuevo, separado de
  `tema` que es el tema de estudio) arranca en «claro». `tema.paleta()`
  devuelve CLARO u OSCURO, `main.py` y `Ventana` aplican la guardada, y
  Configuración tiene un selector «Apariencia» que guarda y avisa por la
  señal `tema_visual_cambiado`. El fondo del lienzo de video sigue la
  paleta (`app._property("educ_fondo_video")`). Verificado en Wayland:
  fondo claro #F6F4FA, 1 % de negro, texto legible.
- **Video a pantalla completa y mini**: `Reproductor` tiene «Pantalla
  completa» y «Mini». Mueve el mismo `LienzoVideo` a una `VentanaVideo`
  flotante (fullscreen o 400×260 siempre arriba) y el mismo botón lo
  devuelve a la tarjeta; Escape y cerrar la ventana también vuelven.
  No se crea un segundo reproductor ni se corta la reproducción.
- **Controles de reproducción**: la barra de la ventana full/mini trae
  «−10 s», Pausa/Reproducir, «+10 s», barra de progreso, tiempo y «Salir».
  Doble clic en el video alterna pantalla completa; espacio y flechas
  izquierda/derecha hacen lo mismo que los botones. La tarjeta de la clase
  también tiene «−10 s» y «+10 s».
- 136 tests en verde, ruff y mypy limpios.

## Crash de video y clases conversadas (hecho)

- **Crash después de unos minutos**: los coredumps mostraban SIGSEGV en
  `QVideoFrame.toImage()` → `qImageFromVideoFrame` de Qt Multimedia. El decoder
  FFmpeg entregaba frames VA-API que no se pueden mapear (`Cannot map a video
  frame in ReadOnly mode!`). `main.py` fuerza decode por software con
  `QT_FFMPEG_DECODING_HW_DEVICE_TYPES=,` y
  `QT_DISABLE_HW_TEXTURES_CONVERSION=1` antes de importar PySide6;
  `LienzoVideo.mostrar()` descarta frames inválidos, no legibles o con handle
  de hardware. Bucle real de 150 s: antes EXIT=139, después 3546 frames y
  EXIT=0.
- **Podcast activo al cambiar de pestaña**: el video seguía reproduciéndose
  debajo del podcast. `Ventana.ir_a()` y `cerrar_pestana_actual()` llaman a
  `al_salir()` de la pantalla anterior (video y audio se pausan; el lienzo
  vuelve del full/mini). Escenario real Clase→Podcast 60 s: EXIT=0 y el
  reproductor queda en `PausedState`.
- **Podcast conversado**: `services/podcast.py` arma una charla alternada
  profesor/estudiante desde el material del tema; con IA configurada pide una
  versión más natural y si no contesta usa el guion local (nada inventado).
  `services/voz.py` sintetiza cada turno con voz fija (Tomas/Elena) y los une
  con ffmpeg y una pausa de 180 ms. Verificado con edge-tts real: MP3 mono
  24 kHz de 12,24 s para 3 turnos; la segunda llamada reutiliza el cache y
  «Volver a generar» fuerza una nueva con `forzar=True`.
- La IA, edge-tts y ffmpeg corren en un hilo (señal `voz_lista`), así que
  «Escuchar» no congela la interfaz mientras se genera la charla. El botón
  hace lo mismo con la explicación del profesor en «APRENDE».
- **Explicación como profesor**: `services/ensenanza.py` pide frases habladas
  en vos con transiciones; la sección «2 · APRENDE» tiene «Escuchar
  explicación», que usa voz de profesor y saca rótulos/viñetas para TTS.
- 153 tests en verde (17 nuevos), ruff y mypy limpios, pytest con exit 0
  (ya no hay segfault al salir de la suite).

## Preguntas, IA y actividades (esta sesión)

- `services/escanner.py`: `bold_spans()` usa `pdftohtml -xml` para guardar los
  textos en negrita del PDF con el párrafo que los explica (`topic["bold"]`).
  Los índices se reescanearon: seminario 219 negritas, matemática 110;
  python no tiene negritas (son transcripciones) y usa ideas clave.
- `core/preguntas.py`: las preguntas salen de esos términos en negrita; la
  opción correcta es la explicación del módulo y los distractores son otras
  explicaciones reales. Descartados encabezados, ejercicios, fórmulas rotas y
  palabras sueltas del escáner («Fontname», «Universidad», «Animal»). Si no hay
  negritas, se usan las ideas clave del apunte.
- `ui/pantallas.py`: las opciones son `QRadioButton` (se ve cuál elegiste), la
  sección de preguntas va antes de las actividades, «Verificar con preguntas»
  hace scroll sin reconstruir la pantalla, y corregir ya no borra el resultado.
- `services/ia.py`: Google usa `gemini-3-flash-preview` (el modelo viejo daba
  404) con `thinkingBudget=0`; verificado con la clave real: `probar` → OK y
  una actividad corregida por IA → 10/10 con comentario. Se sacó «curso de
  ingreso a la universidad» de los prompts.
- Actividades interactivas: cada consigna tiene su campo, «Corregir
  actividades y calificar» manda todas a la IA en un hilo, muestra nota por
  actividad y nota final, y sube el dominio. Si la IA falla, corrige con el
  modelo del apunte (`services/material.py`) y lo marca como «apunte».
- 159 tests en verde, ruff y mypy limpios.

## Definiciones del texto, no video/audio (esta sesión)

- **Duplicados fuera**: `~/.educ/materias.json` tenía 38 materias «Historia del arte»
  vacías (no 500). Se borraron todas con backup en
  `~/.educ/backup-20261126-140453/` (incluye `historia_del_arte-state.json`).
  Quedaron seminario, matemática y python. La config ya apuntaba a matemática.
- **Explicación del texto**: `services/material.py` filtra definiciones basura
  (`definiciones_utiles`, `es_definicion_util`): saca ejercicios, enlaces,
  transcripturas, glifos rotos del PDF y frases cortadas. `core/clase.py` junta
  las definiciones limpias de todos los temas del nivel (antes solo las del
  primero) y puntos clave sin objetos `ParaFrag`.
- **`services/ensenanza.py`**: `desde_definiciones(clase)` arma IDEA +
  DEFINICIONES DEL TEXTO + PUNTOS CLAVE solo con lo que dice el apunte.
  `explicar(..., solo_texto=True)` usa esa vía y no llama a la IA; el controlador
  la pide así. Se muestra al abrir la Clase, sin apretar botones.
- **Interfaz**: en la Clase, «1 · APRENDE» (definiciones) va antes que
  «2 · VIDEO (opcional)». El video y la voz siguen disponibles, pero ya no son
  la forma principal de estudiar. `Clase.ruta()` empieza por «Explicación».
- **Causa de los duplicados**: los defaults `ruta=REGISTRO_PATH` se fijaban al
  importar, así que los tests seguían escribiendo en `~/.educ/materias.json`
  aunque parchearan la variable. Ahora los defaults son `None` y `_ruta()`
  resuelve el valor al llamar; hay un test de regresión en `test_materias.py`.
  Verificado: correr la suite no agrega materias.
- 163 tests (162 en verde, 1 salteado), ruff y mypy limpios. Verificado con
  índices reales: la explicación de matemática sale con definiciones leíbles.

## Qué queda

1. **Repaso de seminario y matemática**: ya están, pero no se anota el dominio
   al usarlos (no hay botón de «ya lo hice» que suba `domain`).
2. **Racha**: no se actualiza sola; habría que subirla al estudiar un día nuevo.
3. **Atajos de teclado**: no hay ninguno.
4. **Acceso directo `.desktop`**: Astra PC tenía `~/.local/share/applications`;
   educ no lo tiene todavía.

## Orden sugerido para la próxima sesión

1 (que el repaso sume dominio), 2 (racha), 3 y 4 (acabado).

## Comandos

    cd ~/educ
    PY=/home/daty/.hermes/installs/c36edd409a067d9d/environments/acc7a361ab534f68adb467f3e04b4fce/venv/bin/python3
    $PY -m pytest -q
    $PY -m ruff check .
    $PY -m mypy src
    XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-1 $PY -m educ.main

## Notas

- La pantalla de clase se llama PantallaClase (el modelo también es Clase).
- El escáner no debe volver a «unir columnas» borrando espacios: pegaba el
  texto de los PDF («anónimoy atemporal»).
- Los modelos gratis de OpenRouter van y vienen; para imagen hace falta uno
  con visión (nemotron-3.5-super-vl).
- `educ` corre nativo en Wayland (clase `python3`); en `rules.lua` tiene el tag
  `astra_pc` (flotante, centrada, 1200x760).
- Qt no exporta AT-SPI: para clicar en la app hay que usar coordenadas de
  pantalla con `cua-driver call click '{"x":…,"y":…,"scope":"desktop"}'`.
- `config.cargar(ruta=None)` lee `CONFIG_PATH` si no se pasa ruta; las pruebas
  redirigen con la variable `EDUC_CONFIG`.
