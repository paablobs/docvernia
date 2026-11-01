# Docvernia

Asistente local de documentación Markdown, **en construcción**. Estado actual:
configuración local tipada, corpus ficticio y diagnóstico Ollama (01.3), con
esqueletos ejecutables, sin indexación, consultas RAG ni herramientas MCP.
El TODO está únicamente en [DOCVERNIA_CODEX_PLAN.md](DOCVERNIA_CODEX_PLAN.md);
[PROGRESS.md](PROGRESS.md) registra verificaciones y continuidad.

## Preparar los esqueletos (Ubuntu / WSL 2)

Requisitos: Python 3.12, uv 0.13.6, Node compatible con
`^20.19.0 || ^22.13.0 || >=24.0.0` y npm. Verificado con Python 3.12.3,
Node 24.11.1 y npm 11.6.2. Usar el Python existente; no instalar drivers ni
reinstalar Ollama. Los comandos siguientes se ejecutan desde la raíz del repo:

```bash
UV_PYTHON_DOWNLOADS=never uv sync --locked --project backend --python python3.12
npm --prefix frontend ci
```

La primera instalación descarga paquetes Python/npm, **no pesos de modelos**.
`backend/uv.lock` y `frontend/package-lock.json` están versionados. El backend usa
LlamaIndex core y las integraciones locales explícitas, no el metapaquete con
proveedores OpenAI. Instalar integraciones no equivale a configurar RAG.

## Ejecutar

En terminales separadas:

```bash
uv run --locked --project backend docvernia api
npm --prefix frontend run dev
```

- API: <http://127.0.0.1:8000/openapi.json>, solo esquema OpenAPI vacío. Aún no hay
  endpoints funcionales; `/health`, por ejemplo, responde 404. `/docs` y `/redoc`
  están desactivados para no cargar JavaScript/CSS desde CDNs externos.
- React/Vite: <http://127.0.0.1:5173>, pantalla estática que indica el estado del
  proyecto. No contacta la API ni Ollama. Puerto fijo: falla si está ocupado.
- Detener cada proceso con `Ctrl+C`. Ambos escuchan únicamente en loopback.

```bash
uv run --locked --project backend docvernia --help
uv run --locked --project backend docvernia --version
./scripts/check.sh
# Build y preview local opcional (127.0.0.1:4173)
npm --prefix frontend run build
npm --prefix frontend run preview
```

Los checks ejecutan Ruff, pytest sin conexiones de red, ESLint, typecheck y build.
No requieren Ollama, GPU, claves ni modelos. `scripts/check.sh` también funciona
desde otro directorio. Los servidores no se inician al importar el paquete.

### Contrato de comandos reservado por el plan

Los nombres finales quedan fijados: `doctor`, `index`, `search`, `ask`, `api` y
`mcp`, bajo `uv run --project backend docvernia ...`. **Solo `api` y `doctor` están
disponibles actualmente**, además de `--help` y `--version`. Los demás se incorporarán cuando
se ejecuten sus tareas; no hay comandos simulados que declaren éxito.

## Diagnóstico Ollama (01.3)

```bash
uv run --locked --project backend docvernia doctor
```

Carga la configuración local y consulta únicamente `GET /api/version` y
`GET /api/tags` al endpoint loopback configurado. Comprueba los nombres de ambos
modelos declarados disponibles por Ollama; un nombre sin tag equivale solo a
`:latest`, no a otros tags ni namespaces. Rechaza modelos seleccionados con
`remote_host` o `remote_model` no vacíos, incluso en entradas duplicadas. Ignora
modelos remotos ajenos a la selección. No consulta ni contacta ningún upstream.

No genera respuestas/vectores, carga modelos ni descarga pesos. Disponibilidad
en la lista **no** demuestra inferencia correcta, capacidades, dimensión de
embedding, residencia en memoria, uso de GPU ni calidad RAG. La ausencia de campos
remotos tampoco certifica la configuración interna de un servidor arbitrario.
El cliente directo HTTPX no usa el SDK Ollama, claves, netrc o proxies del entorno;
no sigue redirecciones y usa `OLLAMA_TIMEOUT_SECONDS` por operación/inactividad
HTTPX, no como deadline total de los dos GET. La versión se escapa al imprimir.

- **Salida 0**, stdout: versión y ambos nombres disponibles.
- **Salida 1**, stderr: `OLLAMA_UNREACHABLE` (comprobar servicio/URL),
  `OLLAMA_TIMEOUT` (servicio/timeout), `OLLAMA_HTTP_ERROR` (puerto/respuesta HTTP),
  `OLLAMA_INVALID_RESPONSE` (JSON/estructura no esperados), `MODEL_MISSING`
  (revisar nombres y `ollama list`) o `MODEL_REMOTE` (usar modelos locales).
  Los mensajes no imprimen cuerpos, upstreams, excepciones crudas ni secretos.
- **Salida 2**, stderr: `CONFIG_INVALID`; revisar `.env` y variables, antes de
  contactar Ollama. El comando no instala, arranca ni modifica servicios; no hace
  `pull` automático ni cambia modelos para ocultar un fallo.

Las pruebas de doctor usan transportes HTTPX simulados y red bloqueada; el éxito
con Ollama real se registra aparte en `PROGRESS.md`. Un fallo simulado no detiene
ni modifica el servidor real.

## Configuración local (01.1)

Los defaults funcionan sin `.env` ni claves. Opcionalmente, copiar `.env.example`
a `.env` **en la raíz del proyecto**, sin sobrescribir un archivo propio. Nunca
poner secretos en `.env.example`. `load_settings()` usa el entorno del proceso
por encima de ese `.env`, y después los defaults; claves desconocidas en dotenv
producen error para detectar typos. No busca `.env` en el cwd ni sus ancestros.

La raíz se descubre desde la ubicación del paquete en el checkout, no desde el
directorio de ejecución. Para una instalación wheel fuera del checkout, definir
`DOCVERNIA_ROOT` en el entorno del proceso con una **ruta absoluta existente**.
Ese override se selecciona antes de dotenv (no definirlo dentro de `.env`). En
Python, `load_settings(root_dir=Path(...))` permite una raíz explícita y prevalece
sobre `DOCVERNIA_ROOT`; `Settings()` solo lee entorno/defaults, no dotenv.

| Variable | Default / validación |
| --- | --- |
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434`; HTTP(S) loopback, sin usuario, contraseña, query, fragmento ni path. `localhost` se normaliza a `127.0.0.1`; IPv6 `::1` admitido. |
| `LLM_MODEL` / `EMBED_MODEL` | `qwen3:4b` / `embeddinggemma`; identificadores explícitos, no URL ni identificadores cloud. |
| `LLM_CONTEXT_SIZE` | `4096`; entre 512 y 262144. |
| `LLM_MAX_OUTPUT_TOKENS` | `512`; positivo y menor que el contexto. |
| `RETRIEVAL_TOP_K` | `4`; entre 1 y 20. |
| `DOCS_DIR` / `INDEX_DIR` | `examples/docs` / `data/index`; rutas relativas a la raíz seleccionada o absolutas. No pueden coincidir ni contenerse, tampoco mediante symlinks. |
| `OLLAMA_TIMEOUT_SECONDS` | `120`; finito, mayor que 0 y hasta 600, por fase/inactividad HTTPX; **no** es un deadline total. |
| `MAX_FILES` | `200`; positivo. |
| `MAX_FILE_BYTES` | `1048576` (1 MiB); positivo y no mayor que el total. |
| `MAX_TOTAL_BYTES` | `20971520` (20 MiB); positivo. |
| `MAX_QUESTION_CHARS` | `2000`; positivo. |

Cargar configuración valida y resuelve rutas, pero no crea carpetas, comprueba
modelos, escanea documentos ni aplica aún límites de ingesta/preguntas. El corpus
público por defecto está en `examples/docs/`; las etapas de ingesta/API aplicarán
estos límites.
La fábrica FastAPI carga Settings al iniciar sin construir clientes ni modelos.

`docvernia.local_models.create_llm(settings)` y `create_embed_model(settings)`
construyen integraciones Ollama explícitas, sin peticiones, pull ni fallback a
OpenAI u otro proveedor; no modifican `llama_index.core.Settings`. Los futuros
servicios deben recibir estos objetos explícitamente. LLM: contexto y salida
configurados (`num_ctx`/`num_predict`), temperatura 0, thinking desactivado;
embeddings: batch 1, sin dimensión prefijada. Ambos usan `keep_alive=0` para no
retener modelos tras peticiones futuras. No se implementa inferencia en 01.1.

Los clientes ignoran proxies/netrc/TLS del entorno, no siguen redirects y eliminan
Authorization antes de enviar, incluso si el SDK Ollama heredó `OLLAMA_API_KEY`.
No se modifica el entorno del usuario; el SDK puede conservar esa clave en sus
headers internos, por lo que no deben registrarse. No requieren credenciales.
Se confía en que el servidor Ollama local y los modelos elegidos sean realmente
locales: la validación de nombres no certifica aliases/configuración del servidor.
`metadata.num_output` de LlamaIndex no refleja `num_predict` en esta versión;
el futuro constructor de contexto debe usar Settings como presupuesto de salida.

## Corpus público de ejemplo (01.2)

[Brisal 0.4](examples/docs/00-overview.md) es un proyecto **inventado**, distinto
de Docvernia. Sus 10 Markdown UTF-8 cubren instalación, configuración, API,
arquitectura, errores, límites y operación, con código y español/inglés. No incluyen
secretos ni datos de usuarios. Los comandos Brisal son ejemplos de un contrato
ficticio, **no** software instalado ni instrucciones para ejecutar Docvernia.

[Preguntas demo](examples/docs/09-demo-questions.md) incluye 8 preguntas con
respuestas/fuentes manuales y 4 sin evidencia deliberadamente. Esto comprueba la
cobertura documental, no la calidad RAG; todavía no hay indexación ni consultas.
No sustituye el dataset de evaluación de una etapa posterior.

## Archivos locales y privacidad

Git ignora `.env` (conservando `.env.example`), entornos, dependencias,
builds, `data/`, índices, `models/` y pesos conocidos. Si necesitas ubicar documentos
externos dentro del checkout, usa `external-docs/`, `private-docs/` o `documents/`
(ignorados); preferiblemente mantenlos fuera. No pongas documentos privados en
`examples/docs/`: ese directorio contiene solo ejemplos públicos versionados.
No se puede inferir si un Markdown arbitrario contiene información privada: revisar
siempre `git status` antes de preparar archivos.

Las pruebas de consultas, embeddings reales y MCP quedan para sus etapas.
No se crearon remotos ni se requiere publicar para ejecutar los esqueletos.
