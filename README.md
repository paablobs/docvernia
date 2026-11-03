# Docvernia

Asistente local de documentación Markdown, **en construcción**. Estado actual:
configuración local tipada, corpus ficticio, diagnóstico Ollama, lectura segura
Markdown y chunking con procedencia (02.2), sin embeddings, indexación, consultas
RAG ni herramientas MCP.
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
modelos, escanea documentos ni aplica límites por sí misma. El corpus público por
defecto está en `examples/docs/`; `read_corpus()` ya aplica los límites de lectura,
y las etapas futuras de API aplicarán el límite de preguntas.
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

## Descubrimiento y lectura segura (02.1)

Solo API Python interna, **sin comando `index` ni endpoint nuevo**:

```bash
uv run --locked --project backend python - <<'PY'
import json
from docvernia.config import load_settings
from docvernia.corpus import CorpusError, read_corpus

try:
    result = read_corpus(load_settings())
except CorpusError as error:
    raise SystemExit(f"{error.code}: {error}")
print(len(result.documents), "documentos;", result.total_bytes, "bytes")
for document in result.documents:
    print(json.dumps(document.path, ensure_ascii=True), document.size_bytes)
PY
```

`read_corpus(Settings)` lee recursivamente solo archivos regulares `.md` (extensión
sin distinguir mayúsculas) bajo el `DOCS_DIR` resuelto elegido por el operador,
incluso si está fuera del checkout. Devuelve dataclasses congeladas y tuplas:
`documents` (`path` relativo POSIX, `text` original y `size_bytes`), `skipped`
(`path`, `reason`), `files_seen` y `total_bytes`. Orden estable por ruta; nunca
publica paths absolutos ni interpreta enlaces, instrucciones, comandos o URLs de
los documentos. No usa LlamaIndex, red, Ollama ni crea directorios/índices.

- UTF-8 estricto, sin reemplazar bytes inválidos; rechaza NUL binario. Conserva
  literalmente BOM, Unicode y saltos CRLF/LF para procedencia futura, sin chunking,
  hashes, IDs ni normalización.
- Omisiones explícitas: `symlink` (interno, externo o roto), `not_regular` (FIFO,
  etc.), `not_markdown`, `excluded_directory` y `empty`. Directorios excluidos por
  nombre exacto: `.git`, `node_modules`, `.venv`, `index`, `indexes`, `.chroma`;
  no se recorren sus descendientes. `INDEX_DIR` ya es disjunto por Settings. No se
  excluye indiscriminadamente `data` ni todos los directorios ocultos.
- Vacíos o solo blancos (ignorando BOM únicamente al comprobar vacío) se informan
  como `empty`, pero consumen contador de archivos y bytes originales. Un corpus
  sin documentos útiles devuelve resultado vacío; no supone índice válido.
  Una raíz inexistente/inaccesible sí falla, sin crearla.
- Aplica `MAX_FILES`, `MAX_FILE_BYTES` y `MAX_TOTAL_BYTES` **sin truncar ni devolver
  un corpus parcial**. Comprueba tamaños antes de abrir y lee como máximo el menor
  presupuesto de bytes restante más 1 byte de detección. También limita el escaneo
  a **10000 entradas** (incluye omisiones, no descendientes excluidos) y profundidad
  **64** (raíz nivel 0); guardas conservadoras del módulo, no variables nuevas.
- Cualquier error de lectura, límite, UTF-8/NUL o cambio detectado aborta toda la
  llamada. `CorpusError.code`: `READ_ERROR`, `UNSAFE_PATH`, `CORPUS_CHANGED`,
  `INVALID_PATH`, `INVALID_UTF8`, `INVALID_CONTENT`, `FILE_COUNT_LIMIT`,
  `FILE_SIZE_LIMIT`, `TOTAL_SIZE_LIMIT`, `SCAN_LIMIT` o `DEPTH_LIMIT`. Revisar
  permisos/ruta, corregir el documento o ajustar límites y reintentar con corpus
  estable; no hay fallback silencioso. El mensaje usa ruta relativa escapada,
  sin cuerpos ni excepciones crudas del sistema.

**Seguridad y límites (Linux/WSL2):** raíz abierta componente a componente desde
`/`; recorrido/aperturas mediante descriptores de directorio y `O_NOFOLLOW`, nunca
rutas arbitrarias de una petición. `O_NONBLOCK` evita quedar bloqueado si un
archivo se sustituye por FIFO. Se comprueban tipo, identidad, tamaño, mtime/ctime y
cierres de descriptores; los Markdown con múltiples hardlinks se rechazan de forma
conservadora. Los symlinks escritos en la configuración ya fueron resueltos por
Settings: ese destino es la raíz autorizada, no la escritura original del path.

Mantener el corpus **estable durante la lectura**. Esto no es un snapshot
transaccional ni un sandbox frente al propietario hostil del filesystem, bind
mounts o administradores; los descriptores anclan identidades originales, no una
vinculación eterna con el pathname. Detectar cambios habituales no garantiza una
vista simultánea de todos los archivos. Las pruebas de carreras son deterministas,
sin sleeps; no prueban seguridad frente a un kernel/administrador comprometido.

## Secciones y chunks con procedencia (02.2)

Transformación Python en memoria de los `SourceDocument` ya leídos; no reabre
archivos, escribe índices, instancia modelos ni ejecuta su contenido:

```bash
uv run --locked --project backend python - <<'PY'
from docvernia.chunking import chunk_document
from docvernia.config import load_settings
from docvernia.corpus import read_corpus

corpus = read_corpus(load_settings())
documents = tuple(chunk_document(source) for source in corpus.documents)
print(len(documents), "documentos;", sum(len(d.chunks) for d in documents), "chunks")
for source, result in zip(corpus.documents, documents, strict=True):
    for chunk in result.chunks:
        assert chunk.text == source.text[chunk.start_offset:chunk.end_offset]
PY
```

- **Subset Markdown explícito:** ATX de 1–6 `#` con separador, hasta 3 espacios de
  indentación, y Setext de una línea (solo la inmediatamente anterior al underline).
  Preámbulo sin encabezado es una sección propia. Encabezados repetidos conservan
  ocurrencias separadas; el título documental es el primer heading no vacío o el
  nombre de archivo sin extensión. No es un parser CommonMark completo: no analiza
  containers anidados, HTML ni Setext multilínea como una sola cabecera.
- Fences de backticks o tildes con cierre del mismo carácter y longitud suficiente
  ocultan encabezados interiores; sin cierre continúan hasta EOF. Si la fence cabe
  en el máximo, permanece íntegra en cada chunk que la incluya. Si es mayor, se
  divide por líneas y, si una línea tampoco cabe, por puntos de código Unicode.
  **No** se añaden cierres, cabeceras ni otro texto sintético; fragmentos de código
  largos pueden quedar sin fence equilibrada. Se pueden separar grafemas, pero
  nunca un carácter UTF-8 ni la pareja CRLF.
- `ChunkingConfig()` fija objetivo **350**, máximo **400** y overlap **hasta 50**.
  Se usa la aproximación offline conservadora `utf8-bytes-v1`: `estimated_tokens`
  es **el número de bytes UTF-8**, no tokens medidos de qwen3/embeddinggemma. Suele
  sobreestimar mucho y generar fragmentos reales más cortos; no es garantía universal
  del tokenizer ni incluye tokens especiales/prompt. Evita descargas y tokenizadores
  globales implícitos. No se ha medido aún la dimensión de embedding.
- Cores disjuntos cubren cada sección; se agrupan preferentemente líneas hasta el
  objetivo, permitiendo una línea/fence indivisible de hasta el máximo. Se antepone
  overlap del chunk anterior, **sin cruzar sección**, limitado también por espacio
  hasta el máximo y progreso estricto. Prefiere líneas completas; si no cabe una,
  puede empezar en mitad de una línea para aplicar overlap también a prosa normal,
  sin cortar fences protegidas ni CRLF. `overlap_tokens` registra la cantidad real
  (0–50 por defecto); límites, fences y secciones pequeñas pueden reducirla a cero.
  Secciones pequeñas y finales pueden producir chunks menores de 300 unidades.
- Dataclasses congeladas/tuplas: `ChunkedDocument` con ruta, título, tamaño, hash,
  ID, fingerprint de configuración, `sections` y `chunks`. Cada chunk conserva
  `path`, `heading`, `section_index`, IDs, hash del fragmento y texto literal.
  `start_offset`/`end_offset` son índices de caracteres Python **[inicio, fin)**;
  `core_start_offset` permite reconstruir el original sin duplicar overlap.
  `start_line`/`end_line` son líneas físicas CRLF/LF/CR **1-based inclusivas** que
  contienen el fragmento, no necesariamente líneas completas. U+2028/VT no suman
  líneas. BOM, Unicode, espacios y terminadores originales no se normalizan.
- `content_hash` documental y de chunk: SHA-256 de sus bytes UTF-8 exactos.
  `document_id`: `doc_` + SHA-256 de ruta POSIX relativa canónica, identidad dentro
  del corpus, sin raíz absoluta. `chunk_id`: `chk_` + SHA-256 de JSON versionado con
  fingerprint de algoritmo/estimador/presupuestos, documento, ocurrencia/heading,
  offsets y hash del fragmento. No depende de cwd, orden de entrada, mtime ni hash
  aleatorio de Python. Renombrar, cambiar configuración o desplazar offsets puede
  cambiar IDs; no se promete estabilidad ante ediciones arbitrarias. No incluye el
  hash de todo el documento: un cambio posterior no invalida prefijos idénticos.

La API rechaza rutas no canónicas, UTF-8/NUL/tamaños inválidos y presupuestos no
enteros o sin progreso (`4 <= target <= max`, `0 <= overlap < target`). Entrada
vacía directa produce cero chunks; blancos directos no se descartan. Guardas del
módulo: **10000 secciones y 10000 chunks por documento**, con `ValueError`
`SECTION_LIMIT`/`CHUNK_LIMIT` explícito y sin resultado parcial; piezas/cores se
recorren como iteradores. No son variables de entorno ni garantía de RAM para
acumular documentos ilimitados. En el flujo normal `read_corpus()` ya aplica sus
límites y omite vacíos con motivo explícito. No existe persistencia,
comando `index` ni endpoint de chunking; integración e inferencia siguen pendientes.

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
