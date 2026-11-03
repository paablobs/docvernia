# Progreso de Docvernia

- Última tarea completada: 02.3
- Tarea en curso: ninguna
- Próxima tarea: 03.1 — crear almacenamiento y manifest
- Estado: 02.3 completada y verificada; detenido antes de 03.1, sin bloqueos
- Último commit: cierre de 02.3, asunto `feat: complete task 02.3 validated local embeddings`; consultar `git log -1 --oneline` para su hash. Si hubo una interrupción antes del commit, inspeccionar el estado real antes de asumir que existe.

## Estado para retomar

Cierre de 02.3, 2026-11-03 UTC: servicio de embeddings explícitos guardado, 120 pruebas nuevas/427 totales y checks completos PASS. Medición real local: documento y query, 768 dimensiones observadas sin hardcode, pesos/modelos sin cambios y sin índice. Critic detectó excepción de parseo del SDK ante cuerpos JSON de error no-objeto: corregida en el producto con 20 regresiones; critic fresh final PASS. Plan marcado solo 02.3; guardar seis archivos propios en commit local con el asunto indicado y verificar árbol limpio. No hacer push; origin conserva la publicación autorizada hasta `18c50a0`. Detenerse sin iniciar 03.1. Siguiente acción: esperar autorización, leer continuidad y reconciliar Git antes de ejecutar solo 03.1. Evidencia y límites en sección 15.

### Ejecución histórica de 02.3

Inicio de 02.3, 2026-11-03 UTC: leídos completos AGENTS/plan/progreso; reconciliado `18c50a0`, árbol limpio y ambos diffs vacíos. Sin tarea interrumpida. El remoto privado `origin` existe y está sincronizado por la publicación autorizada separadamente tras 02.2; no hacer push en esta tarea. Intención: integrar embeddings Ollama explícitos sobre la factory existente, timeout y validación de vectores/dimensión medida, sin hardcodear 768 por metadatos. Archivos previstos: módulo de embeddings, tests, README y continuidad; solo ajustar factory si es necesario para no truncar. Verificar unitariamente sin red (errores, cardinalidad, dimensión, datos inválidos), un embedding real de texto público mediante embeddinggemma existente, regresiones y empaquetado. No descargar modelos ni modificar Ollama/drivers/config global, no crear índice/manifest/CLI/API/RAG ni avanzar a 03.1. Siguiente acción: validar embedding real local, completar README/checks y review antes de cerrar únicamente 02.3.

Avance 02.3: architect read-only recomendó subclase mínima de la integración fijada, `truncate=False` de nivel superior y cardinalidad antes de `[0]`; servicio sync secuencial con dimensión publicada solo tras éxito completo. Implementados módulo `embeddings.py` y extensión aislada en `local_models.py`; política HTTPX Auth específica valida JSON numérico crudo antes de coerción SDK, además de quitar credenciales. Cierre público SDK, sin duplicar clientes ni `asyncio.run` en producción. Factory sin red y sin dimensión fija; queries conservan ruta propia LlamaIndex. Ruff/formato PASS; primeras pruebas focalizadas **105 PASS** (100 nuevas + 5 existentes), sockets bloqueados. Sin embedding real ejecutado aún; decisión/limitaciones/evidencia final pendientes.

### Cierre histórico de 02.2

Cierre de 02.2, 2026-11-03 UTC: API de chunking y procedencia guardada; 107 pruebas nuevas/307 totales, Ruff, ESLint/typecheck/build, wheel/sdist/sync offline y corpus público desde 3 cwd PASS. Critic detectó regex cuadrática: se corrigió en producto y se añadió regresión de 500000 espacios sin debilitar pruebas; segundo critic y verifier read-only PASS. Plan marcado solo 02.2; guardar seis archivos propios en commit local con el asunto indicado, verificar árbol limpio y detenerse. No embeddings, índice ni llamadas a Ollama. Siguiente acción: esperar autorización, leer continuidad y reconciliar Git antes de iniciar únicamente 02.3; no está iniciada. Detalles/limitaciones en sección 14.

### Ejecución histórica de 02.2

Inicio de 02.2, 2026-11-03 UTC: leídos completos AGENTS, plan y progreso, reconciliado HEAD `00e4e63`, árbol limpio, diffs vacíos y sin remotos ni tarea interrumpida. Intención: implementar API Python de secciones Markdown, chunks acotados con overlap, hashes e IDs deterministas, con rutas/secciones/líneas verificadas sobre el texto original. Conservar Unicode, BOM y CRLF; documentar una aproximación conservadora de tokens y comportamiento de bloques/líneas largos. Archivos previstos: módulo backend de chunking, fixtures/tests, README, plan y progreso. Verificación: encabezados repetidos, fences, Unicode, líneas exactas, overlap, límites y determinismo; corpus público, checks completos y revisión independiente. No implementar embeddings, dimensión, índice, CLI index, API nueva ni invocar Ollama; no avanzar a 02.3. Siguiente acción: inspeccionar SourceDocument y escoger algoritmo de segmentación/procedencia antes de implementar solo 02.2.

Decisión inicial 02.2: consulta architect read-only completada. Se adoptan cores disjuntos que cubren cada sección y después overlap acotado, coordenadas originales (offsets de caracteres y líneas CRLF/LF/CR), ATX + Setext de una línea fuera de fences y preservación de fences que caben. Aproximación offline explícita: bytes UTF-8 como unidades conservadoras (target 350, máximo 400, overlap hasta 50), no conteo medido ni garantía universal del tokenizer. Evita descargas/tokenizadores implícitos; se documentarán chunks reales más cortos, overlap variable y Unicode por puntos de código. Identidades con SHA-256/JSON versionado, sin hash de documento completo en cada ID de chunk para no invalidar prefijos innecesariamente. Sin cambios en dependencias/config global; implementación y verificación pendientes.

### Contexto histórico de 02.1

Inicio de 02.1, 2026-11-01 UTC: leídos completos AGENTS, plan y progreso, reconciliado HEAD `2b66649`, árbol limpio, diffs vacíos y sin remotos ni tarea interrumpida. Intención: implementar descubrimiento recursivo y lectura Markdown UTF-8 desde DOCS_DIR, filtros/exclusiones, límites de archivos/bytes y rechazo seguro de symlinks y escapes, sin truncar silenciosamente. Archivos previstos: módulo backend de lectura, tests, README y continuidad. Verificación: válidos, vacíos, UTF-8 inválido, límites, filtros, rutas externas/traversal/symlinks y carreras pertinentes, corpus real público, checks completos. No crear chunks/IDs/hashes, índice, CLI index, endpoints, embeddings ni invocar Ollama; no avanzar a 02.2. Siguiente acción: revisar configuración/contrato y escoger apertura de archivos segura antes de implementar solo 02.1.

Verificación y cierre de 02.1, 2026-11-01 UTC: consulta architect read-only completada; elegido recorrido Linux/WSL2 anclado en descriptores, sin follow de symlinks, lecturas acotadas y omisiones explícitas. Módulo y pruebas guardados. Primera pasada focalizada: 58 PASS; Ruff señaló un import Iterator (UP035), corregido sin cambiar reglas. Al ampliar a 62 casos y ejecutar regresiones se observó `test_swap_after_open_reads_only_pinned_file: Failed: DID NOT RAISE CorpusError` (198 PASS, 1 fallo): comparar solo stats de descriptor/directorio puede no detectar un rename/symlink si los timestamps coinciden. Se conserva la prueba y se refuerza el producto con comprobación de identidad por nombre relativa al descriptor padre después de leer/recorrer, sin seguir enlaces. Tras corregir el producto: casos de corpus 62 PASS y carrera original repetida 10 veces aisladamente PASS sin sleeps ni debilitar la prueba. Ampliada a sustitución de directorio tras apertura: **63 pruebas de corpus**; `./scripts/check.sh` completo **200 PASS**, Ruff/formato (14 archivos), ESLint/typecheck/build PASS. Corpus real Brisal leído a las 19:25:06 UTC desde raíz/backend/tmp: **10 documentos, 22543 bytes, 0 omisiones**, texto original exacto y sin índice. Wheel/sdist y sync locked/offline PASS, sin dependencias nuevas. Fuentes preparadas explícitamente (README, corpus.py y test_corpus.py), diff SHA256 `d5dcbfce583349eeb58bd181a44ae38a450e9b6fc859dc5a041138e1303834fd`; revisión critic read-only **PASS**, sin defectos accionables ni ejecución de pruebas por el hijo. README, plan y progreso cerrados; registrar solo los 5 archivos propios en commit local. No se inició 02.2 ni se invocó Ollama. Siguiente acción: esperar autorización y reconciliar Git antes de 02.2; evidencia y límites en sección 13.

### Contexto histórico de 01.3

Inicio de 01.3, 2026-11-01 UTC: leídos completos AGENTS, plan y progreso; HEAD `21cbb69`, árbol limpio, ambos diffs vacíos, sin remotos ni tarea interrumpida. Intención: implementar `docvernia doctor` para comprobar conectividad y disponibilidad de ambos modelos mediante metadatos Ollama, sin generación, embeddings, carga ni descargas. Archivos previstos: módulo de diagnóstico, CLI, tests, README y continuidad. Verificación: éxito real local, casos simulados de servidor/modelo ausente y errores de protocolo/timeout/configuración, checks completos. No reinstalar ni modificar Ollama, modelos, drivers o configuración global; no avanzar a ingesta ni otros endpoints. Siguiente acción: inspeccionar CLI/config y API de metadatos, implementar y verificar solo 01.3.

Cierre de 01.3, 2026-11-01 UTC: `doctor` implementado mediante 2 GET de metadatos, con CLI exits 0/1/2 y errores seguros. Éxito real local desde raíz/backend/tmp con Ollama 0.40.13, qwen3:4b y embeddinggemma:latest; sin carga ni descarga. Simulaciones de servidor/modelo ausente y regresiones PASS: **137 tests**, lint, typecheck/build y wheel/sdist. Consulta arquitectónica incorporada y revisión critic read-only PASS, sin hallazgos accionables. README, plan y progreso cerrados; registrar solo los 7 archivos propios en commit local. No se inició 02.1 ni se implementaron ingesta/endpoints nuevos. Siguiente acción: esperar autorización y reconciliar Git antes de 02.1; evidencia y límites en sección 12.

### Contexto histórico de 01.2

Inicio de 01.2, 2026-11-01 UTC: leídos completos AGENTS, plan y progreso, reconciliado HEAD `39817b8`, árbol limpio, diffs vacíos y sin remotos. No hay tarea interrumpida. Intención: crear 10 Markdown UTF-8 sintéticos y públicos en `examples/docs/` para un proyecto inventado, con instalación, configuración, API, arquitectura, errores, límites, código y español/inglés; preguntas demo trazables y temas deliberadamente sin respaldo. Verificar cantidad/formato, enlaces y referencias internas, coherencia de valores/ejemplos, ausencia de secretos y checks existentes. Archivos previstos: corpus, enlace mínimo desde README, plan y progreso. No implementar doctor, ingesta, RAG, dataset JSONL ni otra etapa. Siguiente acción: redactar y verificar únicamente 01.2.

Cierre de 01.2, 2026-11-01 UTC: creados y verificados 10 Markdown públicos sintéticos Brisal 0.4, 8 preguntas demo respondibles con fuentes y 4 sin respaldo. README enlaza el corpus y diferencia ficción de capacidades reales. Validación estructural/sintaxis PASS, 40 enlaces resueltos y 22543 bytes; checks completos PASS con 76 tests. Verificación independiente read-only PASS sobre requisitos, coherencia y cobertura. Plan y progreso cerrados, registrar solo los 13 archivos propios en commit local. No se ejecutaron ejemplos ni se implementó Brisal, doctor, ingesta, RAG o dataset. Siguiente acción: esperar autorización y reconciliar Git antes de 01.3; evidencia en sección 11.

### Contexto histórico de 01.1

Inicio de 01.1, 2026-11-01 UTC: leídos completos AGENTS, plan y progreso; HEAD `ff05e79`, árbol limpio, diffs vacíos, sin remotos. No hay tarea interrumpida. Intención: implementar Settings tipados, rutas relativas a la raíz del proyecto independientes del cwd, defaults/validación, `.env.example` y construcción explícita de clientes LlamaIndex exclusivamente locales, sin inferencia, descargas ni configuración global de LlamaIndex. Archivos previstos: backend/src/docvernia/config.py y adaptador local, tests, .env.example, README y continuidad. Verificación: defaults, dotenv y precedencia, cwd alternativo, configuración inválida, construcción local sin red ni credenciales externas, checks completos del proyecto. No implementar corpus, doctor, ingesta, generación ni endpoints de etapas posteriores. Siguiente acción: inspeccionar APIs instaladas, implementar y probar únicamente 01.1.

Cierre de 01.1, 2026-11-01 UTC: implementados Settings, `.env.example` y factories locales; API valida solo Settings y README documenta defaults, límites y uso. Checks completos PASS (**76 tests**) desde raíz y /tmp; build wheel/sdist y sync locked/offline PASS. Rutas estables probadas desde raíz, backend y cwd temporal; código de wheel instalada temporalmente PASS con dependencias reutilizadas. `critic` read-only PASS sobre el diff de 9 archivos verificado SHA256 `7c05d7b757a7bed4336a62448030950971cfa174d9510e7ff2163b0ba92fc855`; consulta `architect` incorporada. Plan y progreso cerrados; registrar en commit local únicamente los 11 archivos propios. No hay inferencia, corpus ni endpoints nuevos. Siguiente acción: esperar autorización para 01.2 y reconciliar Git antes de empezar; detalles y limitaciones en sección 10.

### Contexto histórico de 00.3

Inicio de 00.3, 2026-11-01 UTC: leídos completos AGENTS, plan y progreso; `git status` limpio, ambos diffs vacíos, sin remotos; HEAD `d0d48b0` confirma 00.2 completada. No hay tarea interrumpida. Intención guardada antes de implementar: backend Python instalable con CLI/API mínimos, frontend React/TypeScript/Vite, manifests y lockfiles con las versiones elegidas en 00.2, exclusiones y comandos básicos. Verificación prevista: instalación/imports, pruebas smoke/lint backend, typecheck/lint/build frontend y arranques loopback. No implementar configuración tipada, corpus, diagnóstico Ollama, RAG ni endpoints funcionales de etapas posteriores. Archivos previstos: backend/, frontend/, scripts/check.sh, .gitignore, README.md y continuidad. Si el resolvedor contradice los metadatos previos, registrar el error y ajustar solo lo necesario.

Cierre de 00.3, 2026-11-01 UTC: backend instalado en `backend/.venv`, importaciones y 13 pruebas smoke correctas; CLI `api`, `--help` y `--version` disponibles. API mínima sin endpoints funcionales; React monta en Chromium real y build funciona. Guardados `backend/pyproject.toml`, `.python-version`, `uv.lock`, paquete `backend/src/docvernia/`, tests, `frontend/` con manifest/lock/configuración/src, `.gitignore`, `scripts/check.sh`, README y continuidad. Dependencias solo en el entorno del proyecto; artefactos ignorados. Fuera de alcance y no implementados: 01.1, corpus, doctor, RAG y MCP. Siguiente acción: esperar autorización, releer continuidad y comprobar Git antes de iniciar 01.1. Evidencia y decisiones en sección 9; no quedan procesos de prueba escuchando en 8000/5173.

### Contexto histórico de 00.1–00.2 (no describe el estado actual)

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

### 9. Esqueletos ejecutables y cierre de 00.3

Ejecutado el **2026-11-01 UTC**, únicamente tras el prompt de continuidad que autoriza la siguiente tarea pendiente. La reconciliación inicial confirmó HEAD `d0d48b0`, árbol limpio, diffs vacíos y ningún remoto. Intención guardada al inicio antes de crear archivos. Las secciones 1–8 son evidencia histórica de 00.2, no una afirmación de que el stack siga sin instalarse.

**Implementación y versiones:**

- Backend Python `>=3.12,<3.13`, layout `src`, build backend `uv_build==0.13.6`, script instalable `docvernia`, fábrica FastAPI sin rutas funcionales. `api` usa loopback `127.0.0.1:8000`; no instancia LlamaIndex, Chroma, modelos ni clientes remotos. Desactivados `/docs` y `/redoc` para evitar los assets de CDN de las páginas por defecto; `/openapi.json` es local y tiene `paths={}`.
- Versiones directas de 00.2 conservadas. El cliente Python `ollama==0.6.3` queda fijado transitivamente en `uv.lock`; no es una instalación/reinstalación del servidor Ollama. MCP 2.3.0 y sus dependencias se instalan pero no se implementa aún el servidor MCP.
- Frontend React/TypeScript/Vite estático, sin llamadas a API/Ollama. Vite y preview escuchan en `127.0.0.1`, puertos estrictos 5173/4173. ESLint flat config, TypeScript estricto; `build` incluye typecheck.
- Soporte adicional fijado desde metadatos oficiales npm/PyPI: `@eslint/js==10.0.1`, `@types/node==24.19.2`, `eslint-plugin-react-hooks==7.1.1`, `eslint-plugin-react-refresh==0.5.7`, `globals==17.14.0`, `uv_build==0.13.6`. No se añadieron frameworks ni React Compiler.
- `scripts/check.sh` ejecutable y usable desde otro cwd; pytest bloquea conexiones socket en las pruebas. Configuración explícita del scope asyncio elimina el aviso inicial del plugin transitivo. `.gitignore` protege secretos, entornos, builds, índices/pesos y carpetas de documentos externos, manteniendo la futura `.env.example` y ejemplos públicos versionables.
- Nombres finales fijados en README: `doctor`, `index`, `search`, `ask`, `api`, `mcp`. Solo `api` está implementado; los otros no tienen stubs que simulen éxito. README limitado a instalar/ejecutar/verificar el esqueleto; no declara completada la entrega documental 09.2.

**Comandos y resultados reales:**

- `UV_PYTHON_DOWNLOADS=never uv sync --project backend --python /usr/bin/python3.12`: PASS; Python existente 3.12.3, entorno `backend/.venv`, resolución de 139 paquetes, 137 instalados en este entorno. `uv.lock` generado; sin conflictos transitivos observados ni paquetes OpenAI/metapaquete `llama-index` en el lock.
- `npm --prefix frontend install --no-fund --no-audit`: PASS; generó `package-lock.json`. Tras ajustar `engines.node` al rango conjunto de Vite/ESLint, `npm --prefix frontend install --package-lock-only --no-fund --no-audit` y `npm --prefix frontend ci --no-fund --no-audit`: PASS. Rango documentado `^20.19.0 || ^22.13.0 || >=24.0.0`; entorno real Node 24.11.1/npm 11.6.2. El lock coincide con los manifests.
- `UV_PYTHON_DOWNLOADS=never uv sync --locked --offline --project backend`: PASS; lock actual y entorno sincronizado sin red.
- `UV_PYTHON_DOWNLOADS=never uv build --project backend --out-dir backend/dist`: PASS; wheel y sdist `docvernia-0.1.0` generados, ignorados por Git. Repetido tras el ajuste final de FastAPI.
- `./scripts/check.sh`: PASS, incluyendo Ruff check, formato (6 archivos), **13 tests**, ESLint sin warnings, typecheck y build Vite. Repetido desde `/tmp` mediante ruta absoluta: PASS. Repetido tras desactivar docs CDN: PASS. Build genera HTML, CSS y bundle JS en `frontend/dist/` ignorado.
- `uv run --locked --project backend docvernia --help` y `--version`: PASS; ayuda solo ofrece `api` y versión `docvernia 0.1.0`. Pruebas verifican imports de Settings, HTTPX, Uvicorn, core/integraciones Ollama/Chroma y MCP; API OpenAPI vacía, 404 de endpoints no implementados/docs CDN y bind loopback.
- Smoke de procesos reales: arrancados ambos comandos documentados; HTTP **200** en `http://127.0.0.1:8000/openapi.json` y `http://127.0.0.1:5173/`. Chromium headless existente, sin instalar navegadores, mediante Chrome DevTools Protocol verificó `<h1>Docvernia</h1>` y texto de App en el DOM real, **0 excepciones JavaScript observadas**. Repetido con la versión final: PASS. Servidores y navegador detenidos al terminar; conexiones a 8000/5173 rechazadas tras limpieza. No es una revisión visual móvil ni un smoke de RAG.
- Incidencias del arnés, no ocultadas: el primer `--dump-dom --virtual-time-budget=5000` devolvió raíz vacía y falló el assert; se sustituyó por CDP con espera explícita del montaje real, sin cambiar la app ni debilitar el criterio. Un intento de comprobación previa con `bind` dio `OSError: [Errno 98] Address already in use`; `ss` mostró solo TIME-WAIT de HTTP, ningún listener. Se corrigió esa comprobación usando conexión en vez de bind. El Chromium temporal se ejecutó con `--no-sandbox` solo para el smoke loopback; no se alteró configuración persistente del navegador/sistema.
- Script efímero de comprobación Git: **13 rutas ignoradas y 8 versionables** PASS, incluyendo `.env`, `.env.local`, `.venv`, dependencias, builds, índices, modelos y documentos privados; `.env.example`, ejemplos públicos, locks y continuidad no ignorados. No se añadieron estos fixtures al repo.
- Revisión independiente de `critic` (read-only, agente de usuario, contexto fresco): **PASS**, sin defectos accionables sobre el diff de implementación/locks y evidencia suministrada. El padre añadió después la desactivación de docs CDN, actualizó README/tests y repitió checks/smoke. No se interpreta la revisión como ejecución independiente de tests ni aprobación humana.
- `git diff --check` y `git diff --cached --check`: PASS antes del cierre. Rutas preparadas explícitamente, `AGENTS.md` intacto, sin remotos. El plan cambia solamente el cierre de 00.3; 01.1 permanece pendiente. Tras el commit, comprobar `git status --short --branch`, `git log -1 --oneline` y `git remote -v`.

Fuentes de soporte consultadas: https://docs.astral.sh/uv/concepts/build-backend/ (layout src/backend de construcción), https://docs.astral.sh/uv/concepts/projects/config/, https://vite.dev/guide/, https://fastapi.tiangolo.com/deployment/manually/, https://typescript-eslint.io/getting-started/ y las configuraciones TS oficiales de create-vite en https://github.com/vitejs/vite/tree/main/packages/create-vite/template-react-ts. Algunas rutas antiguas de build-systems/eslint devolvieron 404; no se ejecutaron esos ejemplos.

**No ejecutadas / fuera de alcance:** inferencia Ollama, embeddings reales, GPU, indexación, búsqueda/respuestas, transporte MCP, integración UI/API y evaluación. No se descargaron pesos ni otro Python, no se creó `.env.example` ni configuración tipada. No se hizo auditoría de seguridad exhaustiva de dependencias; compatibilidad de otros sistemas/versiones no probada.

### 10. Configuración tipada y cierre de 01.1

**2026-11-01 UTC**, única tarea ejecutada tras reconciliar HEAD `ff05e79`, árbol limpio y diffs vacíos. Intención guardada antes de implementar. Archivos: `.env.example`, `README.md`, `backend/src/docvernia/config.py`, `backend/src/docvernia/local_models.py`, `backend/src/docvernia/api.py`, `backend/tests/conftest.py`, `backend/tests/test_config.py`, `backend/tests/test_local_models.py`, `backend/tests/test_skeleton.py`, plan y este progreso. Sin cambios de dependencias/locks, frontend, scripts ni AGENTS.

**Decisiones implementadas:**

- Settings Pydantic inmutables con defaults del plan, top-k 1–20, contexto 512–262144 y salida positiva menor que contexto, timeout HTTPX finito de 120 s (máximo 600), límites 200 archivos / 1048576 bytes por archivo / 20971520 bytes totales / pregunta de 2000 caracteres. La validación de límites está lista; su aplicación a ingesta/preguntas corresponde a sus etapas, no se simula aquí.
- Raíz desde el módulo/checkout, independiente del cwd. `DOCVERNIA_ROOT` absoluto y existente en entorno para instalaciones fuera del checkout; `load_settings(root_dir=...)` prevalece. Dotenv solo en esa raíz; variables del proceso > dotenv > defaults, claves desconocidas en dotenv rechazadas. No crea dirs; admite corpus externo absoluto, normaliza symlinks y rechaza corpus/índice solapados o rutas que ya son archivos. Las defensas de lectura por archivo siguen reservadas a 02.1.
- Endpoint HTTP(S) solo loopback numérico o localhost normalizado a 127.0.0.1, sin credenciales/path/query/fragmento. Identificadores Ollama explícitos; rechaza URL/cloud conocidos. No certifica aliases o configuración del servidor: se confía en el Ollama local del operador.
- Factories retornan integraciones Ollama locales sin requests ni fallback ni cambios en `llama_index.core.Settings`. LLM con num_ctx/num_predict configurados, temperatura 0, thinking False; embeddings batch 1 sin dimensión prefijada. Ambos keep_alive=0 y clientes sync/async con timeout, trust_env=False y follow_redirects=False. Auth HTTPX público elimina Authorization antes de enviar: evita transmitir la API key que el SDK Ollama hereda del entorno, sin mutar os.environ ni acceder a privados del SDK en producción.
- Riesgos documentados: el SDK puede conservar la clave heredada internamente, no registrar sus headers; timeout por fase/inactividad no es deadline total; `metadata.num_output` del adaptador no refleja num_predict, usar Settings en el futuro presupuesto de contexto. API carga solo Settings al crear la app, sin clientes/modelos ni endpoints nuevos.
- Consulta `architect` read-only recomendó Auth público sobre limpiar atributos privados del SDK; incorporada. APIs verificadas contra las versiones instaladas y fijadas, no copiadas de memoria. `critic` read-only **PASS**, sin defectos accionables; no ejecutó tests ni Git. Diff revisado coincide byte a byte con el staged de implementación antes de añadir el cierre documental.

**Verificación real:**

- `./scripts/check.sh`: **PASS**, Ruff y formato (10 archivos), **76 tests**, ESLint sin warnings, typecheck y build. Repetido desde `/tmp` por ruta absoluta: **PASS**. Pruebas sin red con sockets bloqueados y MockTransport verifican defaults, inmutabilidad, dotenv/precedencia, cwd alternativo, rutas externas/solapadas, config inválida y arranque inválido, ausencia de claves requeridas, parámetros locales, estado global sin cambios, construcción sin peticiones y eliminación de credenciales/redirects en sync y async. Se probaron valores ficticios host/proxy/cert/API keys maliciosos sin contactar servicios.
- Subprocess con el Python del proyecto: `load_settings()` desde raíz, `backend/` y cwd temporal: **PASS**, mismas rutas absolutas. CLI `python -m docvernia --help` y `--version`: **PASS**; sigue ofreciendo solo api, sin adelantar doctor.
- `UV_PYTHON_DOWNLOADS=never uv build --project backend --out-dir backend/dist`: **PASS**, wheel y sdist. `UV_PYTHON_DOWNLOADS=never uv sync --locked --offline --project backend`: **PASS**, 139 paquetes resueltos / 137 comprobados.
- Wheel instalada en venv temporal con `uv pip install --offline --no-deps`, reutilizando explícitamente dependencias del venv del proyecto mediante PYTHONPATH y priorizando/verificando el archivo de módulo instalado: **PASS** al resolver rutas desde cwd temporal con DOCVERNIA_ROOT; sin override falla con mensaje explícito en vez de usar cwd/site-packages como raíz. **No es una instalación limpia de todas las dependencias.** El intento previo de resolverlas todas en un venv vacío/offline falló: `Because chromadb==1.5.9 needs to be downloaded from a registry`; no se habilitó red ni alteraron pins para ocultarlo. No impide el cierre del criterio de configuración, ya probado con el entorno instalado; la reproducción limpia completa sigue sin validarse en esta tarea.
- Primer ensayo de pytest desde raíz omitió `-c backend/pyproject.toml`, produjo warning asyncio y 5 errores de fixture: `No module named 'ollama._client.httpx'; 'ollama._client' is not a package`. `ollama._client` exportado oculta el módulo para el resolver de monkeypatch. Se corrigió el fixture para usar el objeto módulo HTTPX, manteniendo transporte/criterios; el script oficial usa la configuración pytest correcta. Resultado final 76 PASS sin ese warning/error.
- `git diff --check` y `git diff --cached --check`: **PASS**; `.env` sigue ignorado y `.env.example` versionable. Sin archivos .env reales ni carpetas corpus/índice creados en el checkout (los fixtures se crean solo en temporales). Fuentes preparadas por rutas explícitas; Git con identidad existente. Solo 01.1 se marca en el plan; 01.2 sigue pendiente.

**No ejecutado:** requests reales a Ollama, inferencia, embeddings/dimensión, GPU, corpus/ingesta, MCP ni nuevo smoke visual (frontend intacto). No se descargaron paquetes/modelos ni se reinstalaron herramientas en 01.1; los builds y el test wheel usaron lo disponible localmente. No se afirma que RAG funcione todavía.

### 11. Corpus público ficticio y cierre de 01.2

**2026-11-01 UTC**, única tarea ejecutada tras reconciliar HEAD `39817b8`, árbol limpio y ambos diffs vacíos. Inicio e intención guardados antes de crear archivos. El corpus `examples/docs/` no existía y ahora contiene exactamente 10 Markdown UTF-8 redactados desde cero, sin importar materiales del usuario ni fuentes externas:

- `00-overview.md`: propósito inventado Brisal 0.4, contrato y mapa de lectura.
- `01-installation.md`: entorno supuesto e instalación/arranque ficticios.
- `02-configuration.md`: TOML, defaults, precedencia y rutas relativas al TOML.
- `03-http-api.md`: rutas, payloads, paginación y cierre idempotente.
- `04-architecture.md`: flujo local, SQLite y transacciones.
- `05-errors.md`: códigos HTTP y fallos de arranque con acciones.
- `06-limits.md`: cuotas, unidades, alcance y temas sin respaldo.
- `07-operations.md`: copia parada y restauración sin sobrescribir originales.
- `08-python-client.md`: cliente ilustrativo en inglés y biblioteca estándar.
- `09-demo-questions.md`: 8 preguntas respondibles con fuentes/respuesta manual y 4 deliberadamente sin evidencia (precio, SAML, rendimiento y Kubernetes).

Archivos adicionales: README con enlace/advertencias y actualización del estado; plan y este progreso. No se modificaron código, tests, locks, dependencias, scripts, frontend, `.env.example` ni AGENTS. Brisal es un contrato documental **no implementado**, distinto de Docvernia: sus comandos, puerto 7310, límites de avisos y base SQLite no son funcionalidades ni configuración de Docvernia. No se añadió dataset JSONL ni evaluación RAG.

**Verificación real:**

- Validador Python efímero desde la raíz: **PASS**, 10 archivos regulares `.md`, prefijos 00–09, UTF-8 estricto sin BOM/NUL ni symlinks; **22543 bytes** totales (cada archivo entre 1668 y 2847 bytes). Dentro de las cuotas actuales de corpus Docvernia.
- **40 enlaces Markdown internos resueltos**, todos a archivos existentes dentro del corpus; fences balanceadas. **17 bloques**: 5 JSON parseados con `json.loads`, 2 TOML con `tomllib.loads`, 2 Python con `ast.parse`, 5 bash comprobados con `bash -n`; 2 text y 1 SQL revisados documentalmente, no ejecutados. Los ejemplos no hicieron peticiones ni cambios de archivos/datos.
- Revisión manual de procedencia y contenido: todo sintético, IDs 17/18, timestamps y request_id ficticios; sin datos personales/privados ni credenciales. Búsqueda de patrones básicos PEM private-key, AWS key, tokens GitHub/OpenAI y asignaciones de secretos: **sin coincidencias**. Esta búsqueda no certifica ausencia absoluta de cualquier dato sensible; la autoría sintética y la inspección semántica complementan el check.
- Preguntas/fuentes contrastadas manualmente y estructura verificada por script: **8 respondibles y 4 sin respaldo**. Valores repetidos coherentes: versión 0.4, loopback 7310, estados open/closed, cuota 500 incluyendo cerrados, límites de caracteres/bytes y precedencia entorno > TOML > defaults. La lista de temas ausentes no contiene su implementación ni valores inventados como respuesta.
- `./scripts/check.sh`: **PASS**, Ruff check/formato (10 archivos), **76 tests**, ESLint sin warnings, typecheck y build Vite. Son regresiones de la aplicación existente, no pruebas de un servicio Brisal ni de calidad RAG. No se añadieron dependencias ni necesitaron modelos.
- Verificador independiente de usuario, contexto fresco, herramientas read-only: **PASS** en requisitos documentales, coherencia semántica y cobertura de preguntas; sin fallos. No ejecutó shell/Git/tests ni ejemplos y no reemplaza los checks del padre. Revisó corpus/README y evidencia sobre diff preparado verificado SHA256 `0d6b4493fedd5a1c5c48c07225a14055ad79cec5fd09473d37316ca4eedd7fef` (11 archivos antes del cierre documental), sin modificaciones posteriores a esos archivos.
- `git diff --check` y `git diff --cached --check`: **PASS**. Preparación por rutas explícitas, identidad Git existente, sin cambios ajenos ni remotos. Solo se marcó 01.2 en el plan; 01.3 quedó pendiente al cerrar esa etapa. Commit local de 01.2: `21cbb69`, árbol limpio tras crearlo.

**No ejecutado / fuera de alcance:** instalación o ejecución de Brisal (no existe aquí), requests a su API, doctor/Ollama real, inferencia, embeddings, ingesta, índice, consultas, medición RAG, dataset de evaluación, MCP o smoke visual nuevo. No se descargaron modelos, documentos ni paquetes para esta tarea. Las pruebas solo validan estructura/cobertura documental y regresiones existentes. La limitación histórica de instalación limpia offline de dependencias de 01.1 sigue registrada, no se reintentó ni bloquea este ID documental.

### 12. Diagnóstico Ollama y cierre de 01.3

**2026-11-01 UTC**, única tarea ejecutada tras reconciliar HEAD `21cbb69`, árbol limpio, diffs vacíos y sin remotos. Intención e inicio guardados antes de editar. Archivos propios: `backend/src/docvernia/doctor.py` nuevo, CLI, `backend/tests/test_doctor.py` nuevo, test del siguiente comando aún reservado (`index` en lugar del ya implementado `doctor`), README, plan y progreso. Sin cambios de configuración/defaults, integraciones LlamaIndex, dependencias/locks, frontend, corpus, scripts o AGENTS.

**Implementado y decisiones:**

- `check_ollama(settings) -> DoctorReport` inmutable, errores `DoctorError` con código/mensaje controlado. Un cliente HTTPX directo, cerrado al terminar o fallar, realiza solo `GET /api/version` y `GET /api/tags`; exige HTTP 200 y JSON/esquema válido. Sin SDK ni llamadas a show, ps, inferencia, embeddings, pull o carga. Campos desconocidos ignorados para extensibilidad; tipos/estructura esperada estrictos.
- Comparación exacta de nombres y namespaces, normalizando únicamente tag ausente a `:latest`, incluso con puerto en registry. Ambos roles deben estar disponibles; tags distintos o ambos ausentes fallan. Se rechaza metadata `remote_host`/`remote_model` no vacía de los modelos seleccionados, sin que un duplicado local oculte el remoto. No se contactan esos upstreams ni se imprimen sus valores. Modelos remotos no seleccionados no bloquean si su esquema es válido.
- `trust_env=False`, `follow_redirects=False`, timeout de Settings, sin credenciales/proxies/netrc/variables Ollama del entorno ni SDK con headers heredados. La versión es texto no vacío acotado a 100 caracteres, no necesariamente SemVer: se imprime escapada JSON ASCII para no ejecutar controles de terminal. Los nombres impresos provienen de configuración validada, no del cuerpo del servidor.
- CLI `doctor`: exit **0** y stdout para éxito; **1** y stderr para errores de Ollama/protocolo/modelos; **2** y stderr para configuración inválida antes de HTTP. No imprime respuestas crudas, excepciones, rutas privadas o URL upstream; los mensajes indican qué revisar sin reparar automáticamente el entorno.
- Consulta `architect` read-only completada: mantuvo 2 GET, sin necesidad de `/api/show`; recomendó no exigir SemVer, tratar remoto/duplicados y distinguir presencia de inferencia. Revisión `critic` read-only **PASS**, sin defectos accionables; inspeccionó fuentes/evidencia, no ejecutó shell, Git o pruebas ni modificó archivos. Diff fuente verificado por el padre SHA256 `0478de981432ec1631372e778f877a98d2c5d99e10d8e0ca7acf5164afc50092` (5 archivos antes del cierre documental), sin cambios posteriores a esas fuentes.

**Verificación real:**

- `UV_PYTHON_DOWNLOADS=never uv run --locked --offline --project backend pytest -c backend/pyproject.toml backend/tests/test_doctor.py backend/tests/test_skeleton.py`: **74 PASS**, de ellos **61 nuevos de doctor**. Servidor ausente simulado con ConnectError y modelo ausente con tags incompletos: servicio real del doctor y CLI devuelven exit 1/código esperado, stdout vacío y detalle sensible omitido. Se probaron ambos modelos ausentes, tags/namespaces incorrectos, alias latest, endpoint IPv6/timeout explícitos, remoto con nombre inocuo/duplicado, proxy/netrc/secretos del entorno, errores en cada endpoint, redirects, HTTP no 200, JSON/esquema inválido, cierre del cliente y configuración inválida (exit 2 sin HTTP). MockTransport con fixture autouse bloqueando sockets; ninguna prueba de pytest requiere Ollama ni modifica el servidor.
- `./scripts/check.sh`: **PASS**, Ruff check y formato (12 archivos), **137 tests** totales, ESLint sin warnings, TypeScript y build Vite. El test del comando futuro pasa a `index` porque `doctor` ya existe; no se debilitaron criterios ni se implementó indexación.
- A las **19:10:18 UTC**, ejecución local real con `uv run --locked --offline --project /home/pablo/docvernia/backend docvernia doctor`, repetida desde `/home/pablo/docvernia`, `/home/pablo/docvernia/backend` y `/tmp`: **exit 0, stderr vacío** en las tres. Resultado: **Ollama 0.40.13**, **qwen3:4b** y **embeddinggemma:latest** disponibles. El arnés efímero consultó adicionalmente `/api/ps` antes/después, no el comando: HTTP 200, **0 residentes antes y 0 después**, estado idéntico. Sin índice creado. Esto no mide GPU ni demuestra inferencia.
- `uv build --project backend --offline --out-dir backend/dist` con `UV_PYTHON_DOWNLOADS=never`: **PASS**, wheel/sdist. Inspección ZIP/tar PASS: ambos incluyen doctor y wheel contiene CLI/doctor idénticos a las fuentes revisadas. `uv sync --locked --offline --project backend`: **PASS**, sin cambios de locks. No se probó nueva instalación completa en venv vacío; la limitación histórica de caché de 01.1 sigue registrada.
- `docvernia --help` y `docvernia doctor --help`: **PASS**, disponibles api/doctor sin iniciar servicios. `git diff --check` y `git diff --cached --check`: **PASS**, identidad Git existente, rutas preparadas explícitas, sin remotos ni cambios ajenos. Solo se marca 01.3; 02.1 permanece pendiente. Commit identificado por asunto arriba; comprobar hash/árbol limpio tras crearlo.

**Fuentes oficiales:** <https://docs.ollama.com/api-reference/get-version.md> y <https://docs.ollama.com/api/tags.md>, consultadas en esta tarea; esquema tags incluye `name`, `remote_host` y `remote_model`. La ruta documental antigua `api-reference/list-models.md` devolvió 404 y se corrigió usando el índice oficial `llms.txt`; no fue un fallo de la API local.

**Límites / no ejecutado:** disponibilidad declarada en metadatos no certifica que un servidor arbitrario sea local-only ni valida capacidades, inferencia, dimensión de embeddings, residencia en memoria, GPU o calidad RAG. El timeout HTTPX es por operación/inactividad, no deadline total de ambos GET; este diagnóstico no añade límite de tamaño del cuerpo de metadatos. No hubo generación, embeddings, descargas/cargas de modelos, pull, instalaciones, cambios de servicios/drivers/configuración global, ingesta, índice, health/API funcional, MCP o avance a 02.1. Los fallos exigidos fueron simulados, sin detener ni alterar el servidor real.

### 13. Descubrimiento/lectura seguros y cierre de 02.1

**2026-11-01 UTC**, única tarea ejecutada tras reconciliar `2b66649`. Intención y estado inicial guardados antes de implementar. Cinco archivos propios: `backend/src/docvernia/corpus.py`, `backend/tests/test_corpus.py`, README, plan y progreso. Sin cambios en Settings/defaults, dependencias/locks, CLI/API, integraciones, corpus público, scripts, frontend o AGENTS.

**Diseño implementado:**

- API Python `read_corpus(settings: Settings) -> CorpusRead`; documentos/omisiones como dataclasses congeladas en tuplas. Documento: ruta relativa POSIX, texto literal y bytes originales. Orden por ruta, contadores de Markdown elegibles y bytes; no incluye IDs, hashes, chunks ni almacenamiento.
- UTF-8 estricto, BOM/CRLF/Unicode conservados; NUL y codificación inválida abortan toda la llamada. Vacíos/blancos se omiten con razón `empty`, sin desaparecer del presupuesto; corpus sin documentos útiles devuelve tupla vacía. Raíz ausente/inaccesible es error, sin crearla.
- Exclusión explícita de todos los symlinks y tipos no regulares, extensiones distintas de `.md` (case-insensitive) y directorios por nombre exacto `.git`, `node_modules`, `.venv`, `index`, `indexes`, `.chroma`. No recorrer descendientes excluidos ni excluir indiscriminadamente `data`/todos los ocultos. INDEX_DIR ya es disjunto por Settings. Omisiones quedan informadas, no silenciosas.
- Aplica límites de Settings: 200 Markdown, 1048576 bytes/archivo, 20971520 bytes totales por defecto; comprobación previa y lectura binaria acotada al menor presupuesto restante + 1 byte de detección. Guardas adicionales documentadas: 10000 entradas escaneadas (se cuenta al consumir scandir antes de materializar/ordenar) y 64 niveles bajo raíz nivel 0. Exceder cualquier límite falla, sin truncamiento ni resultado parcial.
- Linux/WSL2: raíz resuelta de Settings abierta por componentes desde `/` sin seguir enlaces; recorrido anclado en descriptores y nombres individuales validados, aperturas O_NOFOLLOW y O_NONBLOCK, tipo regular, checks de identidad/stat antes/después y comprobación por nombre relativa al descriptor padre tras leer/recorrer. Se rechazan Markdown con hardlinks múltiples. Descriptores cerrados también en errores. `CorpusError` ofrece código y ruta relativa; su mensaje escapa controles y no filtra contenido, paths absolutos ni errores crudos del sistema.
- Consulta `architect` read-only recomendó el diseño fd-anchored frente a resolve+open, semántica de vacíos/límites y pruebas deterministas. Revisión `critic` read-only **PASS**, sin hallazgos accionables. Ambos sin editar ni ejecutar shell/Git/tests. Diff fuente verificado por el padre SHA256 `d5dcbfce583349eeb58bd181a44ae38a450e9b6fc859dc5a041138e1303834fd` (3 archivos antes del cierre documental), fuentes intactas tras review.

**Verificación ejecutada:**

- Pasada focalizada inicial: **58 PASS**. Tras ampliar y corregir la carrera documentada arriba, **62 PASS** y carrera original repetida en **10 procesos pytest aislados PASS**, sin sleeps. Finalmente **63 casos nuevos de corpus** cubiertos por suite completa: válidos/nested/cwd externo, texto original y orden, vacíos/BOM/blancos, UTF-8 inválido/NUL, filtros, FIFO, límites exactos/+1 y bytes multibyte, symlinks internos/externos/rotos, hardlinks, sustitución de raíz/ancestro/archivo/directorio, traversal/nombres inválidos, cambios durante lectura, crecimiento y lecturas cortas, E/S segura, guardas de escaneo/profundidad y cierre de descriptores en éxito/errores de archivo/raíz. Contenido malicioso permanece solo texto; sin ejecución/red.
- `./scripts/check.sh`: **PASS**, Ruff check/formato (14 archivos), **200 tests**, ESLint sin warnings, TypeScript y build Vite. Los tests bloquean conexiones por fixture; no necesitan Ollama/GPU. El fallo previo y su corrección se conservan arriba; no se debilitó la prueba ni se ocultó el fallo con sleeps.
- A las **19:25:06 UTC**, `uv run --locked --offline --project backend python` con arnés efímero de lectura del corpus público: desde raíz, backend y `/tmp` **10 documentos, 22543 bytes, 0 omisiones**, mismo reporte y texto UTF-8 exacto contra archivos originales. Sin índice creado y sin contactar Ollama. Ejemplo Python del README parseado y ejecutado aparte: **PASS**, mismo resumen y stderr vacío.
- `UV_PYTHON_DOWNLOADS=never uv build --project backend --offline --out-dir backend/dist`: **PASS**, wheel/sdist con `corpus.py` idéntico a fuente revisada (ZIP/tar verificados). `uv sync --locked --offline --project backend`: **PASS**, locks intactos; sin instalaciones nuevas ni descargas de modelos. No se repitió instalación limpia en venv vacío (limitación histórica 01.1 registrada).
- `git diff --check` y `git diff --cached --check`: **PASS**. Rutas preparadas explícitamente, AGENTS/dependencias/CLI/API/frontend/corpus/scripts intactos, identidad Git existente y sin remotos. Se marca solo 02.1; 02.2 permanece pendiente. Commit identificado por asunto arriba; verificar hash y árbol limpio tras crearlo.

**Límites / no ejecutado:** mantener corpus estable durante lectura. Los fd autorizan identidades originales, no una asociación perpetua al pathname ni un snapshot transaccional; las estadísticas no garantizan simultaneidad frente a propietario hostil, bind mounts o administradores. Los symlinks originales de la configuración ya fueron resueltos por Settings: se autoriza ese destino elegido por el operador, que puede ser externo al checkout. Esto no es sandbox de filesystem ni soporte Windows nativo. No hubo chunking/procedencia, IDs/hashes, embeddings, índice, CLI index, nuevos endpoints, consultas RAG, MCP, generación, acceso a Ollama o modificación de modelos/drivers/configuración global. Próximo ID 02.2 no iniciado.

## 14. Tarea 02.2 — chunking con procedencia (completada)

**Inicio:** 2026-11-03 UTC, tras leer completos los tres documentos y reconciliar `00e4e63`, árbol limpio, sin remotos ni interrupción. Intención guardada antes de editar. Alcance exclusivo 02.2; 02.3 no iniciada.

**Implementación:** `backend/src/docvernia/chunking.py`, fixture `backend/tests/fixtures/chunking/provenance.md`, `backend/tests/test_chunking.py` y README. API pura `chunk_document(SourceDocument, ChunkingConfig)`; dataclasses congeladas con documento/ruta/título, secciones por ocurrencia, texto original, hashes/IDs, offsets de caracteres y líneas físicas inclusivas. Sin I/O, normalización, texto sintético, LlamaIndex global, tokenizadores implícitos, modelos ni dependencias nuevas. ATX y Setext de una línea fuera de fences matching; preámbulo propio. Fences que caben preservadas enteras incluso en overlap; las grandes se dividen por líneas/code points, nunca CRLF ni UTF-8 inválido. Cores disjuntos y overlap acotado; iteradores y guardas explícitas de 10000 secciones/chunks por documento sin resultado parcial.

**Decisiones:** consulta architect read-only completada, roles/configuración trusted comprobados y ámbito user/fresh. Se eligió estimación offline `utf8-bytes-v1`, objetivo 350/máximo 400/overlap hasta 50. Es una aproximación muy conservadora, no tokens medidos ni garantía universal del tokenizer o de overhead de prompts; puede desaprovechar contexto. Cores prefieren líneas y reservan margen para overlap; una línea/fence indivisible puede alcanzar el máximo. Frente al consejo de limitar overlap parcial solo a líneas enormes, se permite también en prosa normal cuando no cabe línea completa: de otro modo párrafos de más de 50 bytes no tendrían overlap. Se conservan offsets exactos, CRLF y fences protegidas; la cantidad real puede ser 0–50. SHA-256 con JSON versionado, identidad documental por ruta relativa dentro del corpus, hashes de bytes originales y fingerprint de presupuestos/algoritmo. Identidad de sección prehasheada una vez para no rehashear un heading enorme en cada chunk. IDs sin hash global de documento: prefijos idénticos no se invalidan por una edición posterior; no se promete estabilidad frente a desplazamientos/renombrados/config distinta.

**Verificación real, 2026-11-03 UTC:**

- Ruff inicial detectó B008 por construir el default en la firma; se sustituyó por singleton congelado, sin omitir reglas. Primera pasada focalizada: 98 PASS/1 FAIL, `assert 2 == 1` al contar un opener de código repetido legítimamente por overlap. Se corrigió el oráculo: contar una vez en cores disjuntos y comprobar el offset original de cada repetición, manteniendo las aserciones de texto literal/cobertura/límites. No hubo corrección de producto para ese fallo ni debilitamiento del contrato de overlap.
- **107 pruebas nuevas PASS** (resultado final tras corregir review): fixture con encabezados repetidos, fences backticks/tilde, cierres/EOF, ATX/Setext soportado y no-cabeceras; BOM/CRLF/LF/CR/final sin salto, Unicode multibyte/combining/U+2028/VT y codepoint splitting; código/líneas grandes, overlap real de prosa y límites/secciones; cobertura exacta por cores y offsets/líneas con oráculo independiente; hashes/IDs dorados, NFC/NFD no normalizados, prefijos/renombrados/config/cwd/orden/PYTHONHASHSEED entre procesos; inmutabilidad/JSON, sin lectura/ejecución/red, entrada inválida, guardas y 12 textos adversarios deterministas. Incluye heading largo sin duplicarlo sintéticamente en texto.
- Pasada final tras corrección de review, **21:22 UTC**, `./scripts/check.sh`: **PASS**, Ruff check/formato (17 archivos), **307 tests**, ESLint sin warnings, TypeScript y build Vite. Red bloqueada por fixture en tests; sin Ollama/GPU.
- Arnés efímero con red bloqueada desde raíz, backend y `/tmp`: **10 documentos, 22543 bytes, 37 secciones y 87 chunks**, texto original exacto y cobertura/IDs únicos; unidades estimadas **23–399**, 50 chunks con overlap, máximo 50. Resultado completo serializado SHA-256 idéntico en los tres cwd: `50770f460400a40f22713d0d1d08c89ea497f8d85284dc6c3f3dfb6b4bcfd06b`. Índice no existía ni se creó. No se midieron tokens reales ni calidad RAG.
- `uv build --project backend --offline --out-dir <temporal>` y `uv sync --project backend --locked --offline`: **PASS**; wheel/sdist contienen `chunking.py` byte idéntico, locks intactos. Los dos ejemplos Python del README parseados y ejecutados desde `/tmp` con red bloqueada: **PASS**; nuevo resumen 10 documentos/87 chunks, stderr vacío. No se repitió instalación limpia con resolución en venv vacío.
- Primer critic read-only: **CHANGES REQUIRED**, hallazgo MEDIUM confirmado en snapshot `feeb4a7955246c25596a81b98f2977965563e89e6b261d2ed900b82496fa6013`: la sustitución regex no anclada al limpiar hashes ATX podía reintentar una secuencia de espacios en tiempo cuadrático. Caso válido `"# a" + " " * 500_000 + "b\n"`, dentro de 1 MiB. Producto corregido con `strip`/`rstrip` y comprobación del separador, sin búsqueda regex. Regresión nueva con ese caso exacto en proceso hijo, deadline 20 s y red bloqueada: **PASS**, texto/heading/cobertura/límites comprobados; no es benchmark. Suite final 107/307 PASS, no se debilitó ninguna prueba. Se reconstruyeron wheel/sdist corregidos y se comprobó otra vez fuente idéntica/sync locked offline a las 21:23 UTC.
- Cuatro rutas fuente preparadas explícitamente; `git diff --cached --check` **PASS**. Snapshot corregido SHA-256 `29b9160bcfe68ce95eabe62eb0fa1a2e39bacc531d5d589d3a141376b9d617ef`. Segundo critic fresh/read-only: **PASS**, corrección validada por inspección y sin otros defectos accionables; no ejecutó Git/tests/checksum. Probe adicional del proceso principal: limpieza ATX equivalente a semántica histórica en **21845 entradas cortas exhaustivas PASS**; el oráculo regex antiguo se ejecutó solo sobre textos de hasta 7 caracteres, nunca sobre el caso largo.
- Verifier fresh/read-only: **PASS** en requisitos de secciones/overlap/código/procedencia/fixtures/alcance, contrastando fuente y evidencia; sin repetir pruebas/Git. Algunas referencias de línea del informe son aproximadas; se toma la fuente final y los checks ejecutados por el proceso principal como evidencia, no esas numeraciones. No sustituye pruebas ni aprobación humana.
- Cierre **2026-11-03, 21:27 UTC**: criterios satisfechos; marcado solo 02.2 y actualizado progreso/README. `git diff --check` y `git diff --cached --check` PASS; snapshot fuente corregido intacto respecto a revisión. AGENTS/config/reader/dependencias/locks/CLI/API/frontend/corpus/scripts intactos; sin índice/remotos/no rastreados. Identidad Git existente disponible; guardar seis rutas propias explícitas en commit local, verificar hash/árbol limpio tras crearlo. No se ha iniciado 02.3.

**Límites / no ejecutado:** subset Markdown explícito, no parser CommonMark completo/containers anidados/HTML/Setext multilínea; bloques grandes pueden quedar sin fences equilibradas y los grafemas pueden separarse. Líneas inclusivas localizan el fragmento, pero con overlap parcial se necesitan offsets para la extracción exacta; no se afirma que cada fragmento sean líneas completas. Guardas por documento no garantizan RAM al acumular arbitrariamente todos los resultados. Sin dimensión, vectores, cargas/inferencia/descargas de modelos, índice/persistencia, CLI index, API nueva, consultas RAG, MCP, cambios Ollama/drivers/config global ni avance a 02.3. Las advertencias del harness/Pi vistas en la solicitud no se han tratado como autorización para modificarlo.

## 15. Embeddings locales — 02.3

**Alcance:** completada únicamente 02.3. `embeddings.py` aporta `EmbeddingService` y `EmbeddingBatch` congelado, sin CLI/API nuevos ni persistencia. El constructor recibe el modelo explícito; no hace HTTP/probe ni asume 768. Texto y queries usan sus rutas propias del adaptador LlamaIndex. Batch 1 secuencial, sin retries, fallback, pull ni generación; timeout local configurado, auth/proxies del entorno ignorados y credenciales quitadas de requests sync/async.

**Decisiones:** architect read-only aconsejó extensión mínima de los cuatro métodos generales de la integración fijada, `truncate=False` de nivel superior y validación de cardinalidad antes de `[0]` (el adaptador original podía ocultar vectores extra). HTTPX Auth específica valida JSON crudo antes de que el SDK convierta bool/strings a floats; no se modifica la política del LLM. Se usan clientes ya creados por la integración y cleanup público del SDK, sin clientes duplicados, privados HTTPX ni `asyncio.run` en producción. El servicio es sync y posee el modelo: `with` cierra su cliente sync; el async no usado no abre conexiones. Usuarios directos async deben hacer `await model.aclose()` en su loop; cierra ambos clientes. Acceso concurrente se rechaza como busy.

**Contrato:** entradas prevalidadas UTF-8/string/no blancos/NUL; cardinalidad exacta, vectores numéricos finitos no vacíos/no nulos, dimensión positiva/consistente, sin normalización. La dimensión candidata permanece local hasta éxito completo: un fallo de lote no devuelve subset ni publica nueva dimensión. `expected_dimension` es comparación opcional con un entero positivo del caller, no reducción enviada al servidor; dimensión inicial siempre `None`. Errores de servicio controlados y sin cuerpos/texto/vectores/excepciones crudas. La integración conserva `.strip()` en extremos e instrucciones vacías por defecto; el texto original de los chunks no se cambia para citas.

**Verificación ejecutada, 2026-11-03 UTC:**

- Primera pasada focalizada: **105 PASS** (100 nuevas + 5 existentes), Ruff check/formato PASS. Primera suite completa **407 PASS** antes de corrección de review. Fixtures usan MockTransport sync/async y sockets bloqueados, no Ollama, descargas ni claves externas.
- **120 pruebas nuevas PASS** finales: factory sin probe/globales, salida inmutable/dimensión medida con vectores de 3 componentes para no asumir 768, documento/query e instrucciones propias; autenticación/proxy/certificados/host del entorno, loopback IPv6/timeout; input inválido antes de HTTP, cardinalidad previa al SDK, raw bool/string/null/overflow/NaN/infinito/cero y schemas/JSON inválidos; consistencia y commit atómico de dimensión ante fallo temprano/tardío, expected_dimension sin pedir reducción; no retry/fallback/redirección, errores HTTP/timeout/conexión, cleanup/closed/busy y política async. Incluye 20 regresiones de cuerpos JSON HTTP de error no-objeto.
- Smoke real **21:50:32 UTC**, Ollama **0.40.13**, modelo `embeddinggemma` instalado, digest `85462619ee721b466c5927d109d4cb765861907d5417b9109caebc4e614679f1`: una entrada pública documental y una query pública, ambas mediante el servicio, produjeron **2 vectores, dimensión medida 768**. Normas observadas **0.9999999418712473 / 1.0000001259000955**, tiempo total con metadatos/cierres **40.647 s**; no benchmark. Dimensión era `None` antes de inferir. Residentes antes/después **0/0**, tags/digests idénticos, índice ausente al terminar. Solo metadatos y `/api/embed`; sin LLM, pull ni descarga. Esta medición precede al fix de parseo de errores, que no cambia la ruta de éxito; no se repitió carga innecesaria.
- Ejemplo nuevo exacto del README parseado/ejecutado desde `/tmp` con MockTransport y sockets bloqueados: **PASS**, dos requests `truncate=false`, salida `embeddinggemma 3 1` y cierre sync de la factory. Primer arnés dio `AssertionError` al contar también clientes globales sin uso creados por Ollama al importar; se aislaron imports antes de capturar clientes, como en fixture de tests, sin tocar producto ni debilitar contrato de cleanup. No se presenta este mock como inferencia real.
- Primer critic read-only **CHANGES REQUIRED**, MEDIUM: SDK fijado construye `ResponseError` con `json.loads(error).get(...)`; HTTP 500 con JSON `[]` levanta `AttributeError` fuera de handlers existentes. Confirmado por inspección y reproducción directa del SDK sin modificar: **`AttributeError: 'list' object has no attribute 'get'`**. Fix acotado en servicio: incluir `AttributeError` entre fallos de parseo, convertir a `EMBED_INVALID_RESPONSE` con `from None`. Añadidas **20 regresiones PASS** (`[]`/null/string/number/bool × HTTP 500/404/400/307), sin raw leaks ni requests extra/estado parcial; literal null construido con `json.dumps`, pues `httpx.Response(json=None)` produciría cuerpo vacío. No se debilitaron pruebas.
- Pasada final tras fix: `./scripts/check.sh` **PASS**, Ruff check/formato **19 archivos**, **427 tests**, ESLint sin warnings, typecheck y build Vite. `uv build --project backend --offline` y `uv sync --project backend --locked --offline` **PASS** (139 resueltos/137 comprobados); wheel/sdist corregidos contienen `embeddings.py` y `local_models.py` byte idénticos. Sin dependencias/locks nuevos; no se repitió instalación limpia en entorno vacío.
- Fuentes cuatro rutas preparadas explícitamente, `git diff --cached --check` **PASS**; snapshot corregido SHA-256 **`3a9127ed5f0bda4efa3398dd6ceda6e6199f034ccf4c024694fd29385e6cb351`**. Segundo critic fresh/read-only **PASS**, corrección, privacidad, atomicidad, lifecycle y alcance validados por inspección; no ejecutó Git/checks/inferencia. Resultados completos leídos, consultas/reviews cerradas; ninguna sustitución de proveedor/modelo.
- Cierre **2026-11-03, 22:00 UTC**: criterios cumplidos; plan/README/progreso cerrados. Verificación precommit **PASS**: solo **6 rutas propias**, diffs sin whitespace, hash fuente intacto, plan cambia exclusivamente checkbox 02.3 + nota y primer pendiente 03.1, sin índice/no rastreados; AGENTS/config/dependencias/locks/corpus/CLI/API/frontend intactos, identidad Git existente disponible, HEAD/origin todavía iguales antes del commit. Guardar seis rutas explícitas en commit local y comprobar árbol limpio tras crearlo. **Sin push ni 03.1.**

**Fuentes/límites:** <https://docs.ollama.com/api/embed.md> documenta truncate true por defecto, false rechaza exceso de contexto; <https://ollama.com/library/embeddinggemma> requiere Ollama >=0.11.10. Se inspeccionó el código instalado de integración 0.10.0/SDK 0.6.3. Una ruta documental inicial de integración devolvió 404; no era un fallo de la API local. Extensión aislada depende de clientes privados de la integración fijada, cubierta por regresiones; no hay tokenizador descargado ni estimación exacta antes de enviar. Timeout HTTPX por fase/inactividad, no deadline del lote. Se confía en servidor local; sin cota de cuerpo HTTP/RAM para lotes arbitrarios. Sin promesa de GPU, calidad semántica/recuperación, benchmark, persistencia/manifest, embeddings de todo el corpus, índice, RAG, generación ni MCP. No se modificaron pesos/Ollama/drivers/configuración global.

## Decisiones y bloqueos

**Sin bloqueos para 02.3.** Embeddings locales completados como API Python, dimensión medida y validada, checks y revisión independiente PASS. Aplicación aún sin índice, consultas RAG ni MCP. Próximo ID: **03.1**, no iniciado y pendiente de autorización.

No se modificaron Ollama, modelos, drivers, configuración global ni perfiles del usuario durante las tareas de implementación anteriores. Publicación separada autorizada por el usuario el 2026-11-03 tras 02.2: repositorio privado `https://github.com/paablobs/docvernia`, rama master publicada hasta `18c50a0` y origin configurado. En 02.3 solo commit local, sin nuevo push.

## Registro

- 2026-11-01 — 00.1 completada, commit `05602af`: espacio de trabajo, plan y continuidad guardados; Git inicializado e inspeccionado, sin remotos. La comparación del plan contra el original verificó que el único cambio era marcar 00.1; tres archivos guardados; árbol limpio tras el commit.
- 2026-11-01 — 00.2 iniciada con intención guardada antes de comprobar el entorno. Preflight y selección documental realizados; **no completada por uv ausente**. Herramientas, endpoints, modelos, digests, restricciones y fuentes documentados arriba. Cambios limitados al plan y a PROGRESS.md. En ese punto se detuvo sin iniciar 00.3; quedó guardado en `7b550f1` para retomar 00.2.
- 2026-11-01 — 00.2 reanudada por autorización explícita para instalar uv. Intención guardada antes de instalar; uv y uvx 0.13.6 instalados en ámbito del usuario, versiones y Python existente comprobados, resto del preflight reconciliado. Bloqueo resuelto y 00.2 completada; cambios limitados al plan y a PROGRESS.md. Se detuvo sin iniciar 00.3; commit `d0d48b0`.
- 2026-11-01 — 00.3 iniciada tras reconciliar el estado y guardar intención. Esqueletos backend/frontend, locks, ignore, scripts y README mínimo creados; imports/13 tests/lint/typecheck/build y smoke React real PASS. Plan y progreso actualizados; commit `ff05e79`. Se detuvo sin iniciar 01.1, sin bloqueos.
- 2026-11-01 — 01.1 iniciada con intención guardada tras reconciliar `ff05e79`. Settings, rutas/defaults/validación, .env.example y adaptadores locales explícitos implementados; 76 tests y checks/build PASS. Consulta arquitectónica y revisión independiente completadas. Plan/progreso cerrados, commit `39817b8`. Se detuvo sin iniciar 01.2, sin bloqueos.
- 2026-11-01 — 01.2 iniciada con intención guardada tras reconciliar `39817b8`. Corpus sintético Brisal 0.4 de 10 Markdown, código/bilingüismo, 8 preguntas demo respondibles y 4 ausentes guardados; enlaces, sintaxis, revisión independiente y checks/76 tests PASS. README/plan/progreso actualizados, commit `21cbb69`. Se detuvo sin iniciar 01.3, sin bloqueos.
- 2026-11-01 — 01.3 iniciada con intención guardada tras reconciliar `21cbb69`. Doctor solo metadatos, errores seguros, simulaciones y éxito Ollama real desde 3 cwd PASS; 137 tests y lint/typecheck/build/wheel/sdist PASS. Consulta arquitectónica y revisión independiente completadas. README/plan/progreso cerrados, commit `2b66649`. Se detuvo sin iniciar 02.1, sin bloqueos.
- 2026-11-01 — 02.1 iniciada con intención guardada tras reconciliar `2b66649`. Lectura Markdown acotada y anclada en descriptores, filtros/UTF-8, reportes de omisiones y errores seguros guardados; carrera detectada en pruebas corregida en producto sin debilitar la prueba. 63 pruebas nuevas y suite completa/200 tests, lint/typecheck/build/wheel/sdist PASS; corpus público exacto desde 3 cwd y revisión independiente PASS. README/plan/progreso cerrados, commit `00e4e63`. Se detuvo sin iniciar 02.2; próximo ID en ese momento **02.2**, sin bloqueos.
- 2026-11-03 — 02.2 iniciada con intención guardada tras reconciliar `00e4e63`. Chunking puro, secciones/fences, overlap, hashes/IDs y coordenadas originales guardados; 107 pruebas nuevas/307 totales y checks/build/wheel/sdist PASS. Corpus público 10 documentos/37 secciones/87 chunks idénticos desde 3 cwd. Hallazgo de regex cuadrática corregido con regresión real; critic y verifier finales PASS. README/plan/progreso cerrados, commit `18c50a0`. Se detuvo sin iniciar 02.3; próximo ID en ese momento **02.3**, sin bloqueos.
- 2026-11-03 — 02.3 iniciada con intención guardada tras reconciliar `18c50a0`/origin limpio. Servicio explícito local con truncate false, timeout, validación raw/cardinalidad/dimensión atómica y lifecycle guardado; 120 pruebas nuevas/427 totales y lint/typecheck/build/wheel/sdist PASS. Texto y query reales midieron 768 dimensiones sin hardcodear ni descargar modelos. Hallazgo de parseo de errores SDK corregido con 20 regresiones; critic final PASS. README/plan/progreso cerrados, commit local identificado por asunto arriba. Se detiene sin iniciar 03.1; próximo ID **03.1**, sin bloqueos; sin push.
