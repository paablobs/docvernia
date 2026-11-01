# Progreso de Docvernia

- Última tarea completada: 00.2
- Tarea en curso: ninguna; sesión detenida tras cerrar 00.2
- Próxima tarea: 00.3, pendiente de autorización; no iniciada
- Estado: preflight completado; uv instalado y bloqueo resuelto
- Último commit: commit que contiene este registro, asunto `chore: complete task 00.2 with user-local uv`; consultar `git log -1 --oneline`. Si hubo una interrupción antes del commit, inspeccionar el estado real antes de asumir que existe.

## Estado para retomar

Reanudación 2026-11-01 UTC: el usuario autorizó instalar uv para finalizar exclusivamente 00.2. Intención guardada antes de instalar: usar uv 0.13.6 en ámbito del usuario, sin cambiar perfiles de shell ni configuración global; verificar ruta y versión, reconciliar el preflight y actualizar el cierre. El PATH actual ya incluye `/home/pablo/.local/bin`. Inspección inicial: commit `7b550f1`, árbol limpio, sin remotos; uv y uvx estaban ausentes antes de instalar. No iniciar 00.3.

00.1 se verificó al inicio: commit `05602af`, tres archivos de continuidad guardados, árbol limpio, sin diffs preparados ni sin preparar y sin remotos. No se rehízo esa tarea.

Inicio de 00.2 registrado en disco el 2026-11-01 UTC antes del preflight: comprobar herramientas, servidor y modelos sin generar contenido ni descargarlos; consultar documentación oficial, elegir versiones y documentar resultados y faltantes. Solo se autorizó 00.2.

Hecho: inspección local, consultas de metadatos de Ollama, documentación oficial y registros PyPI/npm; selección exacta y comprobación de restricciones declaradas. Tras la autorización adicional se instaló uv 0.13.6 en `/home/pablo/.local/bin` y se verificaron sus comandos y el Python existente (sección 8). El bloqueo quedó resuelto y 00.2 marcada. Archivos modificados: este registro y el cierre de 00.2 en `DOCVERNIA_CODEX_PLAN.md`. `AGENTS.md` no necesitó cambios. No se crearon backend, frontend, entornos, manifests, lockfiles ni índices.

Para retomar: leer los tres archivos de continuidad e inspeccionar Git. El siguiente ID es 00.3, pero requiere autorización del usuario. No quedan bloqueos de herramientas conocidos para el preflight; la instalación y ejecución del stack de aplicación siguen sin probarse y corresponden a las siguientes tareas.

## Verificaciones

Fecha de las comprobaciones: **2026-11-01 UTC**. Los comandos de diagnóstico terminaron con éxito salvo las ausencias y errores señalados explícitamente.

### 1. Estado previo y entorno

- `git status --short --branch`: `## master`, sin cambios.
- `git diff` y `git diff --cached`: vacíos.
- `git log -1 --oneline`: `05602af chore: complete task 00.1 workspace and continuity`.
- `git remote -v`: sin salida.
- `uname -srmo`: Linux 5.15.153.1-microsoft-standard-WSL2, x86_64 GNU/Linux.
- Lectura de `/etc/os-release`: Ubuntu 24.04.4 LTS (Noble Numbat).

### 2. Herramientas realmente disponibles

Se ejecutó `command -v` para cada herramienta y su `--version` con timeout de 15 segundos.

| Herramienta | Ruta / resultado real | Estado |
| --- | --- | --- |
| Python | `/usr/bin/python3`, 3.12.3 | PASS; coincide con Python 3.12 del plan |
| Python explícito | `/usr/bin/python3.12`, 3.12.3 | PASS |
| uv | `/home/pablo/.local/bin/uv`, 0.13.6 (x86_64-unknown-linux-gnu) | PASS tras instalación autorizada; sección 8 |
| Node | `/home/pablo/.nvm/versions/node/v24.11.1/bin/node`, v24.11.1 | PASS |
| npm | `/home/pablo/.nvm/versions/node/v24.11.1/bin/npm`, 11.6.2 | PASS |
| Ollama CLI | `/usr/local/bin/ollama`, 0.40.13 | PASS |
| Git | `/usr/bin/git`, 2.43.0 | PASS |
| curl | `/usr/bin/curl`, 8.5.0; paquete 8.5.0-2ubuntu10.16 | PASS |

Diagnóstico histórico previo a la instalación: uv estaba ausente en PATH y en `/home/pablo/.local/bin/uv`, `/home/pablo/.cargo/bin/uv`, `/usr/local/bin/uv`, `/usr/bin/uv` y `/snap/bin/uv`, comprobados con `Path.exists()`. Bloqueo resuelto según sección 8; no se afirma haber inspeccionado todos los discos.

`find /home/pablo/.nvm/versions/node -maxdepth 3 -type f -name node` encontró instalaciones v24.11.1, v22.16.0, v22.14.0 y v20.17.0. Se usó la activa v24.11.1, sin activar ni instalar otras. v20.17.0 no satisface el mínimo de Vite seleccionado. `sqlite3.sqlite_version` desde Python: 3.45.1.

### 3. Ollama y modelos locales

Comandos ejecutados: `ollama list` (timeout 20 s), `ollama ps` (15 s), y peticiones HTTP con `urllib.request` (15 s) a `http://127.0.0.1:11434`:

- `GET /api/version`: HTTP 200, servidor **0.40.13**, coincide con CLI.
- `GET /api/tags`: HTTP 200, ambos modelos presentes.
- `POST /api/show` con `{"model":"qwen3:4b"}` y con `{"model":"embeddinggemma:latest"}`: HTTP 200 en ambos; capacidades y metadatos accesibles sin generar ni cargar modelos.
- `ollama list`: exit 0, `qwen3:4b` (ID `359d7dd4bcda`, 2.5 GB) y `embeddinggemma:latest` (ID `85462619ee72`, 621 MB).
- `ollama ps`: exit 0, tabla vacía; ningún modelo residente en ese momento. Esto no es un fallo ni demuestra uso de GPU.

| Modelo | Digest completo local | Metadatos observados |
| --- | --- | --- |
| `qwen3:4b` | `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7` | 2 497 293 931 bytes; Q4_K_M; 4.0B; capacidades completion, tools, thinking; contexto máximo declarado 262144 |
| `embeddinggemma:latest` | `85462619ee721b466c5927d109d4cb765861907d5417b9109caebc4e614679f1` | 621 875 917 bytes; BF16; 307.58M; capacidad embedding; contexto declarado 2048; embedding_length declarado 768 |

El alias `embeddinggemma` puede usarse como `embeddinggemma:latest`, conservando el digest en futuros manifests. **768 es metadato, no dimensión medida de un vector**: no fijarla como validada antes de la prueba real de 02.3. El contexto máximo declarado de Qwen no altera el presupuesto del proyecto: mantener 4096 y salida máxima 512 al implementarlo. No se cambió la configuración de Ollama.

### 4. Versiones elegidas para la futura instalación

**Selección documental exacta, no paquetes instalados en Docvernia.** Las versiones siguientes existen en los registros consultados. No confundir compatibilidad declarada con resolución transitiva, importaciones o funcionamiento real. Se fijarán en manifests/lockfiles cuando se autorice 00.3; no se generaron ahora.

Python objetivo: **3.12**, usando el **3.12.3** ya disponible. Node/npm objetivo: los locales **24.11.1 / 11.6.2**. uv seleccionado e instalado para desbloquear: **0.13.6**.

| Paquete Python | Versión elegida | Requires-Python observado |
| --- | --- | --- |
| fastapi | 0.162.0 | >=3.10 |
| pydantic | 2.14.2 | >=3.10 |
| pydantic-settings | 2.16.2 | >=3.11 |
| httpx | 0.28.1 | >=3.8 |
| uvicorn | 0.54.0 | >=3.10 |
| llama-index-core | 0.14.25 | >=3.10,<4.0 |
| llama-index-llms-ollama | 0.11.0 | >=3.10,<4.0 |
| llama-index-embeddings-ollama | 0.10.0 | >=3.10,<4.0 |
| llama-index-vector-stores-chroma | 0.6.0 | >=3.10,<4.0 |
| chromadb | 1.5.9 | >=3.9 |
| mcp | 2.3.0 | >=3.10 en PyPI; documentación pide >=3.11 |
| ollama (cliente Python, no servidor) | 0.6.3 | >=3.8 |
| pytest | 9.2.0 | >=3.10 |
| ruff | 0.17.3 | >=3.7 |

No se instala el metapaquete `llama-index`, que incluye integraciones OpenAI: solo core y las tres integraciones usadas. El SDK MCP elegido es **v2**; no copiar ejemplos de FastMCP v1. Su dependencia `httpx2` no sustituye el `httpx` propio del backend y del cliente Ollama; ambos nombres de distribución son distintos.

| Paquete frontend / desarrollo | Versión elegida |
| --- | --- |
| vite | 8.3.5 |
| @vitejs/plugin-react | 6.1.2 |
| react / react-dom | 19.3.1 / 19.3.1 |
| typescript | **6.0.3** |
| eslint | 10.14.0 |
| typescript-eslint | 8.72.1 |
| @types/react / @types/react-dom | 19.3.0 / 19.3.0 |

La selección evita asumir que todos los `latest` funcionan juntos: TypeScript `latest` era **7.0.2**, incompatible con el peer de typescript-eslint `>=4.8.4 <6.1.0`. Se eligió **6.0.3**, la mayor versión estable consultada bajo 6.1.0. No añadir automáticamente peers opcionales del plugin React ni React Compiler.

### 5. Compatibilidad declarada comprobada (sin instalar dependencias de aplicación)

Se consultaron mediante HTTPS/JSON los registros de los publicadores:

- PyPI: `https://pypi.org/pypi/<paquete>/json` para descubrir versiones y `https://pypi.org/pypi/<paquete>/<versión>/json` para verificar cada versión elegida. Script efímero Python, `urllib.request`, timeout 25 s; `packaging.requirements.Requirement` y `packaging.specifiers.SpecifierSet` ya disponibles para evaluar marcadores y rangos.
- Resultado Python: **15 paquetes** (14 de la tabla y uv), Python **3.12.3** aceptado en todos; versiones no retiradas completamente; **18 restricciones entre paquetes seleccionados, 0 conflictos**.
- LLM Ollama exige core `>=0.14.5,<0.15`; embeddings y Chroma exigen core `>=0.13.0,<0.15`. Core **0.14.25** satisface los tres. La integración Chroma exige `chromadb>=0.5.17`; **1.5.9** lo satisface. Pydantic **2.14.2** satisface los mínimos de FastAPI, Settings, LlamaIndex, Ollama y MCP, incluido MCP `>=2.12.0`. HTTPX **0.28.1** satisface Ollama y Chroma.
- npm: `https://registry.npmjs.org/<paquete>/latest` y `https://registry.npmjs.org/<paquete>/<versión>`, escapando `/` en paquetes con scope. Script efímero Node con `fetch`, timeout 25 s, y `semver` ya incluido en la instalación de npm.
- Resultado Node: **10 paquetes** (las distribuciones de la tabla y npm), Node **24.11.1** aceptado por todos los `engines.node` declarados; **5 peers entre seleccionados, 0 conflictos**. Los peers que no están en esta selección no constituyen una resolución completa.
- Vite y plugin React requieren Node `^20.19.0 || >=22.12.0`; plugin React admite Vite `^8.0.0`. ESLint exige `^20.19.0 || ^22.13.0 || >=24`. npm 11.6.2 exige `^20.17.0 || >=22.9.0`. Node activo satisface todos.

**No ejecutadas:** instalación de paquetes de aplicación, solver transitivo de uv/npm, generación de lockfiles, importaciones del backend, build/lint/typecheck de frontend, generación de texto, embeddings reales, prueba de GPU, transporte MCP y pruebas de aplicación. No pertenecen a este preflight o requieren etapas aún no implementadas. No afirmar que el stack está validado en ejecución.

### 6. Fuentes oficiales consultadas

Consultadas el 2026-11-01; las versiones exactas proceden de los JSON de PyPI/npm indicados arriba, no de ejemplos antiguos.

- Vite: https://vite.dev/guide/ — mínimos de Node y plantilla React/TypeScript; no se ejecutó el scaffolding.
- uv: https://docs.astral.sh/uv/getting-started/installation/ y https://docs.astral.sh/uv/reference/installer/ — instalador versionado y opciones para no modificar perfiles de shell. https://docs.astral.sh/uv/guides/install-python/ — Python existente/gestionado; no se descargó otro Python.
- FastAPI: https://fastapi.tiangolo.com/deployment/versions/ — fijar versión y probar actualizaciones; dejar Starlette al resolvedor.
- Settings: https://docs.pydantic.dev/latest/concepts/pydantic_settings/ — BaseSettings procede de pydantic-settings.
- HTTPX: https://www.python-httpx.org/ — cliente síncrono/asíncrono y timeouts.
- LlamaIndex: https://developers.llamaindex.ai/python/framework/getting_started/installation/ — instalación modular; el bundle incluye OpenAI por defecto, por lo que no se elige.
- MCP: https://py.sdk.modelcontextprotocol.io/ y https://py.sdk.modelcontextprotocol.io/get-started/installation/ — v2 estable, Python >=3.11 según docs; stdio y salidas estructuradas disponibles. Python 3.12 cumple tanto docs como metadatos.
- Chroma: https://docs.trychroma.com/docs/run-chroma/clients.md — PersistentClient local, sin servidor ni cuenta. https://docs.trychroma.com/docs/overview/oss.md — desde 1.5.4 no recopila telemetría de producto; no habilitar exportadores de observabilidad externos.
- Ollama: https://docs.ollama.com/capabilities/embeddings — `/api/embed`, no ejecutado aquí. https://ollama.com/library/embeddinggemma — mínimo Ollama 0.11.10; el servidor 0.40.13 lo supera. https://ollama.com/library/qwen3 — familia/modelo.
- API Ollama: https://docs.ollama.com/api-reference/get-version.md y https://docs.ollama.com/api-reference/show-model-details.md — endpoints de diagnóstico utilizados. Ubicaciones actuales descubiertas en https://docs.ollama.com/llms.txt.

Incidencias de documentación: `/api/version` y `/api/show` como páginas web en docs.ollama.com devolvieron HTTP 404; se usaron las páginas api-reference correctas del índice oficial. La ruta web Chroma `/docs/run-chroma/persistent-client` devolvió 404; se sustituyó por `clients.md` del índice oficial. Son URLs de documentación, no fallos de la API local, que devolvió 200.

### 7. Verificación histórica del diagnóstico guardado en `7b550f1`

- `git diff --check`: sin errores.
- Comparación automática del plan con `git show HEAD:DOCVERNIA_CODEX_PLAN.md`: el único cambio es la nota de diagnóstico/bloqueo de 00.2; casillas sin cambios (00.1 completa, 00.2 y 00.3 pendientes).
- Comprobación automática de archivos y `git diff --name-only`: solo cambiaron el plan y PROGRESS.md; siguen existiendo únicamente los tres archivos originales y `.git/`, sin esqueletos ni artefactos de instalación.
- `git diff --cached`: vacío antes de preparar los cambios; `git remote`: vacío. Identidad de autor y committer existente confirmada sin modificar configuración.
- Para reconciliar tras el commit de diagnóstico: `git status --short --branch`, `git log -1 --oneline`, `git show --stat --oneline HEAD` y `git remote -v`. El commit guarda un diagnóstico bloqueado, no declara 00.2 completada.

### 8. Instalación autorizada y cierre de 00.2

Ejecutado el **2026-11-01 UTC**, tras la petición del usuario de instalar uv y finalizar 00.2:

- Descarga GET con `curl --proto '=https' --tlsv1.2 -fLsS` desde `https://astral.sh/uv/0.13.6/install.sh` a un directorio temporal, sin pipe a shell. Script completo revisado antes de ejecutar: 2191 líneas, 71300 bytes, SHA-256 `f7a56e7afaec49a3bcbc3ac3cdbe917e7c6ce30e0d815308a12e531aa5ef23b7`. Este hash identifica el script obtenido, no una firma independiente.
- Instalador oficial ejecutado con `UV_UNMANAGED_INSTALL=/home/pablo/.local/bin UV_NO_MODIFY_PATH=1 sh <script>`. Se eliminaron del entorno de ese proceso overrides de URL, token y ruta de instalación; no se alteró el entorno persistente. La instalación no gestionada evita crear recibos de autoactualización/configuración y modificar perfiles.
- Binario seleccionado: `uv-x86_64-unknown-linux-gnu.tar.gz`, con comprobación SHA-256 incorporada en el instalador (`f29c3e94ffabd7e6f3ba521dba169a9b7ec12100bf3257087f0f24f6123f3645`). `sha256sum` disponible; instalación terminó con exit 0.
- `command -v uv`: `/home/pablo/.local/bin/uv`; `uv --version`: **uv 0.13.6 (x86_64-unknown-linux-gnu)**, exit 0. `uvx`, incluido por el instalador, quedó en `/home/pablo/.local/bin/uvx`; `uvx --version`: **uvx 0.13.6 (x86_64-unknown-linux-gnu)**, exit 0. No se ejecutaron herramientas mediante uvx.
- `UV_PYTHON_DOWNLOADS=never uv --no-config --no-cache --offline python find /usr/bin/python3.12`: devolvió **`/usr/bin/python3.12`**, exit 0. Verifica funcionamiento con el intérprete existente, sin crear entornos ni descargar Python.
- Comparación de hashes/existencia antes y después: perfiles `.profile`, `.bashrc`, `.bash_profile`, `.bash_login`, `.zshrc`, `.zshenv`, configuración fish de uv, scripts `.local/bin/env` y `env.fish`, y recibo `.config/uv/uv-receipt.json` sin cambios. No se necesitó editar PATH: ya incluía `/home/pablo/.local/bin`.
- Revalidación a las **17:41:05 UTC**: Python 3.12.3, Node v24.11.1, npm 11.6.2, Ollama CLI/servidor 0.40.13. `/api/version`, `/api/tags` y ambos `/api/show` devolvieron HTTP 200; digests de modelos y capacidades sin cambios. No se ejecutaron inferencias ni embeddings.
- Comprobación automática del directorio: conserva únicamente `AGENTS.md`, `DOCVERNIA_CODEX_PLAN.md`, `PROGRESS.md` y `.git/`; no hay artefactos de 00.3. La selección documental de dependencias de las secciones 4–6 sigue vigente; no se volvió a resolver ni instalar el stack.

Verificación final previa al commit: `git diff --check` sin errores; comparación automática con HEAD confirma que el plan solo cambia el cierre de 00.2 y su nota, manteniendo 00.3 pendiente. Solo plan y PROGRESS.md modificados; `AGENTS.md` intacto, sin archivos no rastreados, cambios preparados previos ni remotos. `command -v uv` y `uv --version` también funcionaron en otro proceso sin exportar PATH. Tras guardar, reconciliar con `git status --short --branch` y `git log -1 --oneline`.

Incidencia histórica: el HEAD anterior con urllib devolvió **HTTP Error 403: Forbidden**. El GET posterior con curl sí funcionó y permitió completar la instalación oficial; no se necesitó pipx ni una fuente alternativa. No reinstalar uv solo por aquel fallo histórico.

## Decisiones y bloqueos

**Sin bloqueos pendientes de herramientas para 00.2.** uv instalado en la versión seleccionada, verificación real completada y casilla 00.2 marcada. Las dependencias de aplicación aún no se instalaron: se instalarán en los entornos del proyecto durante la tarea correspondiente. No se afirma compatibilidad transitiva o de ejecución del stack.

No se reinstalaron Python, Node, npm, Ollama ni modelos. No se modificaron drivers, configuración global, perfiles de shell ni servicio Ollama. No se crearon remotos ni se hizo push. Se usaron el servidor local y fuentes públicas oficiales, sin cuentas ni servicios pagos. **00.3 no iniciada.**

## Registro

- 2026-11-01 — 00.1 completada, commit `05602af`: espacio de trabajo, plan y continuidad guardados; Git inicializado e inspeccionado, sin remotos. La comparación del plan contra el original verificó que el único cambio era marcar 00.1; tres archivos guardados; árbol limpio tras el commit.
- 2026-11-01 — 00.2 iniciada con intención guardada antes de comprobar el entorno. Preflight y selección documental realizados; **no completada por uv ausente**. Herramientas, endpoints, modelos, digests, restricciones y fuentes documentados arriba. Cambios limitados al plan y a PROGRESS.md. En ese punto se detuvo sin iniciar 00.3; quedó guardado en `7b550f1` para retomar 00.2.
- 2026-11-01 — 00.2 reanudada por autorización explícita para instalar uv. Intención guardada antes de instalar; uv y uvx 0.13.6 instalados en ámbito del usuario, versiones y Python existente comprobados, resto del preflight reconciliado. Bloqueo resuelto y 00.2 completada; cambios limitados al plan y a PROGRESS.md. Se detiene sin iniciar 00.3; siguiente ID: **00.3**.
