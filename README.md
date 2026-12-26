# Integralia · El tablero del cálculo integral

**Integralia** es un juego de tablero educativo hecho con **Python + Pygame**. Cada
jugador recorre 100 casillas resolviendo integrales, áreas bajo curvas y preguntas
de razonamiento; gana quien llega primero a la meta. El juego guarda cuentas,
contraseñas, estadísticas, logros e historial en una **base de datos documental
local (NoSQL)**, sin servidores ni SQL.

La versión incluida funciona en Linux, Windows y macOS con Python 3.10 o superior.
MATLAB no es necesario para jugar: los valores exactos se calculan con **SymPy** y
las comprobaciones numéricas y el audio con **NumPy**. El repositorio incluye
además un script de referencia en `matlab/integral_reference.m` para quien quiera
contrastar los mismos resultados con Symbolic Math Toolbox.

---

## Características

- **Tablero de 100 casillas** con casillas normales, escaleras, toboganes,
  desafíos, recompensas y meta.
- **1 a 4 jugadores locales**: la cuenta que inicia sesión ocupa el primer
  asiento; se pueden añadir otras cuentas registradas, invitados o una **CPU**.
- **3 vidas por jugador**. Al quedarse sin vidas se activa un **tobogán
  dinámico** de 3 a 6 casillas hacia atrás y se recupera 1 vida; nadie queda
  eliminado.
- **Rachas**: cada acierto suma 1. Al llegar a 3 aciertos consecutivos se genera
  una **escalera dinámica** de 3 a 6 casillas y la racha vuelve a cero.
- **Dificultad progresiva** según la casilla (1–25, 26–50, 51–75, 76–100) y
  preguntas extra difíciles en las casillas de desafío.
- **Cuatro modalidades de pregunta**: selección múltiple, interpretación de
  gráficas/área, razonamiento matemático y cálculo simbólico.
- **Retroalimentación didáctica**: al fallar se muestra la respuesta correcta y
  un procedimiento paso a paso generado junto con la pregunta.
- **Modo contra la computadora**: añade una CPU desde el lobby para jugar partidas
  humanas vs CPU. La computadora lanza el dado, responde y continúa sola con un
  nivel de acierto que se ajusta a la dificultad de la pregunta.
- **Cuentas locales** con contraseñas protegidas con PBKDF2-HMAC-SHA256, avatares
  tipo pieza, estadísticas, logros e historial persistente.
- **Interfaz pulida** con fondo animado, tablero dibujado en tiempo real, dado
  animado, partículas, toasts, barras de progreso y transiciones.
- **Sonido generado proceduralmente** (dado, acierto, fallo, movimiento,
  escalera, tobogán, vida, racha, recompensa, victoria y música ambiental). No
  hacen falta archivos de audio externos.
- **Ventana ajustada a la pantalla**: arranca en modo ventana con un tamaño que
  deja visible la barra de título y la X de cierre (ideal en Windows y portátiles).
  `F11` alterna pantalla completa; el juego mantiene un lienzo lógico de 1280×800
  y convierte los clics para que **LANZAR DADO** y las opciones sigan funcionando.
- **Pruebas automatizadas** de reglas, base de datos, generador de preguntas y
  renderizado de todas las escenas en modo headless.

---

## Capturas

Las capturas se generan con `python3 tools/capture.py` y se guardan en
`docs/screenshots/`.

| Acceso | Lobby |
| --- | --- |
| ![Pantalla de acceso](docs/screenshots/auth_login.png) | ![Lobby](docs/screenshots/lobby.png) |

| Pregunta con gráfica | Retroalimentación |
| --- | --- |
| ![Pregunta](docs/screenshots/game_question.png) | ![Feedback](docs/screenshots/game_feedback.png) |

| Perfil y logros | Resultados |
| --- | --- |
| ![Perfil](docs/screenshots/profile.png) | ![Resultados](docs/screenshots/results.png) |

| Lobby vs CPU | Turno de la CPU |
| --- | --- |
| ![Lobby CPU](docs/screenshots/lobby_cpu.png) | ![CPU](docs/screenshots/game_cpu.png) |

También hay capturas de registro, reglas, ranking, selector de jugadores, partida
en curso y selector de avatar en `docs/screenshots/`.

---

## Requisitos

- Python **3.10+** (probado con Python 3.13.2).
- Las dependencias de `requirements.txt`:
  - `pygame>=2.5.0,<3`
  - `numpy>=1.24,<3`
  - `sympy>=1.11,<2`
- No se necesita MATLAB, servidor web ni base de datos externa.

En Debian/Ubuntu puede que necesites las bibliotecas de sistema de Pygame y las
fuentes incluidas ya vienen en el repositorio. Para audio en Linux se recomienda
tener instalado SDL2 (normalmente lo instala la rueda de Pygame).

---

## Instalación y ejecución

```bash
# 1. Entra al proyecto
cd integralia

# 2. Crea un entorno virtual (recomendado)
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 3. Instala dependencias
pip install -r requirements.txt

# 4. Juega
python3 main.py
# o
./run.sh
```

Opciones de línea de comandos:

```bash
python3 main.py --db /ruta/a/mi_base.json   # usa otra base documental
python3 main.py --reset-audio               # regenera los WAV de audio
python3 main.py --version                   # muestra la versión
```

La primera ejecución crea:

- `data/integralia_db.json`: cuenta, estadísticas, logros e historial.
- `data/settings.json`: preferencias de sonido y música.
- `assets/audio/*.wav`: si faltan, se sintetizan automáticamente con NumPy.

### Ventana, escalado y pantalla completa

- La escena se dibuja siempre en un lienzo lógico de **1280×800**.
- Al iniciar se calcula un tamaño de ventana que cabe en el escritorio (con
  margen para la barra de título y la barra de tareas de Windows), así que la
  **X de cierre siempre queda visible**. La ventana es redimensionable.
- La interfaz se escala al tamaño real de la ventana y las coordenadas del ratón
  se convierten al lienzo lógico: los botones **LANZAR DADO**, **Responder** y
  **Continuar** responden al clic aunque la ventana no esté a 1280×800.
- `F11` alterna pantalla completa y vuelve al modo ventana; `F9` activa/silencia
  efectos; `F10` activa/silencia música.

---

## Controles

| Acción | Tecla / ratón |
| --- | --- |
| Lanzar el dado | `Espacio`, `Enter` o clic en **LANZAR DADO** |
| Responder | `1`, `2`, `3`, `4` o clic en una opción |
| Continuar tras la explicación | `Enter`, `Espacio` o clic en **CONTINUAR** |
| Pausa / reanudar | `Esc` (en partida) · `P` para reanudar |
| Sonido / música | `F9` / `F10` |
| Pantalla completa | `F11` |
| Volver / cerrar overlay | `Esc` |
| Revancha en resultados | `Enter` o `R` |

---

## Reglas del juego

### Objetivo

Todos los jugadores comienzan en la casilla **1**. En cada turno se lanza un dado
de 6 caras, la ficha avanza y se resuelve una pregunta según la casilla alcanzada.
El primero en llegar a la casilla **100** gana.

> El avance del dado nunca supera la casilla 100. Si el dado llega exactamente o
> supera la meta, el jugador gana.

### Tipos de casilla

| Casilla | Acierto | Fallo |
| --- | --- | --- |
| **Normal** | Conservas la posición y sumas racha. | Pierdes 1 vida y permaneces. |
| **Escalera** | Subes al destino indicado y sumas racha. | Pierdes 1 vida y la escalera queda bloqueada. |
| **Tobogán** | Tirada extra. | Pierdes 1 vida y desciendes al destino. |
| **Desafío** | Avanzas 3 casillas (y sumas racha). | Pierdes 1 vida y el turno. |
| **Recompensa** | Tirada extra. | Pierdes 1 vida. |
| **Meta (100)** | Ganas la partida. | — |

Todas las respuestas incorrectas cuestan una vida; además, el tipo de casilla
aplica su propio efecto de movimiento o de turno. Las escaleras y toboganes fijos
están dibujados en el tablero:

- **Escaleras:** `4→16, 12→29, 22→41, 33→52, 45→64, 58→77, 69→86, 83→96`
- **Toboganes:** `19→8, 31→18, 43→27, 55→39, 67→53, 79→62, 88→71, 93→82, 98→89`
- **Desafíos:** `7, 15, 26, 36, 48, 59, 70, 81, 91, 97`
- **Recompensas:** `5, 11, 24, 30, 40, 51, 63, 74, 85, 94`

### Vidas y tobogán dinámico

- Se empieza con **3 vidas** (máximo visual 5, aunque las reglas solo otorgan 3
  al inicio).
- Al llegar a **0 vidas**, el jugador retrocede de **3 a 6 casillas** desde su
  posición actual (o desde el destino del tobogán, si acaba de caer en uno) y
  recupera **1 vida**. La partida continúa: no hay eliminación.
- El retroceso dinámico nunca empuja al jugador hacia adelante.

### Rachas y escalera dinámica

- Cada respuesta correcta suma **+1** a la racha.
- Con **3 aciertos consecutivos** se genera una escalera dinámica de **+3 a +6**
  casillas y la racha se reinicia.
- Una respuesta incorrecta reinicia la racha a 0.
- La escalera dinámica solo se genera si el jugador aún no está en la meta.

### Turnos y tiradas extra

- El turno pasa al siguiente jugador tras resolver la casilla.
- Si la casilla concede **tirada extra**, el mismo jugador vuelve a lanzar el dado
  antes de ceder el turno.
- En partidas de un solo jugador, el turno vuelve siempre al mismo jugador.

### Dificultad

| Posición en el tablero | Dificultad base |
| --- | --- |
| 1–25 | 1 |
| 26–50 | 2 |
| 51–75 | 3 |
| 76–100 | 4 |

Las casillas de **desafío** suman +1 a la dificultad (máximo 4) y suelen incluir
preguntas de razonamiento o de varios pasos.

---

## Tipos de pregunta

El generador `integralia/questions.py` produce preguntas con **cuatro opciones**,
una sola correcta, tema, dificultad y una explicación procedural. Los valores
exactos se calculan con `sympy` y `fractions.Fraction`; los distractores provienen
de errores típicos (signo, límite superior olvidado, coeficiente mal dividido,
etc.).

| Modalidad | Qué evalúa | Ejemplo |
| --- | --- | --- |
| **Selección múltiple** | Cálculo directo de integrales definidas e indefinidas. | `∫₀⁴ 8x³ dx` |
| **Interpretación gráfica** | Área bajo una curva o entre dos curvas a partir de una gráfica dibujada por el juego. | Área entre `x²` y una recta. |
| **Razonamiento matemático** | Conceptos, teorema fundamental, acumulación, valor promedio, sumas de Riemann e integrales impropias. | `F(x)=∫₀ˣ(t²+2)dt`, ¿cuánto vale `F(3)`? |
| **Cálculo simbólico** | Antiderivadas, sustitución, partes, exponenciales, logaritmos e impropias. | `∫x·eˣ dx` |

Temas incluidos por dificultad:

- **Nivel 1:** regla de la potencia, integrales indefinidas y constantes.
- **Nivel 2:** polinomios definidos, trigonométricas, sustitución lineal,
  exponenciales indefinidas.
- **Nivel 3:** sustitución, `1/x`, exponencial definida, potencias.
- **Nivel 4:** integración por partes (exponencial, trigonométrica, logarítmica),
  integral definida por partes, integrales impropias y antiderivadas simbólicas
  con condición inicial.

### Ejercicios incorporados del material del curso

Se adaptaron **16 de los 24 ejercicios** del taller
`Taller 1 - Sumas de Riemann Antiderivadas e Integrales Directas.pdf` (carpeta
`/home/kali/Escritorio/calculo integral/`), es decir el **67 %**, por encima del
30 % solicitado. Todos aparecen en el juego con el prefijo **Taller CUN** en el
tema y conservan el procedimiento paso a paso:

- Sumas de Riemann con puntos derechos y puntos medios; límite de la suma como
  integral exacta y aproximación gráfica sobre `x² + k`.
- Antiderivadas particulares con condición inicial y aplicación al movimiento
  (de `a(t)` a `v(t)`).
- Integrales directas de polinomios, potencias racionales y productos/suma previa
  simplificación algebraica.
- Cancelación algebraic compatible (`(x²−k²)/(x−k)`), identidades
  trigonométricas, mezclas trigonométricas, exponenciales y logaritmos.
- Comprobación simbólica estilo MATLAB con `F'(x)` y `F(1)` para hallar `F(x)`.

`1.pdf` y `2.pdf` son documentos escaneados sin capa de texto; no se pudieron
incorporar sus ejercicios sin OCR, pero el taller cubre el porcentaje pedido.

Las preguntas gráficas dibujan ejes, curvas, región sombreada y etiquetas con
`integralia/plotting.py`. La respuesta incorrecta siempre muestra:

1. La opción elegida.
2. La opción correcta.
3. El procedimiento completo en el panel **PROCEDIMIENTO**.

---

## Cuentas, avatares e historial

- Registro e inicio de sesión locales con usuario de 3 a 16 caracteres
  (`A-Z`, `a-z`, `0-9`, `_`) y contraseña de 6 a 72 caracteres.
- Seis avatares tipo pieza: **Nova, Prisma, Lumen, Pulso, Órbita y Cometa**.
- El perfil muestra nivel, estadísticas de por vida, actividad reciente, logros e
  historial de partidas.
- Los logros se evalúan y desbloquean automáticamente al responder y al terminar
  partidas. Hay **12 logros** en `integralia/achievements.py`.
- La cuenta que inicia sesión es el jugador 1. En el lobby se pueden añadir hasta
  tres cuentas registradas más o invitados sin cuenta.
- Los invitados y las CPUs participan y aparecen en los resultados, pero no
  guardan historial.
- En el lobby, pulsa **`C`** o el botón **AÑADIR CPU** para sumar una computadora
  (nivel normal). Durante su turno, la CPU lanza el dado, responde y avanza sola.

---

## Arquitectura del proyecto

```text
integralia/
├── main.py                     # Entrada CLI
├── run.sh                      # Atajo de ejecución
├── requirements.txt
├── README.md
├── LICENSE
├── assets/
│   ├── fonts/                  # Lato + DejaVu (incluidas)
│   └── audio/                  # WAV generados al arrancar
├── data/                       # Base documental y preferencias (en tiempo de ejecución)
├── docs/screenshots/           # Capturas de documentación
├── matlab/integral_reference.m # Referencia simbólica para MATLAB
├── tools/capture.py            # Genera las capturas headless
├── tools/e2e_sim.py            # Simulación completa de partidas y casillas
├── integralia/
│   ├── app.py                  # Ciclo principal, escenas, atajos y transiciones
│   ├── config.py               # Ventana, paleta, rutas, reglas y dificultad
│   ├── assets.py               # Fuentes, avatares vectoriales y fondos
│   ├── audio.py                # Síntesis NumPy de efectos y música
│   ├── database.py             # DocumentDB NoSQL + SettingsStore
│   ├── game.py                 # GameSession, turnos, vidas, rachas y movimientos
│   ├── board.py                # 100 casillas y renderizado del tablero
│   ├── questions.py            # Generador de preguntas y respuestas exactas
│   ├── plotting.py             # Gráficas de área bajo/entre curvas
│   ├── achievements.py         # Definición y sincronización de logros
│   ├── ui.py                   # Botones, inputs, partículas, toasts, dados
│   ├── utils.py                # Dibujo, formato, matemáticas y helpers
│   └── scenes/
│       ├── base.py             # Interfaz de escena
│       ├── auth.py             # Login y registro
│       ├── lobby.py            # Mesas, reglas, ranking y selector
│       ├── game_scene.py       # Máquina de estados de la partida
│       ├── profile.py          # Perfil, logros e historial
│       └── results.py          # Podio, clasificación y revancha
└── tests/
    ├── test_database.py
    ├── test_game.py
    ├── test_questions.py
    └── test_smoke.py
```

### Flujo de una partida

```text
ROLL → DICE → ADVANCE → QUESTION → FEEDBACK → RESOLVE → HANDOFF → ROLL
                                             ↘ WON → ResultsScene
```

`GameSession.resolve_answer()` aplica el estado final y devuelve una lista
ordenada de `MoveAction` (escalera, tobogán, desafío, racha o tobogán dinámico).
La escena anima cada movimiento por separado con `display_positions`, de modo que
la lógica y la animación permanecen desacopladas y comprobables.

---

## Base de datos NoSQL

`integralia/database.py` implementa `DocumentDB`, un almacén de documentos JSON con
escritura atómica. No usa SQLite ni ningún motor relacional.

### Estructura del documento

```json
{
  "format": "integralia-nosql",
  "version": 1,
  "created_at": "2026-01-01T12:00:00+00:00",
  "users": {
    "sofia": {
      "username": "sofia",
      "display_name": "Sofía",
      "avatar": "nova",
      "password": {
        "algo": "pbkdf2_sha256",
        "salt": "…hex…",
        "hash": "…hex…",
        "iterations": 260000
      },
      "created_at": "2026-01-01T12:00:00+00:00",
      "last_login": "2026-01-02T18:30:00+00:00",
      "stats": {
        "games": 12, "wins": 7, "best_position": 100,
        "correct": 86, "wrong": 21, "questions": 107,
        "best_streak": 6, "ladders": 14, "slides": 9,
        "play_seconds": 4210
      },
      "last_run": {"position": 100, "lives": 2, "streak": 0, "updated_at": "…"},
      "history": [
        {
          "date": "2026-01-02T18:00:00+00:00",
          "mode": "local", "players": 2, "rank": 1,
          "position": 100, "correct": 13, "wrong": 2,
          "duration": 412, "result": "win"
        }
      ],
      "achievements": ["first_question", "streak_3", "wins_1"]
    }
  }
}
```

### Garantías de implementación

- **Escritura atómica:** se escribe en un archivo temporal, se hace `fsync` y se
  reemplaza con `os.replace`.
- **Bloqueo:** un `threading.RLock` serializa las mutaciones.
- **Recuperación:** si el JSON está dañado, se guarda una copia
  `.corrupt.json` y se arranca con una base limpia.
- **Contraseñas:** PBKDF2-HMAC-SHA256, sal aleatoria de 16 bytes y 260 000
  iteraciones; la comparación usa `hmac.compare_digest`.
- **Historial acotado:** se conservan las 24 partidas más recientes por cuenta.
- **Migración tolerante:** al leer usuarios se rellenan estadísticas y campos
  faltantes con valores por defecto.

---

## Gráficos y sonido

- **Fuentes incluidas:** Lato (Regular, Medium, Semibold, Bold, Black, Italic) y
  DejaVu Sans para símbolos matemáticos. Si una fuente no está disponible, Pygame
  usa una alternativa del sistema.
- **Avatares vectoriales:** se dibujan con formas geométricas y brillos, sin
  imágenes externas.
- **Fondo animado:** partículas y gradientes generados en tiempo de ejecución.
- **Audio procedural:** `integralia/audio.py` sintetiza los WAV con NumPy y los
  guarda en `assets/audio/`. Si borras la carpeta, se regeneran al iniciar.
  `--reset-audio` fuerza la regeneración.
- **Rendimiento:** el tablero estático se dibuja una sola vez en una superficie y
  se reutiliza; las capas dinámicas (fichas, brillos, caminos) se dibujan encima.

---

## Pruebas

El proyecto usa `unittest` de la biblioteca estándar, así que no necesitas
`pytest`. Las escenas se prueban con los drivers dummy de SDL:

```bash
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy \
python3 -m unittest discover -s tests -v
```

Cobertura actual (**25 pruebas**):

- `test_database.py`: registro, autenticación, duplicados, persistencia,
  avatares, ranking, respuestas e historial.
- `test_game.py`: casillas normales, escaleras, toboganes, desafíos,
  recompensas, rachas dinámicas, tobogán dinámico sin avance, victoria y CPU.
- `test_questions.py`: estructura de preguntas, modalidades, desafíos y las
  16 plantillas adaptadas del Taller CUN.
- `test_smoke.py`: renderizado headless de acceso, lobby, perfil, partida,
  modal de pregunta, feedback, pausa, victoria, resultados, turno automático CPU
  y conversión de clics con ventana escalada.

También se puede ejecutar una simulación end-to-end que juega partidas completas
de 1 a 4 jugadores y fuerza todas las casillas especiales:

```bash
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python3 tools/e2e_sim.py
```

Las capturas de documentación se regeneran con:

```bash
SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy python3 tools/capture.py
```

---

## Referencia MATLAB

MATLAB no está disponible en el entorno de desarrollo, por lo que el juego usa
**SymPy** para calcular integrales exactas y **NumPy** para gráficas, audio y
operaciones numéricas. Para quien sí tenga MATLAB, se incluye:

```text
matlab/integral_reference.m
```

El script requiere **Symbolic Math Toolbox** y reproduce las plantillas del juego:

- regla de la potencia y polinomios definidos,
- integrales trigonométricas y exponenciales,
- sustitución lineal,
- integración por partes,
- integrales impropias,
- área entre `x²` y una recta,
- sumas de Riemann,
- comprobación numérica con `integral()`.

Ejecútalo desde MATLAB con:

```matlab
cd integralia/matlab
integral_reference
```

Cada bloque imprime la expresión, la primitiva, el valor definido y una
verificación con tolerancia. Los resultados deben coincidir con los que genera
`integralia/questions.py`.

---

## Solución de problemas

| Problema | Solución |
| --- | --- |
| `ModuleNotFoundError: pygame` | Activa el entorno virtual y ejecuta `pip install -r requirements.txt`. |
| No se oye nada | Revisa `F9`/`F10`; en Linux verifica que SDL2 tenga salida de audio. También puedes ejecutar `python3 main.py --reset-audio`. |
| En Windows no se ve la X para cerrar | Arranca en modo ventana ajustado al escritorio; pulsa `F11` para salir de pantalla completa. |
| Los botones **LANZAR DADO / Responder** no responden al clic | Actualiza a esta versión: los clics se convierten al lienzo lógico aunque la ventana esté escalada o redimensionada. |
| Quiero empezar de cero | Cierra el juego y borra `data/integralia_db.json` (se creará de nuevo). |
| El archivo JSON se corrompió | El juego crea `integralia_db.corrupt.json` y arranca limpio; puedes restaurarlo manualmente si lo necesitas. |
| Las fuentes se ven distintas | Comprueba que `assets/fonts/` esté completo; si falta una, Pygame usa una fuente del sistema. |
| Error al importar `sympy` | Instala la versión de `requirements.txt`; el generador usa `sympy` para valores exactos. |

---

## Créditos

- Diseño, código y contenido matemático: proyecto **Integralia**.
- Fuentes: **Lato** (SIL Open Font License) y **DejaVu Sans** (licencia DejaVu).
- Motor gráfico y de audio: **Pygame**, **NumPy** y **SymPy**.
- Inspiración de juego de tablero: escaleras y toboganes, con una capa de cálculo
  integral y progresión por dificultad.

Este proyecto se distribuye con fines educativos bajo la licencia MIT incluida en
`LICENSE`.
