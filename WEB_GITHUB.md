# Publicar Integralia en GitHub y jugar con un solo enlace

La forma más sencilla es **GitHub Pages + Pyodide**: el juego corre dentro del navegador (Python + Pygame + SymPy compilados a WebAssembly). Quien reciba el enlace **no instala nada**: abre la URL y juega.

## Atajo (ya con tu usuario configurado)

Dentro de la carpeta `integralia/` dejé dos scripts listos con el usuario
`carlosprada422-creador` y el repo `integralia`:

- **Windows:** haz doble clic en `SUBIR_A_GITHUB.bat`
- **Linux / macOS:** `bash subir_a_github.sh`

Primero crea el repositorio `integralia` **Public** sin README en
<https://github.com/new>; después ejecuta el script. Si GitHub pide contraseña,
usa un **Personal Access Token** (no tu contraseña normal). Luego sigue el Paso 3.

---

## Paso 1 · Preparar la carpeta web

En tu máquina, dentro de la carpeta del proyecto (`integralia/`), ejecuta:

```bash
python3 tools/build_web.py
```

Esto genera `web/integralia_web.zip` con todo el juego (código, fuentes, audio, documentos). Ya está generado en el paquete que recibiste, así que este paso solo hace falta si modificas el juego.

Comprueba que `web/` contiene:

```text
web/
├── index.html
├── web_main.py
└── integralia_web.zip
```

## Paso 2 · Subir el proyecto a GitHub

1. Crea una cuenta en <https://github.com> si no tienes.
2. Crea un repositorio nuevo (**New repository**), por ejemplo `integralia`.
   - Déjalo **Public** para que el enlace funcione sin login.
   - No marques "Add a README file" (ya tenemos uno).
3. Abre una terminal en la carpeta `integralia/` y ejecuta:

```bash
git init
git add .
git commit -m "Integralia: juego ABJ de calculo integral + version web"
git branch -M main
git remote add origin https://github.com/TU_USUARIO/integralia.git
git push -u origin main
```

> Sustituye `TU_USUARIO` por tu nombre de usuario de GitHub. Si GitHub te pide autenticación, usa un **Personal Access Token** en vez de tu contraseña, o instala GitHub Desktop y sube la carpeta arrastrándola.

## Paso 3 · Activar GitHub Pages

1. En tu repositorio de GitHub ve a **Settings** → **Pages**.
2. En **Build and deployment**:
   - **Source:** `Deploy from a branch`
   - **Branch:** `main`
   - **Folder:** `/web`  ← importante, elige `/web` (no `/ (root)`)
3. Pulsa **Save**. Espera 1–2 minutos y recarga.

Verás la URL publicada, por ejemplo:

```text
https://TU_USUARIO.github.io/integralia/
```

**Ese es el enlace que compartes.** Al abrirlo: carga Python en el navegador → aparece el botón **JUGAR** → haz clic y juegas.

## Paso 4 · Compartir y jugar

- Envía `https://TU_USUARIO.github.io/integralia/` a tus compañeros o al docente.
- Se juega con **ratón y teclado** en el navegador, igual que en escritorio (1–4 jugadores locales + opción **AÑADIR CPU**).
- Las cuentas, contraseñas, historial y ajustes se guardan en el **localStorage del navegador** de cada equipo; no se borran al recargar.
- La primera carga descarga Pyodide (~30 MB) desde el CDN; las siguientes usan caché.

## Si actualizas el juego

1. Edita el código y vuelve a generar el ZIP web:

```bash
python3 tools/build_web.py
```

2. Vuelve a subir:

```bash
git add .
git commit -m "Actualizar Integralia"
git push
```

GitHub Pages se actualiza solo en 1–2 minutos.

## Solución de problemas

| Síntoma | Causa / solución |
| --- | --- |
| "No se encontró integralia_web.zip" | Falta el archivo en `web/`. Ejecuta `python3 tools/build_web.py` y haz `git add web/integralia_web.zip && git push`. |
| Se queda en "Cargando Python…" | Sin internet o bloqueo del CDN `cdn.jsdelivr.net`. Comprueba la conexión o la consola (F12). |
| No se ve el tablero tras JUGAR | Haz clic dentro del recuadro del juego y recarga; revisa la consola del navegador (F12). |
| No suena el audio | Los navegadores exigen un clic antes de reproducir sonido; haz clic en **JUGAR** y luego en el juego. |
| La URL da 404 | En Settings → Pages asegúrate de elegir rama `main` y carpeta `/web`, y espera 1–2 minutos. |

## Alternativa: enlace con descarga de `.exe` (Windows, sin internet)

Si además quieres un archivo ejecutable para Windows, puedes generarlo con PyInstaller y adjuntarlo a un **Release** de GitHub; el enlace del Release permite descargar el `.exe` y jugar sin Python:

```bash
pip install pyinstaller
pyinstaller --noconfirm --onefile --windowed --add-data "assets;assets" main.py
```

Luego en GitHub: **Releases → Draft a new release → Attach binaries** y sube `dist/main.exe`.

> La opción recomendada para la entrega del ACA es **GitHub Pages**, porque basta un enlace y funciona en cualquier navegador.
