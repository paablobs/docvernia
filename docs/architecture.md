# Arquitectura de Docvernia

Contrato del prototipo local, contrastado con el código en la tarea **09.2**.
No es una promesa de seguridad o de calidad semántica. Para operaciones y requisitos,
consulte el [README](../README.md); para evidencia fechada, [PROGRESS](../PROGRESS.md).
No se cambia el diseño ni la configuración del producto con este documento.

## Capas y flujo

```text
                INDEXADO (CLI, con lectores detenidos)
Markdown UTF-8 --> corpus --> chunking --> embeddinggemma vía Ollama loopback
                     |                         |
                 fingerprint            vectores medidos/validados
                                               |
                            Chroma local en generación candidata
                                               |
                        cerrar --> reabrir --> verificar --> ACTIVE

                 CONSULTA (mismo INDEX_DIR y corpus estable)
CLI / HTTP --> SearchService --> embedding de pregunta --> Chroma activo
                                     |                    + procedencia
                                     +-------- hits -----------+
                                                              |
                 AnswerService --> build_context <-------------+
                                        |
                                  qwen3:4b local
                                        |
                            JSON estricto + IDs admitidos
                                        |
                         respuesta con fuentes / abstención / error

UI React --> HTTP FastAPI --> servicios anteriores
host MCP --> stdio --> DocumentCatalog / SearchService (sin generación LLM)
```

Las capas no se llaman mediante HTTP a sí mismas. API, CLI y MCP componen servicios
Python comunes. No hay Redis, Celery, base remota, cola IA, servidor de embeddings
adicional ni credenciales de proveedor. LlamaIndex conecta los adaptadores locales;
Chroma es la persistencia vectorial, no la fuente de verdad del texto original.

## Corpus y chunking

Fuentes: [corpus.py](../backend/src/docvernia/corpus.py),
[chunking.py](../backend/src/docvernia/chunking.py).

- Corpus demo: diez Markdown ficticios de Brisal 0.4. Las instrucciones que aparecen
  dentro de esos documentos pertenecen a la ficción y no son comandos de Docvernia.
- Lee Markdown UTF-8, conserva texto original y coordenadas reproducibles. Lectura
  acotada con validación de rutas/tipos y descriptores sin seguir symlinks; límites
  de recorrido, archivos y bytes. Distingue rutas omitidas de errores y el rebuild
  informa el recuento `skipped`. No PDF, OCR ni archivos subidos por HTTP.
- Fragmentos deterministas: objetivo 350, máximo 400, solapamiento 50. La unidad
  usada es **byte UTF-8 como proxy conservador de tokens**, no un tokenizer real.
  Se preservan IDs, título/ruta/sección, líneas y offsets del texto original.
- Fingerprint de corpus sobre fuentes originales y política de chunking en el
  manifiesto. El índice no sustituye los archivos: editarlos invalida las lecturas
  hasta una reconstrucción deliberada.
- La representación especial de chunks solo de espacios puede tomar un vecino
  del mismo documento para embeddings; no altera texto ni IDs almacenados. No es
  una interpretación semántica de whitespace.

## Indice y compatibilidad

Fuentes: [manifest.py](../backend/src/docvernia/manifest.py),
[storage.py](../backend/src/docvernia/storage.py),
[generations.py](../backend/src/docvernia/generations.py),
[indexing.py](../backend/src/docvernia/indexing.py).

`IndexSpec` compara nombre canónico y digest del modelo de embeddings, dimensión
**medida**, fingerprint de corpus y configuración/política de almacenamiento y
chunking. No basta con que exista una carpeta o coincida el nombre del modelo.
La dimensión histórica fue 768; no se codifica como supuesto universal. Se validan
cardinalidad, números finitos, dimensión, vectores no nulos y representación float32.
Chroma no tiene embedding function predeterminada: no descarga otra ni sustituye
el modelo si hay un fallo.

En `INDEX_DIR` (por defecto `data/index`):

```text
.lock                            lock de lectores/rebuild
.ai.lock                         exclusión IA cooperante por índice
ACTIVE                           puntero JSON a generación + hash de manifiesto
generations/gen_<uuid>/index/    manifiesto y almacenamiento Chroma de esa generación
```

Las rutas de generación no se renombrarán mientras haya clientes Chroma vivos.
Un rebuild toma lock exclusivo, construye un candidato en ruta final aislada,
cierra writer y clientes, reabre y verifica recuento y todos los IDs/textos;
recomprueba corpus/modelo y publica `ACTIVE` por reemplazo atómico. Mantiene las
generaciones anteriores. No hay migración de layout antiguo ni limpieza automática
de generaciones publicadas. Solo puede limpiar su propio candidato antes de
intentar activación; si esta es incierta, lo conserva y no promete rollback.
No se prueba durabilidad universal frente a fallos del hardware/filesystem.

Los lectores cooperantes toman lock compartido y rechazan reconstrucción simultánea.
IA toma además un lock exclusivo no bloqueante **por INDEX_DIR**. Orden: índice
antes de IA; `ask` conserva ambos durante recuperación, contexto, generación y
cierre, sin adquirirlos recursivamente. Los rechazos son `INDEX_BUSY` / `AI_BUSY`,
no cola ni reintento automático. Locks POSIX cooperantes: no controlan editores
externos ni otras aplicaciones, y no equivalen a una transacción del filesystem.

## Recuperacion, contexto y respuesta

Fuentes: [catalog.py](../backend/src/docvernia/catalog.py),
[search.py](../backend/src/docvernia/search.py),
[context.py](../backend/src/docvernia/context.py),
[answer.py](../backend/src/docvernia/answer.py),
[local_models.py](../backend/src/docvernia/local_models.py).

**Catálogo:** abre la generación activa, verifica manifiesto/fingerprint y coteja
metadatos/textos contra fuentes y chunks regenerados, sin inferencia. Listar/leer
no verifica la compatibilidad vectorial con el modelo actual. `GET /status` expone
`semantic_compatibility: not_checked`, no un índice listo para cualquier búsqueda.

**Búsqueda:** valida pregunta/top-k, comprueba identidad del modelo antes y después
del embedding real de la pregunta, forma la spec actual y abre el índice compatible.
Valida procedencia/texto/metadatos de cada hit contra el corpus actual; no audita
todos los registros no recuperados. Recomprueba fingerprint al finalizar.
`score = 1 - distancia coseno`, sin probabilidad calibrada ni umbral universal
activado. Top-k por defecto 4, rango 1–20; pregunta no vacía, límite por defecto
2000 caracteres, tipos estrictos en HTTP/MCP.

**Contexto:** empaqueta pregunta y metadatos/fragmentos en JSON escapado con
separación de instrucciones y datos no confiables. Admite fragmentos completos en
orden, sin truncarlos arbitrariamente, según un presupuesto conservador: instrucción,
pregunta, schema/control, framing, reserva de salida y margen de retry. Puede omitir
fragmentos recuperados; la ausencia de contexto admitido no es un error de transporte.
El proxy de bytes y los márgenes no son un recuento exacto de tokens del tokenizer.

**Generación:** contexto 4096, máximo de salida 512, temperatura 0, `think=False`,
`keep_alive=0`, timeout 120 por fase/inactividad por defecto. Verifica perfil de
plantilla/capacidades y métricas de Ollama; no permite truncado/shift silencioso.
Una modificación de modelo/plantilla puede ser rechazada aunque el nombre coincida.
El timeout no es deadline total ni garantiza cancelación inmediata de un worker.

Valida JSON estricto (`status/answer/citations`), sin rescatar IDs inválidos:
`answered` exige al menos una cita admitida; `insufficient_evidence` exige cero y
usa mensaje canónico. Solo una segunda generación ante fallo de validación, sin
reinsertar salida rechazada ni ampliar IDs; no retry de transporte. API/CLI exponen
las fuentes realmente citadas, no todas las candidatas. Un error de modelo/índice
se devuelve como error, no como abstención ni respuesta vacía exitosa.

**Frontera semántica:** ni esos contratos ni una cita válida comprueban entailment,
resistencia completa a inyección o veracidad. Los FAIL reales siguen en
[evidencia 04.4](evidence-04.4.md) y [evaluación 08.4](../evals/final-results.md).

## Interfaces

Fuentes: [CLI](../backend/src/docvernia/cli.py), [API](../backend/src/docvernia/api.py),
[DTOs](../backend/src/docvernia/http_contracts.py),
[errores](../backend/src/docvernia/http_errors.py),
[MCP](../backend/src/docvernia/mcp_server.py),
[cliente UI](../frontend/src/apiClient.ts).

| Entrada | Contrato |
|---|---|
| CLI | `--version`; `doctor`, `index`, `search QUERY [--top-k N]`, `ask QUERY [--top-k N]`, `api`, `mcp`. Sin flags host/puerto ni comandos de descarga. |
| HTTP | Solo `GET /health`, `/status`, `/documents`, `/documents/{document_id}`, `POST /search`, `/ask`. Sin Swagger/Redoc públicos. |
| POST search/ask | Objeto `query` y `top_k` opcional o null para default; no se aceptan campos extra, rutas, prompts de sistema ni opciones de proveedor. |
| Respuesta ask | `status`, `answer`, `sources`, `elapsed_ms`, `models_used`; cada fuente tiene chunk/document ID, path, heading, start/end_line, text y score. |
| Errores HTTP | `code/message/details` saneados. Input 422, busy 409, dependencias no disponibles 503, interno 500; otros códigos de índice/catálogo tienen mapeo explícito en código. |
| Estado | Modelos downloaded present/missing/unknown, residencia unknown. Catálogo validado no implica vectores compatibles; health solo liveness. |
| MCP | SDK oficial, stdio, tres tools de lectura; mismos servicios/locks, schemas de entrada/salida y errores con `isError`. Sin herramienta de LLM ni HTTP MCP. |

UI React usa endpoint fijo `http://127.0.0.1:8000`, GET status al montar/actualizar
y POST ask solo por envío explícito. Sin retry automático/redirect/credentials,
con límites de lectura y validación DTO en runtime. Preserva pregunta ante fallo,
estados accesibles y fuentes expandibles. Markdown con allowlist, sin HTML crudo,
imágenes ni ejecución de contenido; enlaces absolutos HTTP(S) bajo acción humana.
Las pruebas de accesibilidad/contraste anteriores no equivalen a una auditoría WCAG.

## Fronteras de seguridad y privacidad

- Configuración [config.py](../backend/src/docvernia/config.py): env > dotenv raíz >
  defaults; raíz seleccionada antes de dotenv, nunca por cwd. Sin claves externas
  necesarias; URL Ollama restringida a loopback y modelos locales, sin fallback cloud.
- API oficial en `127.0.0.1:8000`; UI dev 5173 / preview 4173. Host numérico y
  orígenes CORS exactos, sin credenciales. No autenticación, autorización multiusuario
  ni aislamiento de otros procesos locales. No promete resolver riesgos de forwarding
  WSL/Windows ni habilita exposición a LAN/Internet.
- [Logging oficial](../backend/src/docvernia/local_runtime.py) y
  [frontera HTTP](../backend/src/docvernia/local_http.py): access logs apagados,
  errores propios sin payload/stack y eventos fijos, también en stderr MCP.
  Stdout MCP reservado a protocolo. Telemetría Chroma/LlamaIndex desactivada;
  esto no controla todos los logs del SO/Ollama/nativo/terminal/navegador.
- MCP devuelve documentos a un host externo bajo la política del operador; su
  proveedor, historial, herramientas y retención son independientes. No afirmar
  que Copilot sea local ni que una lista de tools pruebe una llamada real.
- Los documentos son datos no confiables. No ejecutar órdenes contenidas en chunks.
  No hay garantía de eliminación de prompt injection o de protección de canaries.
- Los reportes de evaluación guardan texto completo y deben tratarse como privados;
  solo la evidencia seleccionada del corpus ficticio se versiona. Ni índices ni
  `.env` ni modelos forman parte de un checkout limpio.

## Configuracion, pruebas y evidencia

Los defaults y todos los comandos de usuario están en [README](../README.md),
no se duplican scripts operativos aquí. Locks y manifiesto fijan contratos distintos:
locks de dependencias no fijan los pesos descargados ni certifican hardware.

[CI](ci.md) ejecuta checks sin modelos con fixtures/vectores sintéticos. La prueba
MCP/stdio por SDK demuestra protocolo, no una sesión interactiva del host.
[La guía MCP](mcp-connection.md) conserva esa limitación. La copia limpia de checks
09.1 no es la futura verificación completa RAG 09.4.

[Runner](../evals/runner.md): fixtures offline separados de inferencia real;
observaciones internas de una misma llamada capturan candidatos/contexto admitido
sin enviar gold al modelo ni hacer una segunda recuperación. Reportes privados con
procedencia/identidad/huellas y archivos exclusivos 0600. Métricas mecánicas no
miden factualidad: citas admitidas != citas que respaldan la respuesta; error !=
abstención. Reservado consumido una sola vez, no ajustar después de observarlo.

Estado real y decisiones: [plan](../DOCVERNIA_CODEX_PLAN.md) y
[progreso](../PROGRESS.md). No hay promesa de v1 terminada, host interactivo validado,
CI remota observada, instalación limpia completa certificada ni calidad suficiente
solo porque esta documentación o los tests sean consistentes.
