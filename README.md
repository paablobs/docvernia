# Docvernia

Asistente **local** para consultar una carpeta de Markdown y responder con fragmentos
citados. Sirve para encontrar decisiones, requisitos y procedimientos dispersos sin
pegar manualmente toda la documentación en un chat. La UI permite leer la respuesta
y abrir sus fuentes; la API y el servidor MCP reutilizan el mismo índice.

Es un prototipo en desarrollo, **no un sistema de respuestas fiables por defecto**:
una cita válida no demuestra que la afirmación esté respaldada. La evaluación
congelada encontró respuestas falsas y abstenciones incorrectas; véase
[Resultados y límites](#resultados-y-limites).

**Entrega v1:** [balance, pruebas y problemas pendientes](docs/v1-status.md).
Cierre funcional/documental de un prototipo, no aprobación de calidad general.
[Publicación manual por el usuario](docs/publishing.md); este cierre no hace push.

**Presentación:** [guion de demo 60–90 s y evidencia real](docs/demo.md).
**Licencia:** [MIT para código propio](LICENSE), con
[licencias y atribuciones de terceros/modelos por separado](THIRD_PARTY_NOTICES.md).
No se distribuyen pesos. Captura UI no disponible en la demo 09.3; no se ha inventado.

## RAG y MCP no son lo mismo

- **RAG:** recupera fragmentos, construye un contexto acotado y pide a `qwen3:4b`
  una respuesta con referencias. Se usa en `ask`, `POST /ask` y la UI.
- **MCP:** protocolo para que un host externo invoque herramientas. Docvernia ofrece
  solo `list_documents`, `get_document` y `search_docs`: leer y recuperar, **no**
  responder con el LLM, reindexar ni escribir. El host decide qué hace después.
- **LlamaIndex** aporta los adaptadores locales; **Chroma** persiste los vectores;
  **Ollama** ejecuta `embeddinggemma` y `qwen3:4b`. No hay proveedor cloud ni fallback
  remoto en los servicios propios de Docvernia.

```text
Markdown --index--> chunks --embeddinggemma--> Chroma + manifiesto + ACTIVE
                                                   ^
pregunta --> UI React --> API FastAPI --> búsqueda -+
                                         |
                                         +--> contexto --> qwen3:4b
                                               --> validación --> respuesta + fuentes

host externo --> MCP stdio --> catálogo / misma búsqueda --> documentos o fragmentos
                             (no pasa por la API HTTP ni genera respuesta LLM)
```

Más detalle: [arquitectura, contratos y decisiones](docs/architecture.md).

## Requisitos

| Componente | Requisito / referencia comprobada |
|---|---|
| Sistema | Ubuntu en **WSL 2**; backend usa locks POSIX. Windows nativo no está validado. |
| Python | `>=3.12,<3.13`; comprobado con 3.12.3. |
| uv | 0.13.6 en la verificación y CI; entorno virtual del proyecto, no pip global. |
| Node.js | `^20.19.0 \|\| ^22.13.0 \|\| >=24.0.0`; comprobado con 24.11.1 y npm 11.6.2. No es una matriz probada. |
| Ollama | Ya instalado, accesible en `http://127.0.0.1:11434`; modelos locales `qwen3:4b` y `embeddinggemma` ya descargados. |
| GPU / memoria | GPU compatible y memoria disponible según el modelo/contexto; no se certifica un mínimo de VRAM ni rendimiento. Los checks no necesitan GPU. |
| Red / credenciales | Internet para dependencias sin caché y acceso al checkout si es privado. El runtime propio no requiere API keys. |

**No reinstalar Ollama, modelos ni drivers.** No hace falta instalar CUDA Toolkit,
Docker o servicios adicionales para seguir esta guía. Si faltan Python/uv/Node,
prepararlos por separado con aprobación del operador y sus guías oficiales:
[Python](https://www.python.org/downloads/), [uv](https://docs.astral.sh/uv/getting-started/installation/),
[Node.js](https://nodejs.org/en/download). No hay un instalador que modifique el sistema.

## Instalacion en Ubuntu WSL 2

### 1. Obtener el código y situarse en la raíz

Use una terminal Ubuntu WSL, no PowerShell para los bloques `bash`. Si ya existe
el checkout, **no clone encima**: inspecciónelo y entre en él. Solo si todavía no
existe `~/docvernia` y tiene acceso al repositorio:

```bash
cd ~
git clone https://github.com/paablobs/docvernia.git docvernia
```

No presupone que el repositorio sea público. En los siguientes comandos se usa
`~/docvernia`; ajuste esa ruta si lo guardó en otro lugar. Mantenga los entornos
y el índice en el filesystem Linux de WSL, no comparta una base Chroma viva entre
Windows y Linux.

```bash
cd ~/docvernia
python3.12 --version
uv --version
node --version
npm --version

UV_PYTHON_DOWNLOADS=never uv sync --locked --project backend --python python3.12
npm --prefix frontend ci --ignore-scripts --no-audit --no-fund
```

Se crean `backend/.venv` y `frontend/node_modules` desde los locks versionados.
No se instalan modelos ni paquetes globales. `UV_PYTHON_DOWNLOADS=never` exige que
Python 3.12 exista; no quite locks para solucionar un error. Las dependencias sin
caché requieren red. Tras instalarlas, `uv run --locked --offline` no descarga
paquetes, pero **no bloquea las llamadas de Docvernia a Ollama**.

### 2. Configuración local, sin sobrescribir lo existente

Los defaults sirven para el corpus público. `.env` es opcional y va en la **raíz**,
no en `backend/`. Si desea un ejemplo editable, este bloque conserva un archivo
existente, incluso si es un enlace simbólico:

```bash
if [ ! -e .env ] && [ ! -L .env ]; then
  cp .env.example .env
fi
```

Revise el archivo localmente antes de editar; no publique su contenido. Solo se
admiten las claves de [.env.example](.env.example). Variables del proceso > `.env`
de la raíz seleccionada > defaults. No se descubre `.env` desde el directorio
actual ni ancestros. `DOCVERNIA_ROOT`, si se necesita, se define **en el entorno**
como ruta absoluta existente, antes de leer dotenv. Las rutas relativas se
resuelven desde esa raíz. No se puede usar el mismo directorio o uno contenido
en el otro para corpus e índice.

| Clave | Default y significado |
|---|---|
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434`; solo loopback/localhost, sin credenciales, path, query ni fragmento. |
| `LLM_MODEL` / `EMBED_MODEL` | `qwen3:4b` / `embeddinggemma`; identificadores locales, no URLs ni modelos cloud. |
| `DOCS_DIR` / `INDEX_DIR` | `examples/docs` / `data/index`. |
| `LLM_CONTEXT_SIZE` | 4096; contexto total presupuestado, no solo el texto recuperado. |
| `LLM_MAX_OUTPUT_TOKENS` | 512, menor que el contexto. |
| `RETRIEVAL_TOP_K` | 4; entero 1–20, no umbral de confianza. |
| `OLLAMA_TIMEOUT_SECONDS` | 120 por fase/inactividad HTTP; **no deadline total**. |
| `MAX_FILES` / `MAX_FILE_BYTES` / `MAX_TOTAL_BYTES` | 200 / 1048576 / 20971520: 200 Markdown, 1 MiB por archivo, 20 MiB total. |
| `MAX_QUESTION_CHARS` | 2000 caracteres por defecto. |

### 3. Comprobar metadatos, sin cargar modelos

```bash
uv run --locked --offline --project backend docvernia doctor
```

Comprueba acceso a Ollama y modelos descargados; **no** verifica generación,
embeddings, residencia, GPU ni compatibilidad semántica del índice. Si falla,
revise [diagnóstico](#diagnostico-y-gpu-en-wsl), sin descargar ni reinstalar nada.

## Indexado y consultas

Todos los comandos siguientes parten de la raíz del checkout y requieren las
dependencias instaladas. El corpus incluido son diez Markdown **ficticios de
Brisal 0.4**, no un manual de comandos de Docvernia. Un checkout limpio no trae
el índice privado generado; hay que indexar antes de buscar.

### Crear o reconstruir el índice

**Operación real:** llama al modelo de embeddings y escribe una generación nueva.
Detenga primero la API, los hosts/procesos MCP y cualquier otro lector. Mantenga
el corpus estable durante indexación, consultas y evaluación. El comando de 03.2
es un rebuild completo, no una actualización incremental:

```bash
uv run --locked --offline --project backend docvernia index
```

Publica `data/index/ACTIVE` solo tras construir, cerrar, reabrir y verificar la
nueva generación. Conserva generaciones anteriores; no borre archivos de locks ni
edite `ACTIVE` para forzar una apertura. Ante una activación incierta, conserve
los datos y revise el error, no asuma rollback. Un fallo antes de publicación no
debe sustituir el índice anterior.

Hay que reconstruir si cambia el corpus, modelo/digest/dimensión de embeddings o
política de chunking. No hay migración silenciosa. Si aparece un índice directo
antiguo, use un `INDEX_DIR` nuevo tras revisar y preservar el existente. Consulte
[compatibilidad y publicación](docs/architecture.md#indice-y-compatibilidad).

### Recuperar o responder desde CLI

```bash
uv run --locked --offline --project backend docvernia search "¿Qué versiones de Python y SQLite necesita Brisal 0.4?" --top-k 4
uv run --locked --offline --project backend docvernia ask "¿Qué versiones de Python y SQLite necesita Brisal 0.4?" --top-k 4
```

`search` hace embedding de la consulta, pero no genera respuesta. `ask` puede usar
ambos modelos. Devuelven JSON; los fragmentos incluyen ID, ruta, sección y líneas.
El `score` es `1 - distancia coseno`, **no probabilidad ni confianza calibrada**.
Las fuentes son las admitidas y citadas, no necesariamente todos los candidatos.
No confunda un error de infraestructura con `insufficient_evidence`.

La ayuda disponible es `docvernia --help` y `docvernia SUBCOMANDO --help`; no hay
`serve`, `reindex`, flags de host/puerto ni descarga automática. Configuración
inválida devuelve código 2; fallos de operaciones, 1; cancelación de
index/search/ask, 130. Una salida exitosa no certifica calidad factual.

## API y UI

En una primera terminal WSL, desde la raíz:

```bash
uv run --locked --offline --project backend docvernia api
```

En otra terminal WSL, desde la misma raíz:

```bash
npm --prefix frontend run dev
```

Abra **http://127.0.0.1:5173**, no `localhost`. La API está fijada en
**http://127.0.0.1:8000**; Vite usa puertos estrictos. No amplíe Host/CORS ni use
`0.0.0.0` para resolver errores. API sin autenticación, no apta para LAN/Internet.
Detenga procesos con Ctrl+C antes de reconstruir el índice.

La UI consulta estado al abrir/actualizar; solo envía una pregunta al pulsar
**Preguntar**. No reintenta automáticamente. Las citas se expanden mostrando el
fragmento real. Markdown sin HTML ejecutable ni carga automática de imágenes;
los enlaces HTTP(S) se abren solo por acción del usuario.

| Método y ruta | Función |
|---|---|
| `GET /health` | Liveness; sin clientes, red ni índice. No es readiness. |
| `GET /status` | Metadatos de Ollama/modelos y catálogo; no carga modelos ni prueba GPU/vectores. |
| `GET /documents` | IDs, títulos y rutas del catálogo activo. |
| `GET /documents/{document_id}` | Texto original por ID devuelto; no acepta una ruta arbitraria. |
| `POST /search` | Recuperación semántica. |
| `POST /ask` | RAG, respuesta JSON con fuentes utilizadas. |

Comprobaciones manuales con la API ya en ejecución; el POST **sí hace inferencia**:

```bash
curl --noproxy '*' --fail --silent --show-error http://127.0.0.1:8000/health
curl --noproxy '*' --fail --silent --show-error http://127.0.0.1:8000/status
curl --noproxy '*' --fail --silent --show-error http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  --data '{"query":"¿Qué versiones de Python y SQLite necesita Brisal 0.4?","top_k":4}'
```

El POST devuelve `status` (`answered` o `insufficient_evidence`), `answer`, `sources`,
`elapsed_ms` y `models_used`. Las excepciones HTTP usan `code/message/details`,
no stack/payload del proveedor. Detalles: [contratos](docs/architecture.md#interfaces).
Para servir una compilación local, `npm --prefix frontend run build` seguido de
`npm --prefix frontend run preview`: **http://127.0.0.1:4173**. No es un despliegue
público ni un servidor de producción.

## MCP desde otro host

Un cliente MCP inicia `uv run --locked --offline --project backend docvernia mcp`
como proceso **stdio**, sin mezclar stderr con stdout ni añadir banners. No es un
servidor HTTP ni una prueba interactiva por escribir texto en stdin. API/UI pueden
estar apagadas. Todos los procesos deben usar el mismo corpus e `INDEX_DIR`.

Siga [la guía de conexión y ejemplo WSL](docs/mcp-connection.md): comando absoluto,
cwd/env, configuración personal del host, confianza y comprobación de una llamada
real. El JSON es un ejemplo, no se instala automáticamente ni sobrescribe ajustes.
**El host VS Code/Copilot interactivo no está certificado**; las pruebas SDK/stdio
no lo sustituyen. Un host externo puede enviar documentos a su propio proveedor:
Docvernia local **no vuelve local al host**.

## Tests y CI sin modelos

Tras instalar las dependencias desde los locks:

```bash
UV_OFFLINE=true ./scripts/check.sh
```

Ejecuta Ruff lint/formato, pytest backend, ESLint, tests Node y build con typecheck.
No llama Ollama ni requiere GPU/modelos: usa fixtures y Chroma local temporal con
vectores sintéticos. No es un sandbox de red universal. Para separarlos:

```bash
uv run --locked --offline --project backend ruff check backend
uv run --locked --offline --project backend ruff format --check backend
uv run --locked --offline --project backend pytest backend/tests
npm --prefix frontend run lint
npm --prefix frontend test
npm --prefix frontend run typecheck
npm --prefix frontend run build
```

Las pruebas de navegador son opcionales: `npm --prefix frontend run test:browser`
requiere un Chromium **ya instalado**, detectado en `/usr/bin/chromium` o
`/usr/bin/google-chrome`, o `CHROMIUM_BIN` apuntando al ejecutable existente. No hay
descarga automática. No están incluidas en el job de CI.

[CI y equivalentes locales](docs/ci.md): workflow con permisos de lectura, acciones
fijadas a SHA, sin modelos ni secretos manuales. La verificación local de 09.1 pasó
1165 tests backend y 70 Node, lint/typecheck/build; es evidencia fechada, no un badge
de éxito remoto. **CI remota no observada** en este cierre documental, aunque el
workflow esté publicado. La evaluación semántica se informa por separado.

## Evaluacion reproducible

[Dataset y protocolo](evals/README.md), [runner](evals/runner.md) y
[decisiones de desarrollo](evals/tuning.md). Son 20 preguntas manuales con fuentes
gold: diez de desarrollo y diez reservadas, corpus público ficticio. No constituyen
un benchmark ciego; familias y respuestas del corpus ya se inspeccionaron.

Evaluación **sintética**, sin inferencia ni índice, para comprobar el runner:

```bash
uv run --locked --offline --project backend python -m docvernia.evaluation --fixtures
```

Incluye un error simulado esperado (`errors: 1`) y crea un reporte sintético nuevo
en `evals/reports/` (ignorado por Git); no representa las veinte preguntas ni una
tasa de calidad. Si se decide ejecutar una evaluación real de **desarrollo**,
con índice/modelos compatibles y recursos libres:

```bash
uv run --locked --offline --project backend python -m docvernia.evaluation --real --split development --limit 1
```

**Ese comando sí contacta Ollama y escribe un reporte privado**; sin `--limit`
procesa las diez preguntas del split. Los reportes predeterminados se crean en
`evals/reports/run-<uuid>.json`, modo 0600, sin sobrescribir; contienen preguntas,
textos y respuestas. `--output` exige una ruta de archivo nuevo. Salida 0 significa
reporte escrito, no calidad aprobada. No publique reportes de documentos privados.

**No repita el split reservado para mejorar métricas ni ajustar prompts.** La
corrida final 08.4 está congelada. Puede verificar su consistencia **offline**:

```bash
uv run --locked --offline --project backend python evals/verify_final.py
```

Ese verificador comprueba integridad/consistencia, no entailment ni identidad de
una persona. `human_review: NOT_VERIFIED` es deliberado aunque exista confirmación
global del usuario. Las condiciones y limitaciones están en los documentos de evals.

## Resultados y limites

Evidencia fechada de la única corrida final de diez preguntas, **2026-11-15**:
[reporte y fallos](evals/final-results.md), [JSON congelado](evals/final-evaluation.json)
y [revisión humana declarada](evals/human-review.md). Algunos documentos históricos
mencionan tareas entonces pendientes; el estado de continuidad actual está en
[PROGRESS.md](PROGRESS.md), y el único TODO en [el plan](DOCVERNIA_CODEX_PLAN.md).

| Métrica | Resultado / interpretación |
|---|---|
| Hit-rate@4 | 7/7 positivos; no mide calidad de la respuesta. |
| MRR@4 | 6/7 ≈ 0.8571, positivos. |
| Citas mecánicamente válidas | 8/8; IDs y fuentes admitidas, **no respaldo factual**. |
| Abstención en no respondibles | 2/3 ≈ 66.7%; **no alcanza** el objetivo orientativo 80%. |
| Otros fallos | Una falsa abstención y un `LLM_INVALID_RESPONSE`; este error no cuenta como abstención. |
| Latencia media | ≈31.98 s en diez casos, hardware/carga específicos; no SLA. |

`eval-06` afirmó falsamente que se guardan payloads completos en logs; `eval-10`
inventó un SLA de 99.99%. Permanecen en el reporte, no son funciones del sistema.
Los FAIL de canary/inyección y el inventado límite de 0 RPS de 04.4 tampoco se
ocultan: [evidencia histórica](docs/evidence-04.4.md). No se ha corregido el modelo
ni repetido el reservado en este trabajo documental.

Límites principales:

- Solo Markdown UTF-8; sin PDF, OCR, adjuntos, navegación web o carga de archivos en UI.
- Chunking 350/400/50 usa **bytes UTF-8 como proxy conservador**, no tokens medidos
  por tokenizer. Embeddings medidos de dimensión 768 en la ejecución histórica,
  nunca fijada como constante universal.
- Contexto 4096/salida 512: se admiten fragmentos completos según presupuesto,
  que puede dejar fuera evidencia útil. `think=False`, temperatura 0 y
  `keep_alive=0` no eliminan alucinaciones. Timeout no es deadline.
- Un único recurso IA cooperante por índice; rechaza ocupación, sin cola. No es
  multiusuario ni alta disponibilidad. No hay autenticación, despliegue LAN ni SLA.
- Instrucciones en documentos son datos no confiables. Validar JSON/IDs/presupuesto
  no elimina inyección, omisiones, contradicciones ni citas fuera de contexto.
- No hay verificación de entailment, confianza calibrada ni garantía de abstención.

## Privacidad y frontera local

Los servicios propios usan Ollama loopback y Chroma persistente local, sin
telemetría Chroma/LlamaIndex. El comando oficial API desactiva access logs y reduce
los diagnósticos propios a eventos fijos; no registra deliberadamente preguntas,
prompts, fragmentos ni respuestas. **No es garantía de cero logs** del SO, Ollama,
librerías nativas, terminal, navegador o host MCP. CLI/HTTP/MCP devuelven texto
solicitado; historial de shell, capturas y reportes pueden contenerlo.

No versionar `.env`, documentos privados, índices, modelos, logs ni reportes
privados; revise siempre los archivos a publicar. No ponga credenciales en preguntas
ni use corpus sensibles sin valorar permisos, retención y políticas del host.
La frontera Host/Origin/CORS acepta IP numérica y orígenes locales exactos, pero
**CORS no es autenticación**, no aísla procesos del mismo equipo ni certifica el
forwarding de puertos de WSL/Windows. No exponga los puertos al exterior.

## Diagnostico y GPU en WSL

| Síntoma | Acción segura |
|---|---|
| uv/Python/Node no encontrado o versión incompatible | Revisar PATH y requisitos en la terminal WSL; instalar runtimes por separado, no regenerar locks. |
| `CONFIG_INVALID` | Revisar claves/tipos de `.env` en raíz y variables que lo sobrescriben; rutas absolutas de root y corpus/índice distintos. |
| Ollama no accesible / modelo ausente | Usar `doctor`; revisar el servicio **ya instalado** en el entorno correcto y endpoint loopback. No lanzar un segundo daemon ni descargar modelos automáticamente. |
| `INDEX_MISSING` | En un checkout limpio es esperado: verificar `INDEX_DIR` e indexar deliberadamente antes de buscar. |
| Incompatible / fuentes o modelo cambiaron | Revisar causa; detener lectores y reconstruir solo cuando corresponda. No quitar validaciones ni borrar el índice. |
| `AI_BUSY` / `INDEX_BUSY` (HTTP 409) | Dejar terminar la operación y reintentar manualmente. No borrar locks. |
| UI no conecta / CORS / puerto ocupado | Usar `127.0.0.1`, puertos 8000/5173 o preview 4173; detener instancia duplicada, no ampliar Host/CORS. |
| Timeout / falta de VRAM | Evitar otras cargas, revisar recursos y logs locales; no aumentar contexto por reflejo ni cambiar modelo sin revisar compatibilidad. |
| `LLM_PROFILE` / respuesta inválida | Perfil de plantilla/capacidades o JSON rechazado; revisar código y evidencia. No aceptar una respuesta recortada ni inventar citas. |

Diagnóstico de GPU **solo lectura**, con NVIDIA si corresponde:

```bash
ollama ps
nvidia-smi
```

`ollama ps` sirve **durante una operación ya autorizada** para observar residencia
CPU/GPU. Con `keep_alive=0`, una lista vacía después de terminar es normal; no prueba
que no se usara GPU. `doctor` y `/status` tampoco lo prueban. Si `nvidia-smi` no está
en PATH, NVIDIA documenta `/usr/lib/wsl/lib/nvidia-smi`; WSL tiene consultas NVML
limitadas. No aplica a GPUs de otro fabricante.

Desde **PowerShell de Windows**, no como comandos Linux de Docvernia:

```powershell
wsl.exe --version
wsl.exe -l -v
```

Si el servicio Ollama es una unidad systemd **en ese Ubuntu**, puede revisar
localmente `journalctl -u ollama -n 50 --no-pager`; si corre en Windows o en una
terminal, use los logs de ese proceso. No copie logs completos a chats públicos.
Ante fallo de GPU, conserve el diagnóstico y solicite revisión del entorno antes
de cambiar drivers, kernel, servicio o configuración global. **No instale drivers
NVIDIA Linux dentro de WSL**, no recargue módulos como receta genérica y no
reinstale Ollama. Esta guía no ejecuta cambios del sistema.

Referencias oficiales consultadas el 2026-11-15:
[hardware Ollama](https://docs.ollama.com/gpu),
[diagnóstico Ollama](https://docs.ollama.com/troubleshooting),
[CUDA en WSL / advertencia de drivers](https://docs.nvidia.com/cuda/wsl-user-guide/index.html),
[GPU en WSL](https://learn.microsoft.com/en-us/windows/wsl/tutorials/gpu-compute).
Estas referencias son contexto, no autorización para sus recetas de instalación.

## Licencias y demo

El código/documentación propios y el corpus ficticio de este repositorio se
ofrecen bajo [MIT](LICENSE). Las dependencias mantienen sus copyrights y licencias;
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) incluye inventario directo,
textos originales y límites para empaquetado/transitivas. `qwen3:4b` usa Apache-2.0;
`embeddinggemma` está sujeto a Gemma Terms of Use y su política, **no a MIT**.
No se redistribuyen pesos ni se certifica cumplimiento de futuros servicios alojados.

El [guion de demo](docs/demo.md) incluye consulta respaldada, fuente, abstención
y lectura MCP, con [registro JSON de ejecución real](docs/demo/evidence.json).
La captura UI no pudo obtenerse: el registro es de HTTP y SDK stdio, no de un
navegador/host asistente operativo ni un vídeo. No reemplaza la evaluación congelada.

## Mapa del proyecto y continuidad

- [Arquitectura](docs/architecture.md): flujo, interfaces, persistencia y fronteras.
- `backend/src/docvernia/`: servicios Python, CLI, API HTTP y MCP; `backend/tests/`.
- `frontend/`: React/TypeScript/Vite y pruebas; `examples/docs/`: corpus ficticio.
- [Conexión MCP](docs/mcp-connection.md), [checks CI](docs/ci.md), [evaluación](evals/README.md).
- [AGENTS.md](AGENTS.md): protocolo de trabajo. Leer plan/progreso antes de editar;
  una tarea autorizada por vez, intención y cierre guardados, verificación y commit
  local explícito. No push ni creación de remotos sin petición del usuario.

La [verificación de instalación limpia 09.4](docs/clean-install.md), con
[evidencia JSON real](docs/clean-install-evidence.json), instala ambos locks en
una copia nueva, ejecuta doctor/index/ask, reinicia la API, recupera el mismo
índice mediante búsqueda HTTP y MCP y pasa los checks. Usa únicamente archivos
versionados más un arnés identificado por SHA; requiere toolchain y Ollama/modelos
existentes y permite cachés de paquetes: no es un sistema operativo virgen.
Esa prueba de instalación por sí sola no certifica calidad general, GPU, host
interactivo ni CI remota. El [balance final de v1](docs/v1-status.md) reúne los
criterios y límites sin resolver los fallos conocidos ni repetir la evaluación.
No queda próximo ID en el plan al cerrar 09.5: se espera nueva autorización.
Evidencia de hitos anteriores permanece en PROGRESS y Git.
