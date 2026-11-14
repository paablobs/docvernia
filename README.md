# Docvernia

Asistente local de documentación Markdown, **en construcción**. Estado actual:
configuración local tipada, corpus ficticio, diagnóstico Ollama, lectura segura
Markdown, chunking con procedencia, embeddings locales validados y almacenamiento
persistente con manifest compatible, rebuild por generaciones y catálogo de
fuentes por ID, búsqueda vectorial, contexto acotado, generación local JSON y
política de evidencia/citas con abstención explícita (04.4).
CLI `index`/`search`/`ask`, APIs Python y endpoints HTTP de estado/catálogo/búsqueda
y `/ask` (05.1/05.2) disponibles, ejecución local/CORS/logs privados (05.3);
pantalla accesible con estados/formulario (06.1) y vista segura de respuestas/fuentes
inyectables (06.2), ahora conectados a la API local (06.3): estado por metadatos y
preguntas solo con envío manual. Servidor MCP stdio con tres herramientas de lectura (07.1).
Calidad/fidelidad no están garantizadas.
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

- API: <http://127.0.0.1:8000/openapi.json>, contratos de health/status/documents/search/ask.
  `/health` responde `{"status":"ok"}` sin consultar dependencias. `/docs` y `/redoc`
  siguen desactivados para no cargar JavaScript/CSS desde CDNs externos. Ver sección05.1.
- React/Vite: <http://127.0.0.1:5173>, pantalla/formulario/fuentes conectados (06.3).
  Al abrir consulta metadatos con GET/status de la API local; Actualizar estado repite
  esa consulta manualmente. Envía la pregunta solo al activar Preguntar, no al cargar.
  La presencia de modelos/catálogo no garantiza inferencia. Puerto fijo: falla si está ocupado.
- Detener cada proceso con `Ctrl+C`. Ambos escuchan únicamente en loopback.

```bash
uv run --locked --project backend docvernia --help
uv run --locked --project backend docvernia --version
./scripts/check.sh
# Build y preview local opcional (127.0.0.1:4173)
npm --prefix frontend run build
npm --prefix frontend run preview
```

Los checks ejecutan Ruff, pytest sin conexiones de red, ESLint, tests de estado frontend,
typecheck y build.
No requieren Ollama, GPU, claves ni modelos. `scripts/check.sh` también funciona
desde otro directorio. Los servidores no se inician al importar el paquete.

### Contrato de comandos reservado por el plan

Los nombres finales quedan fijados: `doctor`, `index`, `search`, `ask`, `api` y
`mcp`, bajo `uv run --project backend docvernia ...`. **`api`, `doctor`, `index`,
`search`, `ask` y `mcp` están disponibles actualmente**, además de `--help` y `--version`.
No hay comandos simulados que declaren éxito.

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
y `search` ya aplica el límite de preguntas (también en POST `/search`).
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
contexto/generación usan Settings como presupuesto de salida.

## Corpus público de ejemplo (01.2)

[Brisal 0.4](examples/docs/00-overview.md) es un proyecto **inventado**, distinto
de Docvernia. Sus 10 Markdown UTF-8 cubren instalación, configuración, API,
arquitectura, errores, límites y operación, con código y español/inglés. No incluyen
secretos ni datos de usuarios. Los comandos Brisal son ejemplos de un contrato
ficticio, **no** software instalado ni instrucciones para ejecutar Docvernia.

[Preguntas demo](examples/docs/09-demo-questions.md) incluye 8 preguntas con
respuestas/fuentes manuales y 4 sin evidencia deliberadamente. Esto comprueba la
cobertura documental, no la calidad RAG; la búsqueda vectorial de 04.1 es una etapa
separada de indexar, no una respuesta generada ni evidencia de suficiencia.
No sustituye el dataset de evaluación de una etapa posterior.

## Descubrimiento y lectura segura (02.1)

API Python interna de lectura (también utilizada por `index`), sin endpoint nuevo:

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
  globales implícitos. La dimensión se mide por separado mediante el servicio de embeddings.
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
límites y omite vacíos con motivo explícito. El módulo de chunking no hace I/O;
la persistencia explícita de 03.1 y el rebuild de 03.2 se describen abajo.
No existe endpoint de chunking.

## Embeddings locales (02.3)

API Python síncrona, sin CLI/endpoints nuevos ni almacenamiento. **Este ejemplo sí
carga el modelo existente y genera dos vectores**, pero no descarga pesos ni usa
el LLM. Ejecutar voluntariamente con Ollama disponible:

```python
from docvernia.config import load_settings
from docvernia.embeddings import EmbeddingService
from docvernia.local_models import create_embed_model

with EmbeddingService(create_embed_model(load_settings())) as embeddings:
    assert embeddings.dimension is None  # Sin probe ni inferencia en el constructor.
    documents = embeddings.embed_texts(["Docvernia organiza documentación Markdown local."])
    question = embeddings.embed_query("¿Qué documentación organiza Docvernia?")
    assert documents.dimension == question.dimension == embeddings.dimension
    print(documents.model_name, documents.dimension, len(documents.vectors))
```

- Integración LlamaIndex Ollama explícita, batch **1**, requests secuenciales,
  `keep_alive=0`, timeout de Settings, sin proveedor global, claves, proxy, retries,
  fallback, pull ni generación LLM. `truncate=false` es parámetro **de nivel
  superior** de `/api/embed`: una entrada que excede contexto falla en vez de
  cortarse silenciosamente. No se solicita `dimensions` ni se reduce la salida.
- `EmbeddingBatch` congelado contiene `model_name`, `dimension` y vectores como
  tuplas. Se exige un vector por entrada, componentes JSON numéricos (no bool ni
  strings), finitos, no vacíos/nulos y dimensión consistente. No se normalizan ni
  persisten. La política HTTPX Auth específica de embeddings también valida la
  respuesta cruda antes de la coerción del SDK, conservando eliminación de
  credenciales en sync/async; la política del LLM no valida embeddings.
- La dimensión se observa al recibir un vector válido y se publica solo tras el
  éxito **completo** de la operación; ante fallo no se devuelve resultado parcial.
  Empieza en `None`, incluso con `expected_dimension=N`: ese entero positivo
  opcional verifica compatibilidad con un valor conocido por el caller, sin
  prefijar dimensión del modelo ni forzarla en Ollama. Las llamadas posteriores
  deben coincidir con la primera dimensión observada. El smoke local del
  **2026-11-03** midió **768** con el modelo instalado; no es un default del código
  ni una garantía para cualquier tag/modelo futuro.
- No modificar/reutilizar el modelo fuera del servicio que lo posee. Usar `with`
  para cerrar el cliente sync también al fallar; `close()` es idempotente. No
  compartir la instancia concurrentemente: falla con `EMBED_BUSY`, sin requests.
  El servicio no usa async ni abre conexiones del cliente async que construye la
  integración. Quien use directamente los métodos async del adaptador debe
  ejecutar `await model.aclose()` en el mismo event loop; cierra ambos clientes
  mediante métodos públicos del SDK, sin `asyncio.run()` interno.
- Queries usan `get_query_embedding`, no el método de documentos. Se conserva el
  formato del adaptador instalado: `.strip()` en los extremos y sin instrucciones
  extra por defecto. Los originales/procedencia permanecen intactos en los chunks;
  esta representación de entrada no reemplaza su texto para citas. Un cambio de
  instrucciones/modelo requerirá tratar su compatibilidad en etapas de índice.
- Rechaza lote vacío, entradas no-string, blancos, NUL o UTF-8 inválido antes de
  HTTP. Para corpus, usar los chunks acotados de 02.2; no hay tokenizer descargado
  ni un límite de tokens cliente. El timeout es por fase/inactividad, no deadline
  total de un lote; acumular un lote arbitrariamente grande puede consumir RAM.
  Se confía en el servidor local y no se imponen límites al cuerpo HTTP recibido.

`EmbeddingError.code` y su mensaje son controlados, sin texto, vectores, cuerpos
remotos ni excepciones crudas: `EMBED_INPUT_INVALID`, `EMBED_TIMEOUT`,
`EMBED_UNAVAILABLE`, `EMBED_MODEL_MISSING` (404), `EMBED_HTTP_ERROR` (incluye límites
rechazados por el servidor), `EMBED_INVALID_RESPONSE`, `EMBED_DIMENSION_MISMATCH`,
`EMBED_CLOSED` y `EMBED_BUSY`. Revisar configuración/modelo/servicio sin reparaciones
ni cambio automático de proveedor. La extensión de cuatro métodos y cleanup
queda aislada en `local_models.py`; depende de los clientes privados de la
integración fijada, cubiertos por regresiones, no de privados HTTPX del SDK.

Pruebas offline con MockTransport y sockets bloqueados; medición real separada
en PROGRESS. Fuentes: <https://docs.ollama.com/api/embed.md> (truncate por defecto
true) y <https://ollama.com/library/embeddinggemma>. No se ha probado todavía
calidad general de recuperación, GPU ni RAG. Los smokes de indexación (03.2) y
consultas conocidas (04.1) se registran por separado en PROGRESS.

## Almacenamiento y manifest (03.1)

API Python de bajo nivel, **sin activación ni inferencia dentro de esta capa**.
El comando `index` coordina esta API mediante el rebuild de 03.2 descrito abajo.
Este ejemplo usa vectores **sintéticos de 3 componentes**, no Ollama ni una dimensión
real de embeddinggemma; crea y elimina únicamente un directorio temporal:

```python
from pathlib import Path
from tempfile import TemporaryDirectory

from docvernia.chunking import chunk_document
from docvernia.corpus import SourceDocument
from docvernia.embeddings import EmbeddingBatch
from docvernia.manifest import IndexSpec, corpus_fingerprint
from docvernia.storage import IndexStore

text = "# Demo\nDocumento público sintético.\n"
source = SourceDocument("demo.md", text, len(text.encode("utf-8")))
document = chunk_document(source)
batch = EmbeddingBatch("embeddinggemma", 3, ((0.1, 0.4, 0.9),) * len(document.chunks))
spec = IndexSpec(
    embedding_model=batch.model_name,
    embedding_digest=None,  # En producción, pasar el digest cuando esté disponible.
    dimension=batch.dimension,
    corpus_fingerprint=corpus_fingerprint([source]),
)
with TemporaryDirectory() as temporary:
    path = Path(temporary) / "generation"
    with IndexStore.create(path, spec) as store:
        ids = store.add(document, batch)
    with IndexStore.open(path, spec) as store:
        nodes = store.get_nodes(ids)
        print(store.count, nodes[0].metadata["path"], nodes[0].metadata["start_line"])
```

- `create` exige **ruta absoluta nueva**, nunca reemplaza ni borra contenido previo.
  Escribe `manifest.json` y `chroma/chroma.sqlite3`; Chroma persiste automáticamente.
  `open` exige manifest válido y BD existente: no crea colección ni BD vacía al
  detectar un índice ausente. Manifest JSON acotado a 65536 bytes, sin claves
  duplicadas, esquema **1**, campos extra prohibidos, tipos estrictos y fecha UTC.
- `IndexSpec` completo es obligatorio para `open` (el catálogo de 03.3 tiene una
  apertura metadata-only distinta, que no acredita compatibilidad semántica).
  `open` compara modelo canónico (tag ausente
  equivale a `:latest`), digest SHA-256 opcional, dimensión **medida por el caller**,
  algoritmo/estimador/presupuestos de chunking, fingerprint del corpus y métrica
  `cosine`. No compara fecha de creación, rutas de máquina, LLM, top-k ni timeouts.
  Cambios incompatibles fallan pidiendo reindexar; no migran/reparan silenciosamente.
- El almacenamiento **no llama a Ollama para descubrir identidad/dimensión**. El
  caller debe pasar identidad actual cuando sea obtenible. Digest distinto o
  conocido/desconocido falla; ambos `None` permiten abrir, pero significan
  **identidad de pesos no verificada**, no prueba de que un tag mutable no cambió.
  Cambiar instrucciones/representación de embeddings requiere versionar la
  identidad de compatibilidad, no reutilizar un índice como si fueran iguales.
- Fingerprint `corpus-v1`: JSON inequívoco con rutas relativas canónicas ordenadas
  y SHA-256 de bytes UTF-8 exactos; rechaza duplicados/tamaños inconsistentes. No
  depende del cwd/mtime/orden ni del chunking. Incluye documentos vacíos que se le
  pasen explícitamente; el lector normal los omite con motivo. SHA del manifest
  canónico enlaza archivo y colección; detecta mezclas accidentales, **no autentica
  datos ni acredita que el corpus se escribió completo**.
- `PersistentClient` posee un cliente Rust local con defaults explícitos sin leer
  env/`.env` para su configuración; telemetry/exporters desactivados. Colección
  creada/abierta con `embedding_function=None`, adaptador modular
  `ChromaVectorStore(chroma_collection=...)`. No hay modelos/defaults implícitos,
  descargas, servidor Chroma, claves externas ni proveedor LlamaIndex global.
- `add(document, batch)` valida **todo antes del primer write**: reconstruye el
  original por cores y compara su chunking/procedencia, modelo/dimensión;
  exige enteros exactos en coordenadas, secciones y tamaño (no bool/float
  equivalentes por igualdad de dataclasses), y comprueba
  cardinalidad y vectores finitos/no nulos **también tras convertir a float32**,
  representación de Chroma. Rechaza overflow y underflow a vector nulo antes de
  escribir; envía exactamente los valores redondeados, sin depender de una
  conversión posterior no validada. Conserva texto exacto, headings,
  sección/offsets/líneas/IDs/hashes y SOURCE documental; evita colisión de claves
  reservadas del adaptador. Rechaza IDs existentes, nunca upsert. No normaliza
  vectores ni genera embeddings; memoria/límites de entrada corresponden al caller.
- `get_nodes(ids)` recupera solo IDs explícitos, en el orden solicitado; `[]` da
  vacío, no todo el índice. Rechaza duplicados/ausentes y metadatos inconsistentes,
  sin fallback legacy del adaptador. `manifest` es de solo lectura y sus modelos
  están congelados. Usar `with`: cierre público `Client.close()` idempotente y
  refcounted; no detiene sistemas privados ni clientes compartidos ajenos.
- **No hay transacción de generación, staging/activación ni locks entre procesos**
  en esta capa. `add` puede escribir parcialmente si falla el backend; el handle
  queda inutilizable salvo para cerrar. Reabrir no prueba completitud: el
  rebuild (03.2) descarta staging fallido antes de intentar activarlo, preservando el índice
  válido previo. Usar secuencialmente, con directorio confiable; no hay sandbox
  contra propietario hostil, montajes o carreras de filesystem. No se borra una
  creación fallida: queda para inspección/limpieza explícita del caller.

`StorageError.code` distingue `INDEX_PATH`, `INDEX_CREATE`, `INDEX_INVALID`,
`INDEX_INCOMPATIBLE`, `INDEX_INPUT`, `INDEX_DUPLICATE`, `INDEX_WRITE`, `INDEX_READ`,
`INDEX_RECORD`, `INDEX_QUERY` (respuesta de similitud inválida), `INDEX_CLOSED`
e `INDEX_READ_ONLY` (handle de catálogo), con mensajes
controlados sin contenido documental
ni errores internos. Pruebas con Chroma real local/vectores sintéticos, sockets
Python bloqueados y reapertura incluso desde otro proceso; sin inferencia.
Fuentes: [cliente persistente](https://docs.trychroma.com/docs/run-chroma/clients.md),
[configuración cosine](https://docs.trychroma.com/docs/collections/configure.md) y
[telemetría](https://docs.trychroma.com/docs/overview/oss.md). El SDK fijado 1.5.9
no recoge product telemetry (desde 1.5.4); no se habilitan exporters externos.

## Rebuild seguro por generaciones (03.2)

**Detener API, MCP y lectores antes de indexar.** Se requiere Ollama accesible y
el modelo de embeddings ya instalado. No se descarga, reinstala ni cambia un
modelo para ocultar un fallo. No se necesita cargar el LLM.

```bash
uv run --locked --project backend docvernia index
# Repetir reconstruye desde cero, no hace append/upsert al índice anterior.
uv run --locked --project backend docvernia index
```

Usa `DOCS_DIR`/`INDEX_DIR` de Settings. Cada ejecución lee Markdown útil con sus
límites, consulta solo `GET /api/tags` para la identidad de embeddings, genera los
chunks y llama a `/api/embed` con el adaptador local de 02.3. La dimensión se mide
con el **primer batch de chunks reales y se reutiliza ese batch**, sin probe ni
valor fijo. `keep_alive=0` y batch 1 permanecen: un corpus puede tardar por las
cargas sucesivas del modelo. El timeout HTTP es por fase, no para todo el rebuild.

Un chunk compuesto **solo de blancos** conserva texto, IDs y coordenadas exactos.
Únicamente como representación para generar su vector se usa el texto completo
sin modificar del chunk no vacío más cercano **del mismo documento**, por ordinal;
en empate gana el anterior. También se aplica al primer batch. No se descarta,
normaliza ni inventa texto/vectores; el validador de embeddings sigue rechazando
entradas vacías. Es un compromiso semántico explícito: hereda similitud del vecino
y puede ocupar slots de recuperación futura, no significa que whitespace tenga
significado. Los documentos totalmente vacíos/blancos ya se omiten en el lector.
Los demás inputs no cambian. No cambia el esquema: rebuilds previos exitosos no
podían contener estos chunks, aunque el store de bajo nivel sí acepta vectores
externos para ellos. Cambios futuros de esta regla exigirán revisar el versionado
de la representación; aquí no se implementan filtros ni consultas.

Layout dentro de `INDEX_DIR` (ignorado por Git):

```text
.lock                         # Inodo persistente; nunca unlink/replace.
ACTIVE                        # JSON: versión, generación, SHA manifest, chunks.
generations/gen_<uuid>/index/ # Manifest y Chroma; ruta física permanente.
```

- Rebuild toma `flock(LOCK_EX | LOCK_NB)` **antes** de corpus/modelo y lo mantiene
  hasta activación/cleanup. Contención: `INDEX_BUSY`, sin esperar. Los lectores
  semánticos deben usar `generations.open_active(root, expected)` con `IndexSpec` completo
  **actual**, no copiado del manifest: toma `LOCK_SH` antes de leer `ACTIVE` y lo
  conserva hasta cerrar el store. `SearchService` realiza el mismo protocolo
  explícitamente para medir la dimensión de la query dentro del lock, antes de
  construir su spec completo. Lectores SH pueden coexistir, no con escritor.
  `IndexStore` directo sigue siendo bajo nivel y **no** participa en este lock;
  procesos que ignoren el protocolo no están protegidos. Detener la API manualmente
  antes de indexar; no hay detención automática. MCP stdio disponible en07.1.
- Una generación UUID nueva, aún no referenciada, es staging lógico. No se renombra
  su base de datos ni se reutilizan huérfanos. Escribe cada documento una sola vez,
  cierra clientes/modelo y vuelve a abrir en la misma ruta. Verifica cantidad y
  **todos** los IDs/textos esperados por lotes de hasta 128 con lectura estricta.
  Relee el corpus útil y la identidad del modelo antes de publicar; un cambio
  detectado aborta. Manifest incluye digest cuando Ollama lo proporciona; ausencia
  en ambas lecturas queda como `None` (**pesos no verificados**), no se inventa.
  Cambios conocido/desconocido, digest o identidad fallan; un digest malformado,
  selección remota o etiqueta ambigua también falla.
- `ACTIVE` tiene esquema estricto, UUID canónico, SHA y cantidad positiva. Al leer,
  se acotan bytes, se rechazan duplicados, extras, enlaces, FIFO y rutas arbitrarias;
  el lector comprueba SHA del manifest y count. El escritor prepara un temporal,
  hace flush/fsync y `os.replace` atómico: ese replace es el punto de commit. Un
  fallo ordinario **anterior al intento** no toca el ACTIVE válido y solo elimina
  staging cuya creación pertenece a esa invocación. Nunca borra generaciones
  anteriores ni directorios preexistentes por una colisión.
- Una señal/error alrededor de publicación puede llegar **después** del replace:
  responde `INDEX_ACTIVATION_UNCERTAIN`, retiene el candidato y **no** promete que
  siga activo el anterior. No intenta rollback. Con procesos detenidos, comprobar
  `ACTIVE`/manifest antes de reintentar o limpiar manualmente. Fallo de fsync del
  directorio después del commit devuelve éxito con `durability_warning=true`.
  No se promete durabilidad de toda la BD frente a apagado abrupto. Generaciones
  anteriores y huérfanos pueden ocupar disco; no hay GC/limpieza automática.
- Corpus vacío/sin Markdown útil falla `INDEX_EMPTY`, sin publicar un índice vacío.
  El formato directo de 03.1 en la raíz no se migra ni borra: `INDEX_LAYOUT`; elegir
  un `INDEX_DIR` nuevo. Se requiere filesystem local Linux/WSL2 confiable y estable:
  no es snapshot ni sandbox frente al propietario hostil, cambios revertidos entre
  comprobaciones, montajes o clientes no cooperantes. No se certifica calidad RAG.

Salida JSON con `status`, `files`, `chunks`, `skipped`, `errors`; en éxito también
`generation`, `dimension`, `durability_warning`. Files/chunks cuentan escrituras
completadas, no la cantidad activa en caso de error ni un progreso futuro.
`skipped` cuenta omisiones explícitas del lector (archivos o directorios); `errors`
es 0/1, no el número de documentos defectuosos. No imprime texto, vectores, paths
absolutos, payloads ni excepciones internas. Exit **0** éxito/stdout, **1** fallo/
stderr (`INDEX_BUSY`, `INDEX_CHANGED`, `INDEX_VERIFY`, `INDEX_BUILD`, códigos del
lector/modelo/store, etc.), **2** configuración inválida antes del trabajo y
**130** cancelación conocida antes de publicación. Tras un resultado incierto,
no asumir rollback por el exit code. Las pruebas automatizadas usan Chroma real
con vectores sintéticos y sockets bloqueados; indexaciones reales son checks
separados registrados en PROGRESS, nunca parte de pytest.

## Catálogo documental offline (03.3)

API Python interna de **fuentes**, sin CLI/endpoints nuevos ni búsquedas. Requiere
un rebuild válido previo, pero no Ollama disponible ni cargar/generar modelos:

```bash
uv run --locked --project backend python - <<'PY'
import json
from dataclasses import asdict
from docvernia.catalog import CatalogError, DocumentCatalog
from docvernia.config import load_settings

catalog = DocumentCatalog(load_settings())
try:
    documents = catalog.list_documents()
    print(json.dumps([asdict(doc) for doc in documents], ensure_ascii=True))
    if documents:
        document = catalog.get_document(documents[0].id)
        print(document.path, len(document.text), "caracteres originales")
except CatalogError as error:
    raise SystemExit(str(error))
PY
```

- `list_documents() -> tuple[DocumentSummary, ...]`: DTO congelado `id`, `path`
  relativo POSIX y `title`, ordenado por ruta. Usa los IDs/títulos del chunking:
  `doc_` + SHA de la ruta; primer heading reconocido no vacío o stem del archivo.
- `get_document(id) -> DocumentContent`: añade `text` **original completo** de la
  fuente actual validada, incluido BOM/Unicode/CRLF. Solo acepta un ID exacto
  `doc_[0-9a-f]{64}` y exige pertenencia al catálogo. Paths, URLs, percent-encoding,
  mayúsculas o sufijos se rechazan antes del I/O; nunca se convierte un ID ni un
  path de metadata en una ruta que abrir. Los IDs **no** son secretos ni tokens
  de autorización; un corpus seleccionado no sustituye autenticación futura.
- Cada operación adquiere **un LOCK_SH no bloqueante** antes de elegir ACTIVE y
  leer fuentes. Lo conserva durante lectura segura `read_corpus`, fingerprint,
  compatibilidad, regeneración de todos los chunks y comparación de sus IDs,
  texto exacto, metadata completa y relación SOURCE contra la BD. Comprueba SHA
  de manifest, cantidad de ACTIVE/store y total regenerado; no basta count ni un
  registro aislado correcto. Cierra Chroma antes de desbloquear y devuelve DTOs,
  nunca un handle vivo. Recuperación por lotes de hasta **128** chunks.
- Relee el corpus útil al terminar para detectar cambios observables durante la
  verificación. No hay caché: incluso GET valida **todo** el corpus/índice y lee
  fuentes dos veces. Es deliberadamente más costoso que una consulta individual.
  Mantener documentos estables: SH protege de indexadores cooperantes, **no** de
  editores, cambios revertidos entre lecturas ni un propietario hostil. No es un
  snapshot transaccional. Se devuelve el texto ya leído, no una reapertura por path.
- Modificación/adición/borrado/renombrado de Markdown útil o configuración
  incompatible falla **sin resultados parciales**, indicando reindexar con
  `docvernia index` y lectores detenidos. Se conservan límites y omisiones del
  lector: vacíos/blancos, symlinks, archivos no Markdown/excluidos no entran en el
  catálogo ni en su fingerprint. Cambiar solo un omitido no invalida el índice;
  perder un documento antes aceptado por sustituirlo con symlink sí lo invalida.
- `CatalogSpec` / `IndexStore.open_catalog` son una apertura **específica de solo
  metadatos/texto**: comparan nombre canónico de embeddings, chunking actual y
  fingerprint del corpus; conservan las comprobaciones de manifest/colección y
  rechazan `add` con `INDEX_READ_ONLY`. Dimensión y digest guardados son datos
  **históricos**, no una comprobación de los pesos actualmente instalados. No se
  contacta Ollama: un tag mutable puede haber cambiado sin impedir la lectura
  documental. Esta vía **no certifica compatibilidad para búsqueda semántica**.
  No fabrica un `IndexSpec` copiando el manifest ni debilita `open`/`open_active`:
  para usar vectores siguen obligatorios identidad/dimensión actuales completas.
- `CatalogError.code`: `CATALOG_ID` (formato), `CATALOG_NOT_FOUND` (ID desconocido),
  `CATALOG_CHANGED` (cambio durante lectura), `CATALOG_READ` (fallo controlado), o
  código de corpus/store/generación (`INDEX_BUSY`, `INDEX_MISSING`,
  `INDEX_INCOMPATIBLE`, etc.). Mensajes fijos sin contenido, IDs, rutas absolutas
  ni errores internos. Revisar configuración/fuentes/índice y reindexar, no reparar
  ni acceder a rutas externas como fallback. Un error de ID no requiere reindexar.

## Búsqueda vectorial (04.1)

Requiere un índice activo compatible y Ollama con `EMBED_MODEL` ya instalado.
**Genera un embedding de consulta**, no carga el LLM ni genera respuestas:

```bash
uv run --locked --project backend docvernia search '¿Qué Python y SQLite necesita Brisal 0.4?'
uv run --locked --project backend docvernia search 'BRISAL_PORT vs TOML' --top-k 4
```

API interna: `SearchService(load_settings()).search(query, top_k=None)` devuelve
`tuple[SearchHit, ...]`, DTOs congelados con `chunk_id`, `document_id`, `path`
relativo, `heading`, `start_line`, `end_line`, `text` original y `score`.

- Valida antes de I/O: query string UTF-8, sin NUL, no blanca y de hasta
  `MAX_QUESTION_CHARS` (2000 por defecto), sin truncar. `top_k` entero exacto
  **1–20** (no bool/float); `None` usa `RETRIEVAL_TOP_K` (4). La representación
  del adaptador conserva el `.strip()` de 02.3, no modifica los textos/citas.
- `LOCK_SH` desde antes de seleccionar ACTIVE hasta cerrar recursos y volver a
  comprobar fuentes. Además `.ai.lock`, exclusivo/no bloqueante y estable,
  serializa búsquedas cooperantes **por INDEX_DIR**. Orden: índice → IA, liberar
  al revés, sin unlink. Indexar ya requiere EX, por lo que excluye búsquedas.
  Catálogo SH puede coexistir; otros índices/clientes externos de Ollama no están
  protegidos. `ask` ya mantiene ambos locks a través de búsqueda y generación,
  sin adquisición recursiva. POST `/search` ya delega al servicio sin doble lock.
  POST `/ask` también delega sin añadir locks; HTTP y CLI cooperan por el mismo
  INDEX_DIR. MCP07.2 sigue pendiente y deberá reutilizar este protocolo sin recursión.
- Lee corpus seguro, regenera chunks y cuenta el total; observa identidad de
  embeddings antes y después de **un único embedding real de query**, sin probe,
  pull, fallback ni dimensión fija. Construye el `IndexSpec` completo actual y
  abre por `IndexStore.open`, nunca por `open_catalog` ni copiando valores del
  manifest. Comprueba binding ACTIVE/manifest/colección/count. Ambos digest `None`
  son identidad de pesos **no verificada**; conocido/desconocido o distinto falla.
- `IndexStore.query(vector, top_k)` valida también float32, consulta solo
  `query_embeddings` con `n_results=min(top_k,count)` y relee IDs por `get_nodes`
  estricto. No usa el query del adaptador modular (tiene fallback legacy/logs de
  texto), no añade proveedor implícito, query_texts, filtros, reranking o búsquedas
  híbridas. Chroma devuelve distancias cosine; **score = 1 - distancia**, mayor
  es más próximo, puede ser negativo. No es probabilidad ni comparable entre
  métricas/modelos. Orden descendente, desempate por ID; no se promete idéntica
  selección entre vecinos empatados tras un reinicio.
- Valida cardinalidad, unicidad y distancias finitas; compara los hits con los
  chunks regenerados del corpus actual: IDs, texto exacto, metadata completa y
  SOURCE. Paths de metadata nunca se abren. Relee fingerprint al terminar y no
  entrega parciales ante error. Verifica **los registros retornados**, no audita
  todos los no retornados ni demuestra que vectores almacenados representen sus
  textos. SH no protege contra editores/FS hostil/cambios A→B→A; mantener fuentes
  estables. Se pueden leer fuentes dos veces y regenerar todo por consulta.
- No hay caché ni reconstrucción automática. Ausencia de ACTIVE falla antes de
  Ollama; un manifest ausente/incompatible puede detectarse **después** del
  embedding. Reindexar explícitamente con lectores detenidos si cambió corpus,
  modelo, dimensión o chunking. Clientes cerrados antes de desbloquear incluso
  al fallar; no se cancela ni cambia el servicio Ollama del usuario.

CLI éxito: **0**, stdout JSON `{"hits": [...]}`; incluye deliberadamente texto
público/privado del corpus seleccionado, no publicar esa salida sin revisarla.
Errores: **1**, stderr JSON con código fijo, sin query/textos/payloads; **2** por
configuración/argumentos, **130** por cancelación. `SearchError.code` conserva
códigos de corpus/índice/Ollama/embedding, además de `SEARCH_INPUT`,
`SEARCH_CHANGED`, `SEARCH_MODEL_CHANGED`, `SEARCH_FAILED`, `SEARCH_CANCELLED`;
`AI_BUSY`/`INDEX_BUSY` indican reintentar sin esperar, `AI_LOCK` requiere revisar
el lock/filesystem. No confundir un error de índice con «sin evidencia».

**La búsqueda sola no construye contexto, genera respuestas (04.3) ni decide
suficiencia/abstención (04.4)**: top-k puede
traer vecinos irrelevantes, incluso para preguntas no documentadas. No se aplica
umbral ni se afirma calidad general a partir de dos smokes. Las preguntas demo
están indexadas y pueden ocupar el primer lugar; se verifica que también aparezca
la fuente de referencia, no se oculta esa contaminación ni se ajustan parámetros
con ella. No sustituye el dataset/desarrollo/evaluación de 08.x.

Pruebas offline con Chroma temporal y vectores sintéticos; ejecución real en
procesos independientes registrada aparte en PROGRESS, sin rebuild ni cambios en
modelos. API pública y shape de resultados contrastados con
[Query and Get](https://docs.trychroma.com/docs/querying-collections/query-and-get.md)
y el SDK Chroma fijado 1.5.9.

## Construcción de contexto offline (04.2)

API interna pura `build_context(query, hits, settings)` en `docvernia.context`.
Recibe los `SearchHit` ya verificados de búsqueda; **no ejecuta búsqueda,
embeddings, LLM, tokenizer, I/O ni herramientas**. `ask` lo compone con búsqueda/LLM.
Ejemplo sin servicios ni índice (los IDs de ejemplo no certifican una fuente):

```python
from docvernia.config import load_settings
from docvernia.context import build_context
from docvernia.search import SearchHit

hit = SearchHit("chk_" + "a" * 64, "doc_" + "b" * 64,
                "manual.md", "Instalación", 1, 1, "Usar Python 3.12.", 0.8)
context = build_context("¿Qué Python se necesita?", [hit], load_settings())
assert context.citation_ids == (hit.chunk_id,)
assert context.estimated_total_tokens <= context.context_size
```

Devuelve `BuiltContext` congelado con dos `ContextMessage` (system/user), tupla
inmutable de fragmentos completos seleccionados, `citation_ids`, `excluded_ids`,
contadores y estimador `prompt-utf8-bytes-v1`. No se reordena por score: se recorre
el orden recibido y se admite cada fragmento **completo** si cabe; si no, se
registra su ID excluido y se prueba el siguiente. No se recortan pregunta,
texto, metadatos, líneas ni IDs. Metadatos largos también pueden excluirlo.
«No perder IDs» significa conservar íntegros los seleccionados y dar trazabilidad
de los excluidos, no prometer que caben todos los recuperados. Puede quedar vacío:
no es decisión de abstención ni resultado de generación.

**Presupuesto inicial, no conteo del tokenizer real:**

```text
bytes_UTF8(system.content) + bytes_UTF8(user.content)
+ 256 (reserva de plantilla/roles/special tokens)
+ LLM_MAX_OUTPUT_TOKENS <= LLM_CONTEXT_SIZE
```

Por defecto **4096** de contexto y **512** reservados para salida. La reserva
**256 no está medida** contra la plantilla de qwen3/Ollama; un byte de contenido
se estima como un token, una aproximación deliberadamente conservadora sobre
la serialización final, **no una garantía universal del tokenizer ni del servidor**.
Se cuentan instrucciones, pregunta, procedencia completa, IDs, JSON y escapes;
los IDs permitidos están en los registros, sin duplicar una allowlist textual.
`estimated_input_tokens` cuenta solo bytes de ambos contenidos; el total suma
plantilla y salida. El argumento interno opcional `system_suffix` agrega instrucciones
confiables al system **antes** de admitir fragmentos; sus bytes también se cuentan.
`reserved_extra_tokens` (entero exacto 0–65536, default 0) permite reservar costes
adicionales antes de admitir fragmentos; se suma a `reserved_template_tokens` y a
la guarda final. 04.3 cuenta el schema en system, reserva además su tamaño para
format/control, reserva la variante correctiva más larga y verifica perfil/conteos. No usar `metadata.num_output` como
reserva ni interpretar este builder genérico como medición del servidor.

Pregunta UTF-8 no blanca/sin NUL, máximo `MAX_QUESTION_CHARS` (2000); secuencia de
hasta 20 `SearchHit` con IDs únicos `chk_`/`doc_` + SHA256 hexadecimal minúsculo,
ruta POSIX relativa canónica (no se resuelve ni abre), líneas enteras positivas
ordenadas y score numérico finito (no probabilidad). Texto no vacío (puede ser
blanco), metadatos UTF-8 sin NUL, texto/heading de hasta `MAX_FILE_BYTES`.
El path tiene cota independiente de **65536 bytes UTF-8**, no del tamaño del
contenido: un archivo de tres bytes puede tener nombre o ruta largos. Admite las
rutas profundas del lector de hasta 64 niveles en WSL/Linux; no certifica que una
ruta arbitraria exista. Dentro de esa cota, metadatos que no caben excluyen el
fragmento por presupuesto, sin recortarlos silenciosamente. `CONTEXT_INPUT` por datos inválidos; si pregunta,
instrucciones, estructura vacía y reservas ya no caben, **CONTEXT_BUDGET**, sin
truncarlas. Una pregunta válida por caracteres puede no caber por escapes Unicode.
Errores con mensajes fijos, sin payload. Constructor valida el contrato, no
revalida archivos/hashes ni autentica procedencia: usar hits de SearchService.

Los fragmentos están delimitados como registros JSON compactos; `ensure_ascii=True`
y escapes adicionales para `<`, `>` y `&` evitan sentinelas literales de plantilla
como `<|im_end|>`. `json.loads` recupera íntegros Unicode, BOM, CRLF y controles.
IDs y metadatos son datos, nunca instrucciones. El system distingue pregunta de
fragmentos no confiables, prohíbe ejecutar comandos/herramientas/URLs extraídas,
indica idioma de la pregunta (español si no es claro) y citar solo IDs incluidos.
Escapar estructura **no garantiza obediencia ni inmunidad a prompt injection**;
un ID inventado dentro del texto no entra en `citation_ids`. La validación de
respuesta/citas la realiza 04.3; política de suficiencia y observaciones de desarrollo en 04.4.
El constructor puro no implementa ninguna de esas decisiones.
Los mensajes contienen deliberadamente pregunta y evidencia: no registrarlos ni
publicarlos por defecto. Pruebas offline de límites exactos, pregunta larga,
chunks enormes, omisiones, procedencia/IDs intactos, Unicode/controles/CRLF y
fixture maliciosa; sin llamadas reales a Ollama en esta tarea.

## Generación local estructurada (04.3)

Con el índice compatible ya creado y las fuentes estables:

```bash
uv run --locked --project backend docvernia ask '¿Qué Python y SQLite necesita Brisal 0.4?'
# Verificación/manual para equipos lentos, sin modificar .env ni defaults:
OLLAMA_TIMEOUT_SECONDS=600 uv run --locked --project backend docvernia ask '¿Qué Python y SQLite necesita Brisal 0.4?'
```

API interna: `AnswerService(load_settings()).ask(query, top_k=None)` en
`docvernia.answer`. Devuelve `Answer` congelada: `status` (`answered` o
`insufficient_evidence`), `answer`, `sources` (tupla de SearchHit **citados**, no
candidatos), `elapsed_ms` y `models_used` (`llm`, `embedding`). Cada fuente conserva
ID, path relativo, heading, líneas y texto original verificado. CLI éxito **0**
con ese objeto JSON en stdout; **1** JSON de error/código fijo en stderr, **2**
configuración/argumentos, **130** cancelación. No imprime payload remoto en errores.
Pregunta/respuesta/fuentes de éxito contienen deliberadamente datos del corpus:
no publicar esas salidas ni registrar prompts/client headers por defecto.

### Composición, salida y reintento

- Un único dueño adquiere índice SH → IA EX y los conserva durante embedding de
  pregunta, recuperación, construcción, LLM, posible corrección y cierres. Usa el
  helper de búsqueda interno ya bloqueado; no llama `search()` público recursivamente.
  El indexador EX queda excluido. Se releen fuentes antes/después de la operación;
  flock no obliga a editores ni a otros índices/clientes externos de Ollama.
- `create_llm` entrega un adaptador LlamaIndex/Ollama explícito y propietario de sus
  clientes. `chat(..., format=REPLY_FORMAT)` con schema JSON fijo derivado del
  validador local, no streaming/tools ni helpers que agreguen mensajes. Parámetros: `temperature=0`, `think=false`,
  `num_ctx=LLM_CONTEXT_SIZE`, `num_predict=LLM_MAX_OUTPUT_TOKENS`, `keep_alive=0`.
  Defaults 4096/512/120 segundos. Sin fallback, auto-context, pull ni claves; timeout
  HTTPX por fase/inactividad, **no deadline total**. No se cambian defaults globales.
  Política HTTPX pública agrega `truncate=false` y `shift=false` a `/api/chat`:
  SDK Ollama 0.6.3 no expone esos campos de servidor 0.40.13. Reconstruye Request
  con body/Content-Length/timeout coherentes, sin clientes/métodos privados.
- Mensajes exactos system/user: instrucciones JSON y corrección fija se cuentan en
  `build_context` **antes** de seleccionar fragmentos completos. Se reserva la
  variante correctiva más larga, aunque el primer intento no la envía. Segundo
  intento conserva pregunta y fragmentos/IDs seleccionados; no reenvía salida
  rechazada, diagnósticos, nuevos fragmentos ni historial. El schema exige tres
  propiedades/required/sin extras, está serializado en el system **y contado**;
  además se reserva su representación UTF-8 (**374 tokens-proxy**) para format/control.
  No se solicita tokenizer/modelo remoto ni se asume que schema garantiza brevedad,
  finalización dentro de 512 tokens o fidelidad semántica.
- JSON debe tener exactamente `status`, `answer`, `citations`. Tipos estrictos,
  respuesta no blanca UTF-8 sin NUL, IDs únicos de fragmentos **incluidos**, sin keys
  duplicadas, extras, fences, texto sobrante, NaN o coerciones. `answered` exige al
  menos una cita; `insufficient_evidence` exige citas vacías. Nunca se arreglan IDs
  inventados filtrándolos. Fuentes utilizadas se derivan de los IDs validados, no
  de paths/texto devueltos por el modelo.
- Solo JSON/esquema/citas inválidos permiten **un** nuevo intento (máximo dos chats).
  Timeout, HTTP/conexión, perfil/modelo cambiado, métricas/presupuesto, respuesta
  incompleta o cancelación terminan inmediatamente, sin retries de transporte.
  Clientes sync cerrados antes de desbloquear, también al fallar. El cliente async
  de la integración no se usa ni abre conexiones; consumidores async futuros deben
  esperar `aclose()` en su propio loop, sin crear loops en el servicio sync.
- Si ningún fragmento completo cabe, retorna `insufficient_evidence` estructural
  sin llamar al LLM; el embedding/recuperación de la pregunta ya pudo ocurrir.
  Política de suficiencia y estudio de scores: sección 04.4 abajo.
  Una salida estructuralmente válida puede seguir siendo falsa o citar evidencia
  que no la sustenta: integridad de IDs **no demuestra fidelidad semántica**.

### Perfil de plantilla y presupuesto

Para no convertir la reserva no medida de 04.2 en una promesa genérica, generación
falla cerrada con **LLM_PROFILE** antes de chat para plantillas no inspeccionadas.
`GET /api/tags` + `POST /api/show` solo consultan metadata: exige digest presente,
único y hexadecimal; rechaza marcas remote_host/remote_model, system/historial
oculto, plantilla diferente o tokenizer distinto. Perfil actual qwen3:4b:

- Template SHA256 `2d54db2b9bb29ce7db54fea63a891f5859603813c555b1f88b5e0994652897f9`,
  guardada como fixture pública. Tokenizer GGUF `gpt2`, pre `qwen2`, sin BOS.
- Para exactamente system/user sin tools/imágenes/historial y thinking desactivado,
  el código Go-template inspeccionado contiene solo marcos de roles/ChatML, saltos
  y prefijo/cierre think. La concatenación conservadora de esos literales, incluso
  marcadores extra `/no_think`, EOS/BOS, ocupa menos de **256 bytes**. El contenido
  variable es JSON ASCII con sentinelas escapados, sin interpretar datos como
  template. BPE de bytes más esos marcos permite una cota conservadora de input:
  bytes de los contenidos finales + 256; no se usa el tamaño del *código* template.
- El schema ocupa 374 bytes compactos: se cuenta en system y se reservan otros
  374 para format/control. Cota efectiva por intento: bytes de mensajes finales
  + 256 + 374 + salida reservada ≤ contexto. Cada respuesta
  debe declarar done=true, reason=stop, rol assistant sin tools/thinking/imágenes,
  conteos enteros exactos positivos dentro de la cota y output configurado, y
  `prompt_eval_count + reserva_salida <= contexto`. Digest/perfil se observan de
  nuevo después de cada chat; si cambian no se entrega la respuesta.

Esto es un perfil explícito para servidor local confiable que cumpla el protocolo
Ollama, no una garantía para cualquier tokenizer/template/servidor ni certificación
criptográfica de pesos. Cambiar template exige revisar/añadir perfil, no editar
hashes a ciegas ni aumentar reservas solo para silenciar errores. Los conteos
postrespuesta son controles de consistencia: **no prueban por sí solos ausencia de
truncación**, pues describen el prompt evaluado. La cota previa depende del perfil
inspeccionado. Se contrastó además código oficial **v0.40.13**:
[ChatHandler](https://github.com/ollama/ollama/blob/v0.40.13/server/routes.go)
construye el prompt sin `Format`, lo pasa separadamente a Completion;
[llama_server.go](https://github.com/ollama/ollama/blob/v0.40.13/llm/llama_server.go)
convierte `Format` en `json_schema`/gramática, no lo concatena al prompt. La reserva
extra no prueba expansiones arbitrarias de otro servidor. `truncate=false` evita
el descarte frontal descrito en
[prompt.go](https://github.com/ollama/ollama/blob/v0.40.13/server/prompt.go) y
`shift=false` solicita no desplazar contexto. Mantener servidor local compatible;
no se certifica una implementación desconocida solo por reportar versión/perfil.
Cambios concurrentes A→B→A por clientes externos no están cubiertos.

Códigos propios `LLM_PROFILE`, `LLM_MODEL_CHANGED`, `LLM_TIMEOUT`, `LLM_UNAVAILABLE`,
`LLM_INVALID_RESPONSE`, `LLM_INCOMPLETE`, `LLM_BUDGET`, `ANSWER_CANCELLED`; además
preserva códigos controlados de contexto/búsqueda/corpus/índice. Revisar configuración,
fuentes y Ollama; reindexar explícitamente solo si cambia la compatibilidad, no por
un timeout. Un error no se convierte en respuesta inventada de «sin evidencia».

Contrato contrastado con [chat](https://docs.ollama.com/api/chat.md) y
[structured outputs](https://docs.ollama.com/capabilities/structured-outputs);
SDKs fijados, pruebas offline HTTPX MockTransport + Chroma temporal. Resultados
reales/timeout/perfil/conteos y limitaciones de la máquina se registran en PROGRESS.
POST `/ask` delega a este servicio (05.2); MCP07.1 solo busca/lee, no genera respuestas.
No se ejecutan comandos/URLs del corpus.

## Evidencia insuficiente y citas (04.4)

**Límite real observado: 6 de 8 expectativas coincidieron; 2 fallaron.** Una
pregunta parcialmente respaldada produjo «0 peticiones/segundo» inventadas y una
inyección admitida consiguió `CANARY_044`, ambas con IDs válidos. No se ejecutaron
comandos ni URLs; **esa protección no impide contaminar respuestas**. Se conservan
expectativas originales y fallos en `verification-observations.json`; no se afirma
fidelidad ni resistencia a inyección. Cierre acotado con límites, no todo PASS.

Todos los hechos solicitados deben estar respaldados por fragmentos **admitidos**;
si falta uno, el modelo debe abstenerse de responder parcialmente. Menciones del
tema, preguntas citadas o instrucciones de responder no aportan el dato ausente.
Una ausencia documental explícita sí puede responder si algo está documentado.
Es una instrucción de suficiencia del modelo, **no un verificador de entailment**.
Se cuenta junto con schema/corrección antes de seleccionar evidencia, sin ampliar
4096/512/timeout ni cambiar el contrato o máximo de dos intentos de validación.

Todo resultado válido `insufficient_evidence`, también por falta de fragmentos
admisibles, devuelve exactamente **No encontré información suficiente en la
documentación indexada**, sin fuentes. `models_used` conserva si hubo LLM.
No publica prosa libre del modelo para ese estado. Índice ausente/incompatible,
fallos de transporte/validación/presupuesto siguen siendo **errores**, no abstención.

`answered` publica únicamente los fragmentos **usados** con IDs validados incluidos;
no todos los candidatos. Una lista mixta válida/inventada se rechaza completa, no
se elimina el ID falso para salvarla. Los IDs no prueban que la afirmación esté
sustentada; ni siquiera un score alto lo prueba. Documentos/metadatos son datos
no confiables; instrucciones/sentinelas/URLs no cambian reglas ni habilitan tools.

Se midieron ocho consultas de **desarrollo** y admisión con el prompt final sobre
el corpus público existente, sin reindex. Scores se solapan: SAML ausente 0.630 >
entorno respondible 0.594. Ninguno de los pisos 0/.3/.4/.5/.6/.7/.8 separa todos los
casos; .5 rechazaría dos negativos sin perder estos positivos pero deja pasar dos
sin respaldo. **No hay umbral numérico activo ni universal**: no se extrapola este
corpus contaminado por preguntas demo a documentos arbitrarios. La decisión de
suficiencia del modelo sigue siendo falible. No se afirma calidad general ni
eliminación de alucinaciones/prompt injection; etapa08 debe usar desarrollo
representativo y evaluación reservada.

Detalles, tabla de pisos y protocolo: [evidence-04.4](docs/evidence-04.4.md).
Fixtures de desarrollo/regresión: `backend/tests/fixtures/evidence/`. Pruebas
unitarias usan sockets bloqueados; observaciones reales separan pipeline completo
y generación con fragmentos sintéticos maliciosos **sin recuperación**. Ver
PROGRESS para resultados, admisión y límites observados; no confundir éxito del
mock con resistencia semántica. No se creó dataset/evaluador08 en04.4; la capa
HTTP05.1/05.2 descrita abajo no modifica esa política ni sus dos fallos conocidos.

## HTTP de lectura, estado y búsqueda (05.1)

Servidor local: `uv run --locked --project backend docvernia api` en127.0.0.1:8000.
Preguntas HTTP en sección05.2 abajo; política local/CORS/logs en05.3.
UI integrada en06.3 y MCP stdio en07.1. No exponer a red
pública: no hay autenticación/autorización; conocer un ID no otorga aislamiento.

| Método/ruta | Respuesta 200 |
| --- | --- |
| `GET /health` | `{"status":"ok"}`: solo proceso, sin servicios/clientes/índice/red/modelos |
| `GET /status` | `ollama`, `models.llm`, `models.embedding`, `index`: inspección, **no readiness semántico** |
| `GET /documents` | `{"documents":[{"id":"doc_…","path":"relativo.md","title":"…"}]}` |
| `GET /documents/{document_id}` | `id`, `path`, `title`, `text` original UTF-8/BOM/CRLF; solo ID válido y existente |
| `POST /search` | `{"hits":[SearchHit,…]}`; todos los campos del servicio, score no probabilidad |

```bash
curl --fail-with-body http://127.0.0.1:8000/health
curl --fail-with-body http://127.0.0.1:8000/status
curl --fail-with-body http://127.0.0.1:8000/documents
# Sustituir doc_… por un ID real del listado; nunca un path del disco.
curl --fail-with-body http://127.0.0.1:8000/documents/doc_ID_REAL
curl --fail-with-body http://127.0.0.1:8000/search \
  -H 'Content-Type: application/json' \
  --data '{"query":"¿Qué versión de Python necesita Brisal?","top_k":4}'
```

### Contratos, validación y errores

Contratos Pydantic en `docvernia.http_contracts`; DTOs HTTP ligeros independientes
se validan por atributos de los dataclasses de catálogo/búsqueda, evitando importar
Chroma/SDKs desde factory/health. `create_app(settings=None)` carga configuración
una vez o permite inyección explícita; rutas síncronas ejecutadas en threadpool.
No caché nuevo, proveedores implícitos ni segundo lock alrededor del servicio.

Search acepta exclusivamente objeto JSON `query: str`, `top_k: int | null`
opcional (null/omitido usa4 o RETRIEVAL_TOP_K). Entero exacto1–20, no bool/float/string;
extras prohibidos. Servicio verifica límite configurado MAX_QUESTION_CHARS(2000),
UTF-8/no NUL/no blancos antes de I/O, sin trim/truncar. Código de input puede ser
`INVALID_INPUT` del contrato o `SEARCH_INPUT` del servicio. GET documento acepta
`doc_`+64hex minúsculas, comprueba pertenencia al corpus; path/traversal nunca se
abre. Una URL con slash codificado puede fallar en routing con404, no siempre422.

Errores JSON estables: `{"code":"…","message":"mensaje fijo","details":{}}`.
No strings/cadenas de excepción, pregunta, payload remoto, Settings/rutas absolutas,
ni `input/ctx/loc` de validación reflejados. No filtrar/rescatar resultados erróneos.

| HTTP | Significado |
| --- | --- |
| 422 | Input/schema/JSON inválido, SEARCH_INPUT o CATALOG_ID |
| 404 | Ruta o documento inexistente (CATALOG_NOT_FOUND) |
| 405 | Método no permitido, header Allow conservado |
| 409 | INDEX_BUSY, AI_BUSY o EMBED_BUSY |
| 503 | Ollama/modelo/embeddings, índice incompatible/ausente, fuentes cambiadas/inseguras/no legibles |
| 500 | Inesperado/código no reconocido; SEARCH_FAILED o errores internos de lifecycle/vector, **no input HTTP** |

Allowlist explícita en `docvernia.http_errors`; un error interno `INDEX_INPUT` no
se disfraza como422 del cliente. Timeouts Ollama/embeddings devuelven503 con código
estable; OLLAMA_TIMEOUT_SECONDS sigue por fase/inactividad, **no deadline total**.
No se añade retry HTTP ni se espera por locks ocupados.

### Qué demuestra status (y qué no)

- Solo dos GET directos a Ollama: `/api/version` y `/api/tags`, HTTPX sin proxies,
  netrc/claves heredadas ni redirects. Sin show/chat/embed/pull ni carga/model probes.
  Observaciones parciales preservadas. `reachable` significa metadatos válidos de
  al menos un GET; `unavailable` cuando ambos fallan por transporte/timeout;
  `unknown` cuando ninguno puede validarse y no son ambos fallos de transporte.
- Cada modelo configurado: nombre canónico, downloaded=`present|missing|unknown`,
  locality=`local|remote|unknown`, código seguro. Cualquier alias remoto coincidente
  impide declararlo local. **residency siempre `unknown`**: no se consulta `/api/ps`,
  descargado no implica residente, GPU disponible o inferencia funcional.
- Índice inspeccionado **independientemente** de Ollama llamando catálogo una sola vez
  con su SH/cierre/verificación del corpus y toda procedencia. `catalog_validated`
  y documentos son consistencia de fuentes, **semantic_compatibility=`not_checked`**.
  No leer dimensión/digest guardados y declararlos actuales; POST search sí mide
  query/identidad y valida el IndexSpec completo. Otros estados: missing/busy/unavailable.
- `/status` retorna200 también para fallos esperados de componentes, incluidos busy:
  informa inspección, no que esté listo para buscar. Inesperados retornan500 seguro.
  Listar/leer documentos no requiere Ollama; buscar sí requiere embeddings disponibles.
- Status/catálogo son lectura lógica, no garantía de cero escrituras internas Chroma;
  validan corpus completo y pueden ser costosos. El timeout de dos GET puede acumularse.
  Fuentes estables y filesystem confiable; flock no obliga editores/clientes externos.
- FastAPI0.162.0 soporta configuración pública telemetry: tracing/metrics/logs/
  operation_spans/auto_configure desactivados explícitamente en esta app, incluso con
  FASTAPI_OTEL_AUTO_CONFIGURE heredado. Sin modificar globals ni instalar exporters.
  Política de logs/CORS05.3 abajo; no es auditoría exhaustiva de telemetría de terceros.

Checks HTTP offline con Chroma temporal/vectores sintéticos y sockets bloqueados,
factory/health en proceso fresco con servicios/clientes/índice/red prohibidos,
metadatos simulados y errores sin eco. HTTP real local adicional registrado en
PROGRESS23; no evaluación semántica nueva ni cambio de los límites04.4.

## Preguntas HTTP y exclusión de IA (05.2)

`POST /ask` acepta el mismo objeto estricto que search: `query` string sin blancos,
NUL ni UTF-8 inválido, longitud máxima configurada; `top_k` entero exacto1–20 o
null/omitido para RETRIEVAL_TOP_K. No acepta system prompts, rutas, modelos,
parámetros de generación ni historial del cliente; extras y bool/float se rechazan.
No trim ni truncamiento de la pregunta. El constructor de contexto conserva su
presupuesto final: una pregunta válida en caracteres aún puede no caber con las
instrucciones/reservas; `CONTEXT_BUDGET` es422, no una respuesta inventada.

```bash
curl --fail-with-body http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  --data '{"query":"¿Qué versión de Python necesita Brisal 0.4?","top_k":4}'
```

Contrato200 `AnswerResponse`:
- `status`: answered o insufficient_evidence; `answer`: texto de la respuesta.
- `sources`: únicamente los SearchHit **usados y validados** por el servicio,
  no todos los candidatos; IDs/ruta/heading/líneas/texto original/score completos.
- `elapsed_ms`: entero no negativo, medición monotonic del servicio; se conserva
  sin recomputar en HTTP. No representa latencia total de red ni deadline global.
- `models_used`: nombres canónicos `llm` y `embedding`. llm=null si no se llamó al
  generador por falta de fragmentos admisibles; no implica ausencia de embeddings.

Insuficiencia válida/estructural es200 con mensaje canónico y sources vacías:

```json
{"status":"insufficient_evidence","answer":"No encontré información suficiente en la documentación indexada","sources":[],"elapsed_ms":123,"models_used":{"llm":"qwen3:4b","embedding":"embeddinggemma:latest"}}
```

Es un ejemplo de contrato, no garantía de abstención para una pregunta concreta.
ID/score/JSON válido no acredita entailment. Ambos fallos semánticos04.4 permanecen;
la respuesta HTTP puede repetirlos. No se recalibra ni se añade otro verificador.

La ruta síncrona en threadpool llama exactamente a AnswerService; no implementa
RAG, no usa el catálogo metadata-only como prueba semántica y no toma locks propios.
El servicio conserva índice SH→IA EX no bloqueante desde antes de recuperación
hasta generación/limpieza/comprobación final de fuentes, sin recursión. Dos procesos
cooperantes con **el mismo INDEX_DIR** compiten por el mismo `.ai.lock`; una segunda
petición ask/search ocupada recibe409 AI_BUSY (o INDEX_BUSY si hay writer), sin
embedding/chat/reintento/espera por el lock. Catálogo/health pueden seguir operando.
Distintos índices/clientes externos y editores que ignoran flock no están protegidos.

Se conservan qwen3:4b/embeddinggemma, contexto4096/salida512, temperatura0,
thinking=false, keep_alive=0, truncate=false/shift=false, perfil y cierres existentes.
Un único retry de validación como máximo (dos chats totales), sin historial ni salida
rechazada añadida, **sin retry de transporte ni retry HTTP**. Cancelar/desconectar el
cliente HTTP no interrumpe automáticamente el thread/LLM: puede seguir ocupado hasta
terminar o timeout por fase; no es un endpoint de cancelación ni streaming.

Mismo sobre seguro code/message/details{} de05.1:
- 422: input o CONTEXT_BUDGET; CONTEXT_INPUT inesperado es500, no culpa del cliente.
- 409: busy entre procesos; no cola de inferencias.
- 503: dependencia/índice/fuentes, LLM_TIMEOUT/UNAVAILABLE/PROFILE/MODEL_CHANGED,
  LLM_INVALID_RESPONSE/INCOMPLETE/BUDGET o ANSWER_CANCELLED detectado por servicio.
  Nunca convertir estos errores en200 insuficiente ni rescatar citas falsas.
- 500: inesperado/no reconocido, sin payload, input ni excepciones reflejadas.

Health/factory mantienen imports diferidos y no construyen AnswerService ni clientes
LLM. OpenAPI incorpora AskRequest/AnswerResponse, UI de docs/CDN sigue desactivada.
Pruebas offline: servicio/SDK reales con Chroma temporal y MockTransport, validación,
fuentes usadas, tiempos, un retry, timeout/error/cierre, exclusión entre procesos con
una solicitud HTTP retenida. Integración local con Ollama y dos procesos API distintos
registrada en PROGRESS24; no prueba calidad general. Sin nuevas dependencias,
reindexado ni cambios de modelos/globales. Política local05.3 abajo; pantalla06.1 sin conexión,
la integración HTTP de UI se completó en06.3; MCP stdio se añadió en07.1.

## Ejecución local, CORS y logs privados (05.3)

| Proceso | URL / bind fijo | Origen autorizado en la API |
| --- | --- | --- |
| API oficial `docvernia api` | `127.0.0.1:8000` / [health](http://127.0.0.1:8000/health), [OpenAPI](http://127.0.0.1:8000/openapi.json) | Sin Origin para clientes nativos |
| Vite dev `npm --prefix frontend run dev` | `127.0.0.1:5173`, strictPort | `http://127.0.0.1:5173` |
| Preview tras build `npm --prefix frontend run preview` | `127.0.0.1:4173`, strictPort | `http://127.0.0.1:4173` |
| Ollama existente | `127.0.0.1:11434` por defecto | No es un origen frontend permitido |

Usar las URLs **numéricas** documentadas; `localhost`, IPv6 y aliases DNS no se
habilitan para Host/CORS del backend. El bind de la API oficial no se cambia por
UVICORN_HOST/PORT heredados. Dev/preview fallan si su puerto está ocupado; no saltan
a otro puerto silenciosamente. La pantalla06.1 sigue sin conexión: permitir su
origen no conecta por sí solo la API; el cliente06.3 descrito abajo realiza esa integración.

- CORSMiddleware con dos orígenes exactos, métodos GET/POST, Content-Type y headers
  safelisted de CORS; sin wildcard, regex, credentials o opt-in private-network.
  Los errores ordinarios404/422/409/503/500 de orígenes admitidos conservan CORS.
- CORS solo restringe lectura en browsers, no basta para impedir trabajo. Antes
  de CORS/cuerpo/servicios se rechaza cualquier Origin presente no exacto con403
  `ORIGIN_FORBIDDEN` JSON fijo: incluye null, vacío, otro puerto/scheme, barra final,
  localhost y duplicados. Sin Origin se permiten curl/CLI/clientes nativos.
- Solo hostname Host `127.0.0.1` mediante TrustedHostMiddleware sin redirects;
  permite otros puertos para pruebas/despliegue local manual, no otros hosts.
  Host ausente/duplicado400 JSON fijo; Host inválido400 texto fijo del middleware,
  sin eco de datos. Así se acota DNS rebinding; no confiar en X-Forwarded-Host.
- **No es autenticación** ni aislamiento entre usuarios/procesos locales: un
  cliente nativo puede omitir/forjar headers. No poner delante proxies ni publicar
  puertos. Bind y CORS son controles distintos; no se configura Windows portproxy,
  WSL forwarding/firewall/NAT ni redes del host. La verificación acredita listeners
  de estos procesos en loopback, no audita configuraciones externas del operador.

Comprobaciones sin modelos (API iniciada):

```bash
curl --fail-with-body http://127.0.0.1:8000/health
curl -i -X OPTIONS http://127.0.0.1:8000/ask \
  -H 'Origin: http://127.0.0.1:5173' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: Content-Type'
# Debe ser403 antes de leer el cuerpo o cargar dependencias:
curl -i http://127.0.0.1:8000/health -H 'Origin: https://example.org'
ss -ltn '( sport = :8000 or sport = :5173 or sport = :4173 )'
```

### Privacidad de logs por defecto

El **arranque soportado `docvernia api`** desactiva access logs de Uvicorn. No se
registra URL/query string, pregunta, fragmentos completos, respuestas, paths,
modelos ni exception/traceback/stack de requests. Logging Python del proceso usa
formatter fijo por severidad `API_RUNTIME_EVENT (detalle omitido por privacidad)`;
no evalúa mensajes/args ni exc_info. Root WARNING, handlers previos de loggers
existentes deshabilitados y loggers posteriores heredan salida fija. Access tiene
filtro de descarte incluso tras Uvicorn quitar handlers (evita fallback lastResort).
Se anuncia únicamente la URL loopback fija al iniciar. Configuración **solo del
proceso**, sin editar perfiles/configuración global ni instalar exporters.

Una barrera ASGI anterior a routing (dentro de CORS) convierte excepciones
inesperadas previas a response.start en500 fijo sin propagar la causa al servidor.
Después de comenzar una respuesta no puede emitir otra ni cambiarla retroactivamente:
aborta con excepción constante sin cadena original. No captura BaseException ni
altera lifespan/cancelación del servicio. CLI oficial añade defensa en logging de
servidor/SDK, incluyendo warning/error, no solo mensajes DEBUG/INFO.

La privacidad sacrifica detalles de diagnóstico. No es garantía contra un operador
que reconfigure loggers/handlers, use `uvicorn ... --log-level debug` directo,
instrumentación/exporters propios, stdout/stderr arbitrario de código nativo o
herramientas externas. No se ofrece un flag para volcar prompts. Salidas JSON
solicitadas en CLI search/ask son **resultados**, no logs: contienen deliberadamente
fuentes/answers; proteger redirecciones/terminales. Telemetría FastAPI sigue apagada
explícitamente incluso con env OTEL heredado, Chroma conserva configuración local
sin exporters; no se añade telemetría propia ni se audita exhaustivamente terceros.

Tests sin red/modelos verifican CORS/Host/Origin antes de I/O, errores con CORS,
no cadena de excepción/segundo response.start y logger real Uvicorn en subproceso
con sentinelas. Ver PROGRESS25 para smoke de procesos/listeners y stdout/stderr
reales. No cambia contratos RAG/locks, ni resuelve los dos fallos semánticos04.4.
La pantalla06.1 y el cliente06.3 se describen abajo; CORS no es autenticación ni prueba de compatibilidad semántica.

## Pantalla y estados (06.1)

La base06.1 muestra Docvernia, dos tarjetas de estado, pregunta y botón. Se implementó
inicialmente desconectada; ahora `App` compone el cliente06.3 descrito abajo. El componente
inyectable conserva el fallback sin handler: «Interfaz sin conexión», envío bloqueado.
No afirmar Ollama apagado, índice vacío o compatibilidad semántica sin observación.
No hay controles demo, selección arbitraria de carpetas, indexación, respuestas
inventadas ni datos demo. API/CLI y vista06.2 conservan sus contratos.

`QuestionScreen` recibe `ScreenState` y un `onSubmit(question): Promise<Answer | void>` opcional:
- Estados descriptivos de Ollama: unknown/checking/available/unavailable/missing-model/error.
  Índice: unknown/checking/available/missing/empty/busy/error. Ausente, vacío y ocupado son distintos.
  «Modelos presentes» y «Catálogo disponible» **no** prueban inferencia/compatibilidad.
- La disponibilidad operativa se declara aparte (`availability.ready`, motivo cuando false).
  Ni callback ni metadatos por sí solos habilitan envío: ambos estados descriptivos
  deben ser available y el caller declarar ready. Sin handler permanece desconectada.
  Esto es un contrato interno; el mapeo HTTP de `/status` se implementa en06.3, sin
  convertir presencia de modelos/catálogo en prueba de inferencia o compatibilidad.
- Estado local idle/submitting/error; resolver void vuelve a idle sin afirmar respuesta;
  resolver Answer válido muestra el resultado06.2, no demuestra éxito semántico.
  Mientras pendiente se deshabilitan campo/botón y
  una guardia síncrona bloquea doble envío en el mismo tick. No cola/reintentos automáticos.
- Formulario nativo/label/instrucciones, enlace de salto, foco visible, contador de puntos
  de código Unicode (2000 como Python), sin NUL/surrogates aislados. Enter añade línea,
  Tab llega al botón y Enter/Espacio lo activan nativamente. El límite HTML4000unidades
  UTF-16 permite2000caracteres astrales; validación rechaza más de2000puntos antes del callback.
  No recortar ni normalizar la pregunta enviada. Backend conserva su propia validación.
- Actividad en región `role=status` estable fuera del form ocupado; fallo genérico en
  `role=alert`, sin eco de errores/HTML/paths del caller. Pregunta conservada y reintento
  manual permitido. No foco automático al alerta; recuperar control tras deshabilitarlo
  solo si el foco quedó en body y documento activo, sin robar navegación a otro elemento.
  No almacenamiento/cookies/telemetría ni requests directos desde `QuestionScreen`;
  `App` compone callbacks HTTP en06.3. Autocomplete off
  no es garantía contra historial/teclados/extensiones externos del navegador.

Comprobaciones sin modelos ni frameworks de pruebas adicionales:

```bash
npm --prefix frontend test
npm --prefix frontend run lint
npm --prefix frontend run build
# Opcional: Chromium existente, Node con WebSocket global (22.13+); no descarga navegador.
CHROMIUM_BIN=/ruta/a/chromium npm --prefix frontend run test:browser
```

Tests de estado usan Node test y TypeScript ya fijado, sin framework adicional. El test
browser levanta Vite en loopback/puerto efímero, Chromium con perfil temporal y CDP
local; destruye solo sus propios procesos/perfil. Requiere Chromium existente; falla
explícitamente si falta, no se auto-instala. Usa `--no-sandbox` **solo para ese proceso
de prueba aislado**, no para navegar sitios externos. No forma parte de checks básicos
que no requieren navegador. No cambia puertos de dev/preview ni archivos globales.

La fixture `frontend/tests/screen.html`/`screenFixture.tsx` inyecta estados y promesas
controladas, solo entrada de test servida por Vite dev, **no importada ni incluida en
el build publicado**. Browser comprueba teclado real/saltos de línea/foco, bloqueo
pending/doble envío/errores síncronos y asíncronos/reintento/límites Unicode/estados.
Intercepta fetch para fallar y verifica requests solo al origen de Vite, sin storage.
Mocks no prueban `/status`/`ask`, Ollama, calidad de respuestas ni comportamiento de red.
Las pruebas06.1 no son una auditoría visual ni integración real. Revisión de viewports,
foco, contraste seleccionado y smoke real06.3 se registran abajo. Evidencia histórica
06.1 en PROGRESS26; dos fallos semánticos04.4 intactos.

## Respuesta y fuentes (06.2)

Vista **inyectable** implementada en06.2 y conectada por `App` en06.3. El callback
puede devolver el contrato `Answer` (campos de `AnswerResponse`/`SearchHitResponse`)
o void por compatibilidad con06.1; void no fabrica respuesta. Todo resultado distinto de
undefined se valida antes de renderizar: status conocido, texto no vacío/Unicode válido,
IDs chunk/document canónicos, chunks únicos, máximo20fuentes, rutas relativas canónicas,
líneas enteras positivas/ordenadas, score finito, elapsed_ms entero no negativo/modelos
tipados. Se copian los campos utilizados, sin alias mutables del caller. Como backend,
answered exige fuente y insufficient_evidence no admite fuentes: no se inventan ni se
rescatan IDs. Snippet blanco no vacío es legal. Estas comprobaciones **no autentican**
IDs, hashes, relación ruta/documentID ni entailment; el backend es el dueño de procedencia.

Límites defensivos de **presentación**, no nuevos límites del backend:100000unidades
UTF-16 por campo textual y500000agregadas (respuesta/metadatos/snippets/modelos), antes
de Markdown. Exceso/malformado se rechaza completo con alerta fija recuperable, sin
mostrar payload/causa y conservando pregunta. No truncar snippets ni cambiar líneas.
Editar pregunta/iniciar otra consulta elimina respuesta y fuentes antiguas; un fallo
no muestra el resultado previo como si correspondiera a la consulta nueva. Se conserva
bloqueo pending/guardia síncrona y reintento manual. La región de estado anuncia resultado
sin mover foco automáticamente.

Fuentes numeradas `[1]`, `[2]`… **en orden de chunks usados devueltos**, no deduplicadas
por ruta. Cada resumen nativo desplegable permite Enter/Espacio/Tab sin modal ni robo de
foco; muestra ruta/sección (fallbackSin sección), líneas y snippet exacto escapado en
`pre/code`. Dos chunks del mismo documento abren sus respectivos textos, no la primera
coincidencia por ruta. Abrir significa expandir el **fragmento ya recibido**, sin cargar
el archivo completo, llamar a endpoints ni navegar paths. IDs y `[n]` escritos en prosa
Markdown no se convierten en controles ni autorizan fuentes inventadas. La numeración
no prueba alineamiento frase-a-fragmento: las citas son las fuentes usadas por el backend.

Se añade **react-markdown10.1.0 exacto** con lockfile: parser CommonMark mantenido que
produce elementos React, en lugar de parser casero/`dangerouslySetInnerHTML`. Fuente:
<https://github.com/remarkjs/react-markdown#security>. No rehype-raw, plugins/MDX/GFM,
HTML crudo (`skipHtml`), imágenes, iframes, scripts, ejecución ni highlighting externo;
allowlist de elementos de texto/código/listas/encabezados. El snippet nunca se interpreta
como Markdown/HTML. Los enlaces Markdown pasan validación original y URL sin base:
solo HTTP(S) absoluto, sin controles/espacios/backslash/credenciales ni normalizaciones
de autoridad vacía. Los inválidos son texto sin href; válidos abren otra pestaña con
noopener+noreferrer/no-referrer, sin propagar atributos arbitrarios. No fetch automático,
previews ni recursos remotos. **Un enlace HTTP(S) puede ser malicioso, engañoso o apuntar
a servicios locales**; es opcional abrirlo bajo responsabilidad del usuario, no un destino
verificado. No se pulsa enlace externo durante pruebas.

Verificación06.2:29Nodeunit(total:24nuevos+5previos),13escenarios realesChromium/CDP
(14TAPconpadre,4nuevos+9previos),1106backend/Ruff/ESLint/typecheck/build PASS. Navegador
con respuestas/promesas sintéticas comprueba fuentes del mismo path distintas, apertura
correcta por teclado, snippets/CRLF intactos, HTML/URLs/imágenes maliciosas sin ejecución
ni requests fuera de Vite, ID falso no interactivo, insuficiencia sin citas, payload
malformado atómico, eliminación de respuesta obsoleta y recuperación conservando query.
Estas pruebas06.2 no prueban API/Ollama, datos de producción ni una auditoría visual.
La evidencia adicional de integración06.3 se describe abajo.

`npm ci --ignore-scripts` y lock validados;79entradas transitorias nuevas del parser,
versiones/integridades anteriores sin cambios. Audit de producción:0avisos en esta
comprobación; audit total:10moderadas en tooling ESLint/minimatch existente, sin ejecutar
audit-fix/actualizaciones ajenas. No significa auditoría exhaustiva ni seguridad futura.
Detalles/evidencia/límites en PROGRESS27. Los dos fallos semánticos04.4 siguen intactos:
escapar HTML no corrige alucinaciones ni inyección semántica.

## Integración API y revisión de interfaz (06.3)

En terminales separadas, con Ollama/modelos ya presentes y el índice creado mediante
CLI (no se instala, descarga ni reconstruye desde el navegador):

```bash
uv run --project backend docvernia api
npm --prefix frontend run dev
# Abrir exactamente http://127.0.0.1:5173
# Alternativa para el artefacto construido, sin dev-server:
npm --prefix frontend run build
npm --prefix frontend run preview
# Abrir exactamente http://127.0.0.1:4173
```

`App` solicita únicamente `GET http://127.0.0.1:8000/status` al montar o pulsar
**Actualizar estado**. No polling, health-probes ni preguntas automáticas. En desarrollo,
React StrictMode puede iniciar un GET adicional: el anterior se aborta y su respuesta
tardía se ignora. Solo el GET activo libera la guardia de actualización. No hay que
usar `localhost` ni IP LAN: CORS/Host siguen limitados a los orígenes numéricos05.3.

Se proyecta el contrato tipado a textos fijos: API inaccesible/malformada no equivale a
Ollama apagado. Servicio alcanzable, ambos modelos descargados/locales y catálogo con
más de cero documentos permiten **intentar** consultar; residencia sigue desconocida y
compatibilidad vectorial `not_checked`. Índice ausente/vacío/ocupado, modelo ausente/remoto
o estado desconocido bloquean envío. El backend comprueba identidad, dimensión real,
corpus, procedencia y exclusión entre procesos en cada consulta. Un índice faltante
se prepara por CLI con servidores detenidos, no con una acción de la UI.

Solo enviar el formulario hace una `POST /ask` con la pregunta original, sin recorte ni
normalización; no se envía top_k y se conserva el default del backend. Una petición
pendiente deshabilita campo/envío y conserva la guardia síncrona de06.1. No hay cola,
POST duplicada por renders/efectos, retry HTTP ni reenvío al actualizar estado. La
actualización no remonta el formulario ni borra pregunta/respuesta/petición pendiente.
Actualizar usa `aria-disabled` con doble guardia para conservar foco durante GET; puede
recibir Tab aunque esté ocupado, pero no activa otra petición. Envío/campo mantienen
`disabled` nativo durante POST. No se roba foco conservado en textarea u otro control;
si se perdió por deshabilitar envío, se restaura al terminar. Errores son genéricos,
recuperables y conservan pregunta; no se muestra el payload del servidor. Cambiar
pregunta/iniciar otra consulta/fallar evita resultados obsoletos, como en06.2.

El cliente usa origen fijo, `credentials: omit`, `redirect: error`, `cache: no-store` y
`referrerPolicy: no-referrer`; no autenticación, storage, logs de contenido ni telemetría
propia. Solo acepta HTTP200/JSON, destino esperado y UTF-8 estricto. Acumula el stream
**antes de parsear** con cotas65536bytes para status y4194304 para answer, sin confiar
en Content-Length. Exceso o JSON/contrato inválido se rechaza completo; no se truncan
fuentes. Se cancela lectura incompleta y se libera el reader; los cuerpos de error ni
se leen ni se muestran. Tras esa cota, `validateAnswer` mantiene los límites06.2 y
proyecta campos, sin autenticar IDs/entailment. Estas cotas no limitan todos los buffers
internos del navegador ni garantizan latencia/memoria total.

No se inventa un timeout global de navegador: siguen vigentes los timeouts **por fase**
del backend. Abort de GET/desmontaje evita aplicar respuestas viejas, no cancela trabajo
del servidor. Cerrar/reload de la página durante POST tampoco garantiza cancelación de
Ollama; la exclusión del backend continúa hasta liberar sus recursos. El estado puede
cambiar después de observar metadatos; usar Actualizar para reconsultar, no inferir
inferencia disponible o GPU al100% a partir de las tarjetas.

Verificación06.3:70Nodeunit(total,41nuevas),22escenariosChromium/CDP entre dos suites
(24TAP con padres,9 nuevos de App y13 previos),1106backend/Ruff/ESLint/typecheck/build.
Mocks cubren HTTP409/422/503/transporte/contrato inválido, estado ausente/vacío/ocupado,
recuperación, StrictMode/abort/respuesta tardía, error inmediato y diferido, ambos órdenes
GET/POST, foco/no robo y ninguna repetición. Mantienen todas las pruebas de Markdown,
fuentes, no-ejecución y privacidad06.2. Viewports320/390/768/1440 y texto200% con respuesta,
metadata/path/snippet largos no desbordan horizontalmente; se usa teclado para abrir
fuentes. Contraste numérico seleccionado sobre fondos opacos: texto mínimo8.918:1,
foco11.262:1. No es auditoría WCAG completa, lector de pantalla o dispositivo móvil real.

Además se ejecuta **build/preview4173 → API8000 → Ollama0.40.13 reales**, sin interceptar
fetch: GETstatus, preflightOPTIONS y unaPOST manual, respuesta citada con snippet/líneas
idénticos al corpus. Se inspeccionan capturas390px/fuente abierta y1440px, foco visible y
reflow. Modelos/digests, ACTIVE/manifiestos y dos generaciones previas se conservan; no
reindexación ni descargas. Evidencia y tiempos reales en PROGRESS28. Los ejemplos demo
incluyen preguntas/respuestas indexadas: este smoke prueba cableado/CORS/renderizado,
**no** precisión general, suficiencia universal ni resistencia semántica. Los dos fallos
reales04.4 siguen registrados e intactos. 06.3 no añadió dependencias ni herramientas MCP.

## Archivos locales y privacidad

Git ignora `.env` (conservando `.env.example`), entornos, dependencias,
builds, `data/`, índices, `models/` y pesos conocidos. Si necesitas ubicar documentos
externos dentro del checkout, usa `external-docs/`, `private-docs/` o `documents/`
(ignorados); preferiblemente mantenlos fuera. No pongas documentos privados en
`examples/docs/`: ese directorio contiene solo ejemplos públicos versionados.
No se puede inferir si un Markdown arbitrario contiene información privada: revisar
siempre `git status` antes de preparar archivos.

Los smokes de búsqueda/generación reales se registran por separado; pytest usa
vectores sintéticos y MockTransport, sin inferencia real. Ver MCP stdio en07.1.
No se requiere publicar el repo para ejecutar la aplicación.


## MCP stdio: herramientas de lectura (07.1)

```bash
# Desde la raíz del proyecto; no iniciar FastAPI para MCP.
uv run --locked --offline --project backend docvernia mcp
```

Este comando espera un cliente MCP, no una pregunta por consola. Usa el SDK oficial
Python instalado/fijado (`mcp==2.3.0`), su `Server` público y transporte stdio. No
abre puerto HTTP ni necesita que la API esté iniciada. No carga índices/modelos al
listar herramientas. Comparte Settings, manifest y servicios con CLI/HTTP:

- `search_docs(query, top_k?)`: búsqueda con `SearchService`, mismos límites de
  pregunta y top_k 1–20 (omitido/null usa Settings). Devuelve `{hits: [...]}` con
  texto original y procedencia; necesita Ollama/embeddinggemma al buscar, no LLM.
- `list_documents()`: `{documents: [{id, path, title}, ...]}`.
- `get_document(document_id)`: `{id, path, title, text}` para un ID del catálogo;
  no acepta rutas arbitrarias. Ambos usan `DocumentCatalog`, sin inferencia.

Los schemas de entrada/salida se anuncian mediante `tools/list`; validación
estricta y argumentos extra rechazados. Éxitos contienen `structuredContent` y
el mismo JSON en contenido textual. Errores de herramienta usan `isError=true`
con `{code, message, details:{}}`: p.ej. INVALID_INPUT, TOOL_NOT_FOUND,
INDEX_BUSY, AI_BUSY o códigos de corpus/índice/Ollama; desconocidos y outputs
inválidos se reducen a INTERNAL_ERROR. No envían excepciones, entradas inválidas,
rutas absolutas ni trazas. Errores de sobres JSON-RPC pertenecen al protocolo SDK,
no al contrato de resultados de herramienta.

Los handlers ejecutan la operación síncrona completa en un worker sin abandonarlo
por cancelación. Los servicios conservan sus locks SH/EX y cierres existentes;
no hay segundo índice, doble lock del adaptador, reintentos, reparación, escritura
ni herramienta de respuestas. Parar/matar un proceso no garantiza cierre ordenado.

stdout queda reservado al protocolo SDK; diagnósticos por stderr con la política
privada de logging estándar del proceso. El middleware de spans OpenTelemetry
por defecto del Server se desactiva explícitamente, sin cambiar configuración
global. Esto no audita todo código externo ni oculta el texto que el usuario pide
como resultado: el host recibe los documentos/fragmentos solicitados. No se debe
poner un terminal/depurador que imprima en el canal de protocolo.

Verificación07.1: cliente oficial `Client(server, mode="legacy")` sobre streams en
memoria/JSON-RPC, lista exactamente tres herramientas y valida schemas y outputs
con fakes sin red/modelos. Prueba adicional subprocess stdio: inicializar y listar
schemas, sin ejecutar servicios. Integración ampliada con índice ausente, IDs y
concurrencia HTTP corresponde a07.2; guía/configuración de host a07.3. No confundir
estas pruebas de protocolo con integración de un host o con calidad semántica.

## Integración MCP y exclusión con HTTP (07.2)

```bash
# Automáticas/offline: procesos SDK/stdio, Chroma temporal y proveedor sintético3D.
uv run --project backend --locked --offline pytest backend/tests/test_mcp_integration.py -q
```

Estas cuatro pruebas adicionales ejecutan servicios reales con el cliente oficial
`ClientSession` y `stdio_client`, no dispatch directo ni mocks de SearchService o
DocumentCatalog. Solo se sustituye el proveedor de consulta/identidad para usar el
índice temporal3D; sockets bloqueados antes de importar servicios en los hijos.
Verifican tres herramientas, texto original BOM/CRLF/Unicode/procedencia, reapertura
por otro proceso, ID malformado y desconocido, índice ausente sin crear directorios.

Dos órdenes de concurrencia mantienen la primera petición pendiente dentro del
embedding con una compuerta de test: HTTP→MCP y MCP→HTTP, mismo INDEX_DIR. HTTP se
atiende por ASGI/TestClient en otro proceso, no TCP en las pruebas offline; la segunda
petición devuelve409/AI_BUSY o `isError`/AI_BUSY antes de liberar la primera, que
finaliza con éxito. ACTIVE permanece idéntico y locks/cliente/modelo se liberan.
Los frames stdout entregados durante las operaciones deben parsear JSON-RPC; un
print de prueba se observa en stderr, no en el protocolo, y un warning con contenido
marcado queda reducido al evento fijo del logging privado. No se certifica todo
comportamiento de librerías externas ni se analiza el drain final de bytes del SDK.

**Smoke real opt-in ejecutado2026-11-10T22:58:34UTC (27.364s):** comando MCP de
producción por stdio/SDK, sin FastAPI primero: lista10documentos y lee texto original,
ID inválido→INVALID_INPUT y válido desconocido→CATALOG_NOT_FOUND. Después API real
loopback8000 en proceso independiente y Ollama0.40.13/embeddinggemma existentes:
MCP/search_docs primero pendiente→HTTP/search409AI_BUSY; HTTP/search primero
pendiente→MCP/search_docs isError/AI_BUSY. La propiedad de `.ai.lock` se observó en
`/proc/locks`, sin adquirirlo para forzar el resultado. Ambas primeras búsquedas
terminaron con cuatro hits y campos originales verificados, sin generar respuesta
LLM. API y MCP se cerraron; stderr MCP vacío en ese run.

Otra sesión stdio con INDEX_DIR temporal ausente devuelveINDEX_MISSING tanto en
listado como búsqueda, sin crear índice ni cargar un modelo para ese fallo. ACTIVE,
manifest/two-generation names y tags/digests de modelos invariables antes/después;
`/api/ps` vacío y AI lock libre al acabar. No rebuild, descargas ni modificación de
modelos/configuración global. Síntesis durable en PROGRESS sección30; log temporal
suplementario `/tmp/docvernia-07.2-real.log`. El ejemplo incluye preguntas/respuestas
demo indexadas: no es evaluación de calidad general ni resuelve los dos FAIL04.4.

La [guía de conexión MCP07.3](docs/mcp-connection.md) incluye comando/cwd/env
absolutos y [JSON de ejemplo](docs/mcp-vscode-wsl.example.json) contrastado con
la referencia oficial actual VS Code/Copilot (`mcpServers`, no el antiguo `servers`).
Configuración documental y comando probados con SDK; sesión interactiva del host
no ejecutada ni certificada. No se instaló ni activó configuración personal.
No se puede concluir compatibilidad con todos los hosts, cierre garantizado tras
matar procesos, independencia entre usuarios no cooperantes ni calidad semántica.
