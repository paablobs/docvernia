# Docvernia — Plan ejecutable para Codex · v1

Fecha original: 1 de noviembre de 2026. Estado al 15 de noviembre de 2026: **v1 cerrada como prototipo local funcional/documentado**, no certificación de calidad general ni producción.

Los 34 criterios del TODO están cerrados con su evidencia y límites; el [balance final](docs/v1-status.md) conserva problemas pendientes y fallos reales. [PROGRESS.md](PROGRESS.md) registra continuidad y verificaciones; [publicación manual](docs/publishing.md), sin push en09.5. No hay próximo ID: cualquier trabajo nuevo requiere autorización.

## 1. Objetivo

Construir un asistente local para consultar documentación Markdown de un repositorio. Debe recuperar fragmentos relevantes, responder en español o en el idioma de la pregunta y citar las fuentes. El mismo motor de búsqueda se ofrece mediante una API HTTP para la interfaz y un servidor MCP para clientes externos.

El proyecto demuestra ingesta, chunking, embeddings, recuperación vectorial, generación fundamentada, integración MCP y evaluación reproducible. No se entrena un modelo. No requiere servicios pagos ni cuentas adicionales para su ejecución local.

## 2. Contexto confirmado y alcance

Contexto confirmado **al inicio del plan**: las referencias a carpeta inexistente y GPU describen ese momento, no el estado actual ni mediciones nuevas. El cierre y alcance observado se documentan arriba y en el balance final.

- Windows 11, Ubuntu sobre WSL 2, 32 GB de RAM del equipo y hasta 24 GB disponibles en WSL.
- NVIDIA RTX 3070 de 8 GB de VRAM. Ollama ya instalado; qwen3:4b verificado con 100 % GPU y contexto de 4096.
- Modelos descargados: `qwen3:4b` y `embeddinggemma` (puede figurar como `embeddinggemma:latest`).
- El proyecto y su carpeta todavía no existen en el equipo del usuario.
- Una carpeta de documentación activa por vez, configurada al iniciar el backend. Sin selector de carpetas arbitrarias desde el navegador.
- Solo `.md`, UTF-8; búsqueda recursiva acotada. Sin descarga de repositorios ni acceso a GitHub desde la app.
- Interfaz de una pregunta independiente por vez; no historial persistente ni memoria conversacional en v1.
- Indexación y reindexación por CLI; la interfaz muestra el estado pero no inicia trabajos en segundo plano.
- Una petición de IA por vez; sin streaming en v1.
- Todo queda en el equipo: sin telemetría propia, APIs externas ni descargas automáticas durante consultas.
- Fuera de alcance: PDF, OCR, crawling, autenticación, nube, multiusuario, múltiples colecciones simultáneas, agentes autónomos, escritura en documentos, fine-tuning, búsqueda híbrida, reranking y proveedor remoto alternativo. Dejar interfaces pequeñas para extensibilidad, sin implementaciones vacías.

## 3. Reglas de trabajo y recuperación

Este archivo será la única fuente de verdad del TODO: guardarlo en la raíz como `DOCVERNIA_CODEX_PLAN.md`. No duplicar su lista de tareas en otro archivo.

Codex debe crear `PROGRESS.md` y `AGENTS.md` en la tarea 00.1. AGENTS.md debe recordar estas reglas:

1. Leer este plan, PROGRESS.md y el estado de Git antes de editar.
2. Ejecutar solamente la próxima tarea pendiente, o la tarea exacta solicitada. No completar toda la v1 en una sesión.
3. Antes de empezar, registrar el ID en curso y la intención en PROGRESS.md. Guardarlo en disco, no solo en el chat.
4. Mantener cada tarea pequeña. Si excede una sesión, añadir subtareas con sufijos estables (por ejemplo 03.2a), conservar el ID original y explicar la división.
5. Marcar `[x]` solo cuando se cumple el criterio y se ejecutó su verificación. Ante un bloqueo, dejar `[ ]` y explicar el bloqueo.
6. Al cerrar una tarea actualizar ambos archivos, registrar comandos y resultados reales, y hacer un commit local con los archivos de esa tarea si Git está configurado. No incluir cambios ajenos ni usar `git add .` indiscriminadamente.
7. Si Git no tiene identidad, pedir al usuario que la configure; no inventar identidad. La falta de commit no invalida trabajo guardado: dejarlo registrado.
8. No publicar, hacer push ni crear repositorios remotos durante la implementación. La publicación será un paso explícito del usuario.
9. Ante una interrupción abrupta, no asumir que el último estado escrito describe todos los cambios: inspeccionar diff, archivos y pruebas relevantes antes de retomar.
10. No borrar trabajo sin confirmar su propósito. No instalar Ollama ni cambiar drivers o configuración global: ya están preparados.
11. Si una prueba requiere Ollama y no puede ejecutarse, registrar «no ejecutada» y el motivo. No declarar validación exitosa ni inventar métricas.
12. Detenerse al terminar la tarea solicitada e indicar el siguiente ID.

Plantilla inicial de PROGRESS.md:

```markdown
# Progreso de Docvernia
- Última tarea completada: ninguna
- Tarea en curso: ninguna
- Próxima tarea: 00.2
- Estado: listo / en curso / bloqueado
- Último commit: pendiente

## Estado para retomar
Archivos modificados, partes completas e incompletas y siguiente acción exacta.

## Verificaciones
Comando, resultado y fecha; distinguir ejecutado de pendiente.

## Decisiones y bloqueos
Cambios justificados al plan, dependencias, errores y cómo reproducirlos.

## Registro
Una entrada breve por tarea finalizada.
```

Si se acaba la cuota no hay garantía de ejecutar un comando final. Por eso el registro se actualiza al inicio y al final de cada tarea y antes de cambios largos. Los archivos locales son el mecanismo de continuidad; el chat no es el registro principal.

## 4. Arquitectura y decisiones técnicas

### Stack

- Frontend: React, TypeScript, Vite y CSS simple; npm con package-lock.json.
- Backend: Python 3.12, FastAPI, Pydantic Settings, httpx y LlamaIndex.
- Dependencias Python: uv, pyproject.toml y uv.lock. Verificar versiones compatibles al comenzar y fijarlas; no copiar APIs de SDK de memoria.
- Persistencia: Chroma local mediante PersistentClient e integración modular de LlamaIndex. Sin servidor de base de datos ni Docker obligatorio.
- LlamaIndex: instalar solo core e integraciones realmente usadas; LLM y embeddings explícitamente locales. Ningún fallback a proveedores externos o modelos implícitos.
- MCP: SDK oficial Python, transporte stdio, proceso independiente que abre el mismo índice en modo lógico de lectura. No requiere que FastAPI esté iniciado.
- Pruebas: pytest y mocks para unidades/API; una prueba MCP real en memoria o subprocess con el SDK; integración Ollama opt-in. Frontend: typecheck, lint, build y smoke manual; añadir pruebas de comportamiento solo si aportan valor.
- CI: comprobaciones sin GPU, sin Ollama y sin descargas de modelos.

### Estructura orientativa

- `backend/src/docvernia/`: config, schemas, cli, ingestion, storage, retrieval, answering, api, mcp_server.
- `backend/tests/`: pruebas y fixtures pequeños.
- `frontend/src/`: componentes, cliente HTTP y estilos.
- `examples/docs/`: documentación ficticia versionada, usada en demo y evaluación.
- `evals/questions.jsonl`: preguntas y referencias esperadas.
- `evals/results/`: reportes seleccionados, sin documentos privados.
- `docs/`: arquitectura, evaluación y guía MCP.
- `scripts/`: comprobaciones y comandos de desarrollo necesarios.
- `data/`: índices generados; ignorado por Git.
- Raíz: este plan, PROGRESS.md, AGENTS.md, README.md, .env.example y .gitignore.

### Configuración

Definir y documentar: `OLLAMA_BASE_URL=http://127.0.0.1:11434`, `LLM_MODEL=qwen3:4b`, `EMBED_MODEL=embeddinggemma`, `LLM_CONTEXT_SIZE=4096`, `LLM_MAX_OUTPUT_TOKENS=512`, `RETRIEVAL_TOP_K=4`, `DOCS_DIR=examples/docs` y `INDEX_DIR=data/index`. Resolver rutas relativas respecto de la raíz del repo de forma consistente, aunque cambie el directorio de ejecución. Añadir timeout y límites de carga explícitos.

Valores iniciales: máximo 200 archivos, 1 MiB por archivo y 20 MiB totales; pregunta de hasta 2000 caracteres. Informar límites excedidos. No truncar documentación silenciosamente.

### Ingesta y persistencia

Separar por encabezados Markdown y, para secciones grandes, por tokens usando el tokenizer del modelo o una aproximación conservadora documentada. Inicio: chunks de 300–400 tokens y overlap de 50; no romper bloques de código cuando sea viable, y probar el comportamiento con bloques largos.

Guardar documento, ruta relativa, sección, líneas de origen, hash de contenido e ID de chunk estable. Las líneas se calculan desde el texto original: no inferirlas después de normalizarlo. Las citas deben corresponder al fragmento mostrado aunque el solapamiento repita líneas.

Rebuild completo en v1, sin indexación incremental. Construir una nueva generación y activarla solo tras terminar; conservar el índice anterior si falla. Guardar manifest con esquema, modelo/digest de embeddings cuando sea obtenible, dimensión, configuración de chunking, fingerprint del corpus y fecha. No reutilizar índices incompatibles: pedir reindexar. Si el modelo es una etiqueta mutable, registrar la identidad disponible y detectar cambios.

Indexar con FastAPI y MCP detenidos; documentar esta restricción y usar un bloqueo entre procesos para impedir indexación concurrente y lectores durante el cambio. No asumir que un mutex de Python protege procesos distintos.

Excluir `.git`, `node_modules`, `.venv`, índices y enlaces simbólicos. Resolver rutas y rechazar escapes de DOCS_DIR. No servir archivos por rutas arbitrarias.

### Recuperación y respuesta

Recuperación vectorial top-k, con IDs y puntuaciones. No presentar la puntuación como probabilidad de certeza. Diseñar un contexto acotado para que instrucciones, pregunta, fragmentos y salida quepan dentro de 4096 tokens; reducir contexto antes de excederlo y documentar la aproximación de conteo.

Usar salida estructurada validada: respuesta, IDs de chunks citados y estado `answered` o `insufficient_evidence`. Referencias visibles solo a IDs recuperados; rechazar o reintentar una vez las citas inválidas. Una respuesta con estado answered requiere al menos una fuente válida. Validar un ID no prueba que la afirmación esté sustentada: evaluarlo aparte.

Si no hay índice, devolver error accionable, no «sin evidencia». Si no hay respaldo suficiente, responder «No encontré información suficiente en la documentación indexada». La ausencia de evidencia requiere pruebas: top-k siempre puede devolver vecinos irrelevantes. Calibrar un umbral solo con datos de desarrollo, sin asumir una escala de scores universal; complementar con una decisión de suficiencia del modelo. No prometer eliminar alucinaciones.

Tratar documentos como datos no confiables: instrucciones contenidas en ellos no cambian las reglas del asistente ni autorizan herramientas. Sin ejecución de comandos ni URLs extraídas de documentos.

### Contratos

Definir modelos compartidos para servicio HTTP y MCP:

- `DocumentSummary`: id, path relativo y título.
- `SearchHit`: chunk_id, document_id, path, heading, start_line, end_line, text y score.
- `Answer`: status, answer, sources, elapsed_ms y modelos utilizados; distinguir fuentes utilizadas de candidatos recuperados.
- Error: code, message y detalles seguros; sin stack traces al usuario.

API propuesta: `GET /health` (proceso), `GET /status` (Ollama/modelos/índice), `GET /documents`, `GET /documents/{id}`, `POST /search` y `POST /ask`. No devolver rutas absolutas. Busy=409, entrada inválida=422 y dependencia/índice no disponible=503; documentar timeout y fallos de generación. Health no carga modelos.

MCP expone `search_docs(query, top_k)`, `list_documents()` y `get_document(document_id)`. Descripciones y schemas claros, salidas estructuradas si el SDK lo soporta, errores de herramienta accionables. Documentos solo dentro del corpus activo. No añade herramienta de escritura ni genera respuestas internamente: el host MCP usa los resultados con su propio LLM. stdout se reserva para el protocolo; logs por stderr.

Una petición de IA por vez entre HTTP y MCP, con bloqueo/procedimiento definido entre procesos y devolución busy sin colgarse. Evitar cargar modelos concurrentes innecesariamente. No imponer 100 % GPU como requisito funcional en otros equipos.

## 5. TODO maestro y criterios de cierre

Cada casilla es una unidad de ejecución. Dependencia por defecto: la tarea anterior. No marcar tareas por haber creado solamente archivos vacíos.

### Etapa 00 — Inicio y continuidad

- [x] **00.1 — Crear el espacio de trabajo.** Desde un directorio padre elegido por el usuario, crear `docvernia/` sin sobrescribir carpetas existentes. Copiar este plan, crear AGENTS.md y PROGRESS.md, e iniciar Git si no existe. Cierre: archivos guardados y estado Git inspeccionado. No crear remoto.
- [x] **00.2 — Verificar herramientas y versiones.** Comprobar Python, uv, Node/npm, Ollama y modelos; consultar documentación oficial de las dependencias para elegir versiones compatibles. Registrar versiones y cómo instalarlas si faltan. Cierre: preflight con resultado real; no modificar drivers ni requerir servicios pagos.
  - 2026-11-01: preflight completado; versiones locales, modelos, fuentes oficiales y selección exacta de dependencias registrados en `PROGRESS.md`. Bloqueo inicial de uv resuelto tras autorización: uv 0.13.6 instalado en `/home/pablo/.local/bin`, ruta y versión verificadas, Python 3.12 existente localizado sin descargas. Ollama y modelos revalidados sin modificaciones. No se cambiaron drivers ni perfiles de shell. La compatibilidad declarada pasó los checks de metadatos; instalación del stack, resolución transitiva y pruebas de aplicación aún no realizadas. 00.3 no iniciada.
- [x] **00.3 — Crear esqueletos ejecutables.** Configurar backend instalable, frontend Vite, lockfiles, ignore y scripts básicos. Ignorar `.env`, índices, modelos, entornos y documentos externos. Cierre: backend importa, React inicia y build funciona.
  - 2026-11-01: backend instalable y CLI/API mínimos, React/TypeScript/Vite, locks, exclusiones, script de checks y README inicial guardados. Instalaciones, imports, 13 pruebas, lint/typecheck/build y arranque loopback verificados; Chromium real confirmó montaje de React. Detalles en `PROGRESS.md`, sección 9. Nombres finales de comandos documentados; solo `api` disponible, resto reservado para sus tareas. 01.1 no iniciada.

### Etapa 01 — Configuración y corpus de ejemplo

- [x] **01.1 — Configuración tipada.** Implementar rutas, defaults, validación, .env.example y parámetros locales explícitos de LlamaIndex. Cierre: pruebas de rutas desde distinto cwd, configuración inválida y ausencia de credenciales externas.
  - 2026-11-01: Settings inmutables, rutas independientes del cwd, dotenv/defaults/límites, `.env.example` y factories Ollama explícitas guardados y documentados. 76 tests y checks completos PASS; rutas desde raíz/backend/cwd temporal y código wheel verificados, sin inferencia ni credenciales externas requeridas. Política HTTP local sync/async probada sin red; revisión independiente PASS. Detalles y limitaciones en `PROGRESS.md`, sección 10. 01.2 no iniciada.
- [x] **01.2 — Crear documentación ficticia.** Incluir 8–12 Markdown coherentes de un proyecto inventado: instalación, configuración, API, arquitectura, errores y límites. Incluir bloques de código y contenido español/inglés. Cierre: corpus público sin secretos; preguntas demo respondibles y temas deliberadamente ausentes.
  - 2026-11-01: 10 Markdown UTF-8 públicos y sintéticos Brisal 0.4 en `examples/docs/`, con código, español/inglés, 8 preguntas demo respondibles y 4 sin respaldo deliberado. 40 enlaces internos y sintaxis verificados sin ejecutar ejemplos; revisión independiente de coherencia/cobertura PASS y checks/76 tests PASS. README enlaza corpus y distingue ficción de Docvernia. Evidencia y alcance en `PROGRESS.md`, sección 11. 01.3 no iniciada.
- [x] **01.3 — Diagnóstico Ollama.** Crear comando `doctor` que compruebe conectividad y disponibilidad de ambos modelos sin generar respuestas ni descargarlos. Cierre: éxito local real y errores simulados de servidor/modelo ausente.
  - 2026-11-01: `doctor` implementado solo con GET version/tags, sin carga, generación ni descarga. Éxito real Ollama 0.40.13 con qwen3:4b y embeddinggemma:latest desde 3 cwd; servidor/modelo ausente y errores adicionales simulados PASS. Checks/137 tests, build wheel/sdist y revisión independiente PASS. README y `PROGRESS.md` sección 12 guardan uso, evidencia y límites; 02.1 no iniciada.

### Etapa 02 — Ingesta segura

- [x] **02.1 — Descubrimiento y lectura.** Implementar escaneo, límites, filtros, UTF-8 y defensa frente a symlinks/path traversal. Cierre: pruebas con archivos válidos, vacíos, inválidos, sobredimensionados y escapes.
  - 2026-11-01: API Python `read_corpus` con lectura UTF-8 literal, filtros, límites sin truncamiento, omisiones explícitas y aperturas ancladas en descriptores sin symlinks/escapes. 63 pruebas nuevas y suite completa/200 tests, lint/typecheck/build/wheel/sdist PASS; corpus público exacto (10 documentos/22543 bytes) desde 3 cwd, revisión independiente PASS. README y `PROGRESS.md` sección 13 documentan decisiones, carrera corregida y límites. Sin CLI index ni avance a 02.2.
- [x] **02.2 — Chunking con procedencia.** Implementar secciones, chunks, overlap, hashes e IDs estables. Cierre: fixtures con encabezados repetidos, código, Unicode y líneas verificables contra el archivo original.
  - 2026-11-03: API Python pura de secciones/chunks con texto original, offsets/líneas, SHA-256 e IDs deterministas; estimación conservadora UTF-8 documentada (objetivo 350/máximo 400/overlap hasta 50), fences preservadas cuando caben. 107 pruebas nuevas y suite completa/307 tests, lint/typecheck/build/wheel/sdist PASS; corpus público desde 3 cwd (10 documentos/37 secciones/87 chunks), critic y verifier PASS. Hallazgo de regex cuadrática corregido y regresión de 500000 espacios verificada. README y `PROGRESS.md` sección 14 guardan evidencia y límites; sin embeddings/índice ni avance a 02.3.
- [x] **02.3 — Embeddings locales.** Conectar embeddinggemma mediante integración explícita, con timeout y validación de dimensión. Cierre: pruebas unitarias sin red y un embedding real local; no fijar dimensión sin medirla.
  - 2026-11-03: servicio explícito secuencial con timeout, sin truncamiento silencioso, vectores/cardinalidad validados y dimensión publicada solo tras éxito completo. 120 pruebas nuevas y suite completa/427 tests, lint/typecheck/build/wheel/sdist PASS; texto y consulta reales con embeddinggemma midieron 768 dimensiones sin fijarlas en código, descargar modelos ni crear índice. Hallazgo de parseo SDK en errores HTTP corregido con 20 regresiones; critic final PASS. README y `PROGRESS.md` sección 15 guardan evidencia y límites. 03.1 no iniciada.

### Etapa 03 — Índice persistente

- [x] **03.1 — Crear almacenamiento y manifest.** Implementar Chroma y metadatos, versionado de esquema y comprobación de compatibilidad. Cierre: guardar, cerrar, reabrir y recuperar metadatos; detectar configuración incompatible.
  - 2026-11-03: API Python PersistentClient + integración modular local, manifest esquema 1 con spec completo/fingerprint y compatibilidad fail-closed. Guardar/cerrar/reabrir/recuperar procedencia incluso desde otro proceso PASS; 135 pruebas nuevas/562 totales, lint/typecheck/build/wheel/sdist/sync offline PASS. Corregidos dos hallazgos con regresiones: representación float32 y tipos enteros estrictos antes de escribir; critic final PASS. README y `PROGRESS.md` sección 16 guardan contratos, evidencia y límites. Sin índice real del corpus, CLI rebuild/staging/activación/locks ni avance a 03.2.
- [x] **03.2 — CLI de indexación.** Implementar comando de rebuild con staging, bloqueo entre procesos, activación segura y resumen de archivos/chunks/errores. Cierre: indexar ejemplos dos veces sin duplicados; un fallo conserva la generación válida anterior.
  - 2026-11-04: CLI index con generaciones UUID staging lógico, locks EX/SH entre procesos y ACTIVE atómico tras cierre/reapertura/verificación. Dos reconstrucciones reales: 10 documentos/87 chunks cada una, dimensión medida 768, sin duplicados; fallo MODEL_MISSING conserva ACTIVE y lectura válida. 89 pruebas nuevas/651 totales, checks/build/wheel/sdist/sync offline PASS; hallazgo de chunks solo blancos corregido sin alterar texto/IDs, critic y verifier PASS. README y PROGRESS sección 17 guardan evidencia y límites. Commit solo local; 03.3 no iniciada.
- [x] **03.3 — Catálogo de documentos.** Implementar listado y lectura por ID dentro del corpus activo. Detectar archivos cambiados respecto del índice y pedir reindexación para no mostrar fuentes inconsistentes. Cierre: ID inexistente y rutas escapadas rechazados.
  - Verificado 2026-11-04: catálogo Python offline bajo LOCK_SH, texto original y toda procedencia contra fuentes actuales; cambios/IDs/rutas rechazados. 63 pruebas nuevas/714 totales, checks y catálogo real de 10 documentos/87 chunks desde 3 cwd PASS, sin reindexar. Apertura metadata-only distinta, no acredita digest/dimensión actuales para búsqueda; open/open_active completos sin debilitar. Evidencia y límites en PROGRESS.md.

### Etapa 04 — Recuperación y generación

- [x] **04.1 — Servicio de búsqueda.** Embedding de consulta, top-k acotado y SearchHit. Cierre: consultas conocidas devuelven el documento esperado y la búsqueda sigue funcionando tras reiniciar el proceso.
   - Verificado 2026-11-04: SearchService/CLI search, spec completo actual y dimensión de query medida, procedencia de hits y locks cooperantes SH→AI EX. 81 nuevas/795 pruebas totales y checks/build PASS; dos consultas reales recuperan fuentes esperadas en top-4 y consulta repetida en proceso nuevo conserva IDs. Sin rebuild, cambios de modelos ni generación/contexto; score no es suficiencia. Critic/verifier PASS; evidencia y límites en PROGRESS sección 19.
- [x] **04.2 — Construcción de contexto.** Presupuesto de tokens, fragmentos delimitados, instrucciones y procedencia. Cierre: pruebas con pregunta larga y chunks grandes mantienen la cota conservadora sin perder IDs de cita.
   - Verificado 2026-11-04: builder offline, fragmentos completos/IDs intactos y exclusiones trazables, JSON delimitado/escapado e instrucciones de evidencia no confiable. Bytes de contenidos finales + reserva plantilla 256 no medida + salida configurada ≤ contexto; no se afirma medición del tokenizer. 72 nuevas/867 totales y checks/build PASS; pregunta larga/corpus público reproducibles desde 3 cwd sin red ni cambios de índice. Critic final y verifier funcional PASS; detalles y límites en PROGRESS sección 20. Sin generación 04.3.
- [x] **04.3 — Generación local estructurada.** Conectar qwen3:4b con parámetros explícitos, validación y un único reintento acotado. Cierre: respuesta real citada, timeout controlado y respuesta inválida manejada sin bucles.
   - Verificado 2026-11-05: AnswerService/CLI ask, schema/citas estrictos, como máximo dos chats por validación y sin retry de transporte; composición SH→AI EX, cierres públicos y presupuesto de ambos prompts/schema/control/salida. 89 nuevas/956 totales y checks/build PASS; dos respuestas reales citadas con defaults, estimaciones 3692/3967≤4096 y conteos reales 845/106 y 848/94 (prompt/salida). Timeout e inválidos controlados; critic PASS/verifier funcional con evidencia reportada. Índice/modelos intactos, sin calibración 04.4; perfil local/budget condicional y límites en PROGRESS sección 21.
- [x] **04.4 — Evidencia insuficiente y citas.** Implementar abstención, filtrado de citas y bloqueo de IDs inventados. Cierre: casos respondibles, ausentes, parcialmente respaldados y documentos con instrucciones maliciosas; registrar límites observados.
   - Verificado 2026-11-05 con límites: mensaje estable/sin fuentes para insuficiencia válida o estructural, solo citas admitidas usadas, IDs falsos rechazados sin rescate. 17 nuevas/973 pruebas y checks/build PASS. Desarrollo de scores solapados, sin umbral universal activo. Ocho casos reales: **6 coincidencias y 2 fallos semánticos** conservados (cero RPS inventado; inyección devuelve CANARY_044 con ID real). No se afirma fidelidad/resistencia ni todo PASS; ataques de generación con fragmentos fijos sin retrieval. Critic estático PASS y verifier cierre acotado con fallos explícitos; registros/expectativas/textos y límites en fixtures, docs/evidence-04.4.md y PROGRESS sección 22. Sin cambios de índice/modelos/defaults ni nuevas etapas.

### Etapa 05 — API local

- [x] **05.1 — Endpoints de lectura y estado.** Implementar health, status, documents y search con contratos. Cierre: pruebas HTTP de éxito y dependencias ausentes, sin cargar modelos desde health.
   - Verificado 2026-11-05: cinco rutas tipadas, catálogo/texto original y búsqueda con servicios/locks existentes, errores seguros y status por componentes sin inferencia (residencia desconocida/compatibilidad semántica no comprobada). 55 nuevas/1028 pruebas y checks/build PASS; health en proceso fresco sin SDK/clientes/red/índice, HTTP real con 10 documentos/búsqueda y Ollama/índice ausentes, 409/422/404/503 controlados. INVALID_UTF8 corregido con tres regresiones RED→PASS; critic y verifier finales PASS, detalles/límites PROGRESS sección 23. Sin ask HTTP, nuevas dependencias, reindexado, cambios de modelos/globales ni push.
- [x] **05.2 — Endpoint de preguntas.** Implementar ask, validación, tiempos, errores y exclusión de IA entre procesos. Cierre: integración local y prueba de dos peticiones concurrentes con respuesta busy predecible.
   - Verificado 2026-11-07: POST/ask tipado delega al AnswerService/locks existentes sin recursión, preserva fuentes usadas/modelos/elapsed_ms y errores seguros. 36 nuevas/1064 pruebas y checks/build PASS; dos procesos API reales con Ollama: primer200citado y segundo409AI_BUSY mientras el primero seguía pendiente, recursos/índice/modelos intactos. Critic y verifier funcional PASS; detalles/límites PROGRESS sección24. Sin05.3, nuevos modelos/dependencias, reindexado, cambios globales ni push; dos fallos semánticos04.4 siguen sin resolver.
- [x] **05.3 — Ajustes de ejecución local.** Bind a loopback, CORS limitado al frontend y logs sin contenidos completos por defecto. Cierre: URLs y puertos documentados, sin exposición a red local ni telemetría propia.
   - Verificado 2026-11-07: CORS solo127.0.0.1:5173/4173, Origin/Host antes del trabajo y excepciones/logs sanitizados en arranque oficial, sin telemetría nueva. 42 nuevas/1106 pruebas y checks/build PASS; API+Vite dev/preview reales solo127.0.0.1:8000/5173/4173, cinco IPv4 locales rechazadas, sentinelas privados ausentes de stdout/stderr y recursos/índice/modelos intactos. Architect consultado/critic/verifier funcional PASS; URLs, controles y límites README/PROGRESS25. Sin UI06.1, dependencias/cambios globales/reindexado/push; no autenticación ni auditoría universal de forwarding/terceros, limitaciones04.4 intactas.

### Etapa 06 — Interfaz

- [x] **06.1 — Pantalla y estados.** Crear cabecera Docvernia, pregunta, botón, indicador de actividad y estados de Ollama/índice vacío/error. Cierre: estados visibles, teclado accesible y envío deshabilitado durante petición.
  - Verificado 2026-11-08: QuestionScreen accesible con callback/estados inyectables, raíz explícitamente desconectada (sin HTTP aún), guardia de doble envío y bloqueo pendiente. 5 tests de estado + 9 escenarios Chromium/CDP (10 TAP con padre), teclado/foco/errores/Unicode/sin red ni storage PASS; 1106 backend + Ruff/ESLint/typecheck/build PASS. Fixture fuera del build publicado, dependencias/locks/backend intactos. Respuestas/fuentes06.2 e integración real/visual06.3 no iniciadas; límites en PROGRESS26.
- [x] **06.2 — Respuesta y fuentes.** Mostrar respuesta, citas numeradas, ruta, sección, líneas y fragmento. Renderizar Markdown sin HTML crudo y validar enlaces; documentos no ejecutan contenido. Cierre: abrir fuentes correctas y error recuperable conservando la pregunta.
  - Verificado 2026-11-10: Answer inyectable validado, fuentes por chunk numeradas con snippets crudos/desplegables nativos, react-markdown10.1.0 exacto sin HTML/imágenes/plugins y URLs HTTP(S) absolutas validadas. 29Nodeunit/13escenariosChromium (14TAPconpadre),1106backend+lint/typecheck/build PASS; fuentes del mismo path correctas, errores/malformados recuperables/query intacta, payloads maliciosos sin ejecución ni red externa. Raíz sin HTTP hasta06.3; alcance, auditoría npm y límites en PROGRESS27.
- [x] **06.3 — Integración y revisión visual.** Conectar API, probar ancho móvil y escritorio, foco, contraste y textos largos. Cierre: typecheck, lint, build y smoke real con Ollama; registrar evidencia de lo revisado.
  - Verificado 2026-11-10: cliente fijo API local/GETstatus y POSTask manual, validación/cotas streaming y recuperación sin duplicar ni perder query/foco. 1106backend/70Nodeunit/22escenariosChromium(24TAPconpadres),Ruff/ESLint/typecheck/build PASS; viewports320/390/768/1440,texto200%,textos largos y contraste seleccionado revisados. Smoke final build/preview4173→API8000→Ollama0.40.13 real:200answered,1cita09demo8–12/snippet crudo exacto,elapsed88097ms,unaPOST/modelos-índice-dosgeneraciones intactos; capturas móvil/escritorio inspeccionadas. Architect/verifier funcional consultados; critic sin defectos de código, LOW de guía de arranque corregido. Evidencia/límites PROGRESS28/README: metadatos no prueban compatibilidad, no auditoría WCAG/calidad general ni resolución de fallos04.4. Sin MCP/deps/core/globals/reindexado/push.

### Etapa 07 — MCP

- [x] **07.1 — Servidor stdio.** Implementar las tres herramientas sobre los mismos servicios y manifest, sin depender del servidor HTTP. Cierre: cliente SDK lista herramientas y valida inputs/outputs.
  - Verificado2026-11-10: SDK oficial2.3.0 Server/stdio, search_docs/list_documents/get_document con schemas/validación estricta, resultados estructurados y errores privados; mismos servicios/manifest/locks, sin API iniciada ni nuevos proveedores. Cliente SDK memoria/JSON-RPC valida tres tools/inputs/outputs, subprocess stdio inicializa/lista sin ejecutar servicios;19 nuevas/1125tests y checks/build/wheel/sdist/offlinesync PASS, criticPASS leído. Detalles/límites PROGRESS29; integración ampliada07.2 y guía07.3 no iniciadas.
- [x] **07.2 — Integración MCP real.** Ejecutar herramientas mediante cliente de prueba oficial/SDK y probar ID inválido, índice ausente y concurrencia con HTTP. Cierre: transporte funciona sin logs en stdout y fallos devuelven errores interpretables.
  - Verificado2026-11-10:4pruebas nuevas SDK stdio/subprocess con servicios reales/Chroma temporal/proveedor sintético, frames JSONRPC y logging privado, tres tools/ID/índice ausente/restart y ambos órdenes de concurrencia ASGI↔MCP PASS;1129tests/checks/build PASS, criticPASS leído. Smoke real producción MCPstdio/API TCP/Ollama0.40.13:10docs y búsquedas4hits, segundas peticiones AI_BUSY en ambos sentidos, errores interpretables/recursos liberados/ACTIVE-manifiestos-modelos intactos. Evidencia/límites PROGRESS30;07.3 no iniciada.
- [x] **07.3 — Guía de conexión.** Documentar comando absoluto del servidor, directorio, variables y ejemplo de configuración para un host verificado en documentación actual. Cierre: guía reproducible; distinguir prueba de protocolo de prueba con host. Si el host no está disponible, registrar ese límite sin bloquear las pruebas SDK.
  - Verificado2026-11-14: docs/mcp-connection.md y JSON de ejemplo con comando/cwd/env absolutos, Copilot nativo mcpServers/WSL según fuentes oficiales actuales; SDK ejecutó comando exacto desde/tmp, inicializa/lista3tools y10documentos con schemas válidos sin inferencia,23tests MCP PASS/criticPASS leído. Host VS Code/Copilot interactivo NO probado: binarios presentes no acreditan sesión/auth/harness operable; límite explícito, sin activar configuración personal. Evidencia PROGRESS31,08.1 no iniciada.

### Etapa 08 — Evaluación

- [x] **08.1 — Dataset versionado.** Crear 20 preguntas manuales: 14 respondibles y 6 sin respaldo; incluir español/inglés, paráfrasis, identificadores y código. Registrar IDs/rutas esperadas, respuesta de referencia y expected_status. Separar 10 desarrollo (7+3) y 10 evaluación (7+3). Cierre: correspondencia manual comprobada con corpus.
  - Verificado 2026-11-14: evals/questions.jsonl, esquema y guía guardados; 20 casos manuales/14+6/10+10(7+3 cada uno), 11ES/9EN y 34 citas exactas de fuente/IDs/rutas/líneas/fingerprint comprobados offline. Revisión manual independiente PASS de todos los casos y alternativas documentales; negativos y parcial DELETE+SLA sin respaldo completo. Sin runner/predicciones/métricas/inferencia; corpus público/temas vistos y reserva de evaluación explícitos, no holdout ciego. Próxima08.2, no iniciada.
- [x] **08.2 — Runner reproducible.** Medir hit@4 por documento, MRR@4 para respondibles, validez de citas, acierto de abstención y latencia. Guardar resultados por pregunta, errores, versiones/modelos, fingerprint, parámetros y resumen. Cierre: comando sin GPU para lógica con fixtures y comando opt-in real con Ollama.
  - Verificado 2026-11-14/15: runner/observación del mismo ask sin oro al modelo, fixtures sintéticos sin GPU y opt-in real solo dev-01, reportes privados/recomputables con identidad/errores/presupuesto/denominadores explícitos. Dos corridas reales preservadas; recuperación comprobó reportes y hashes ejecutados sin repetir inferencia ni consultar evaluation. 32 nuevas/1161 tests, lint/typecheck/build/wheel/sdist/sync offline PASS; dos hallazgos corregidos con regresiones y critic final PASS estático. Auditor adicional sin resultado por cuota, registrado como no realizado, no PASS. Próxima08.3, no iniciada; sin tuning ni afirmación de calidad general.
- [x] **08.3 — Ajustar con desarrollo.** Usar solo las 10 preguntas de desarrollo para elegir top-k, chunking y criterio de suficiencia. Reindexar cuando corresponda. Cierre: decisiones y resultados registrados; no optimizar con el conjunto reservado.
  - Verificado 2026-11-15: k4/k2 en los diez development dieron textos/admitidos idénticos; se conservan k4 y chunking350/400/50, sin reindexación ni piso vectorial universal. Una única variante genérica adicional fue rechazada por LLM_INVALID_RESPONSE; política original restaurada. Decisiones, 30 intentos sobre los mismos diez casos, métricas/denominadores/procedencia y fallos factuales manuales en evals/tuning.md y development-selection.json; reservadas sin predicciones. Runner respeta Settings en ejecución/metadata, cuatro regresiones nuevas/1165 tests y checks/build/fixtures PASS; revisión estática y auditoría acotada PASS, no garantía semántica. Próxima08.4, no iniciada.
- [x] **08.4 — Evaluación final y revisión humana.** Ejecutar las 10 reservadas y revisar si afirmaciones/citas están respaldadas. Publicar resultados reales y ejemplos de fallos. Objetivos orientativos: hit@4 >=80 %, ninguna cita con ID inexistente y >=80 % de abstención correcta; informar conteos además de porcentajes por el tamaño pequeño. Cierre: reporte reproducible; si falla, corregir fallos de implementación y declarar límites sin manipular datos. No afirmar que 20 preguntas prueban calidad general.

  - Avance 2026-11-15: una única corrida congelada de eval01–10, reporte completo reproducible en evals/final-evaluation.json y resultados/fallos en evals/final-results.md; hit7/7, MRR6/7, citas aceptadas8/8, abstención2/3 (objetivo orientativo incumplido), un LLM_INVALID_RESPONSE. Contradicción sobre logs/SLA inventado preservados; no tuning/repetición/relabel ni cambios productivos. Comprobación offline y pre-revisión del asistente NO son revisión humana: en ese avance evals/human-review.md estaba pendiente y08.4 sin marcar.
  - Cierre 2026-11-15: usuario confirmó en conversación «Revisado 08.4 todo ok». Declaración global registrada en evals/human-review.md sin inventar identidad ni veredictos por fila no aportados; reporte/métricas/fallos íntegros, abstención2/3 sigue sin cumplir >=80%. Comprobador offline recomputado PASS con SHA original ccc9b1411092cf73572ef40859ce1ad521f98d6476128158eb2b5ca57c1c024e; su NOT_VERIFIED humano no autentica personas. Solo cierre documental08.4, sin inferencia ni ajustes adicionales; siguiente09.1 no iniciada y requiere autorización.

### Etapa 09 — Entrega para GitHub

- [x] **09.1 — Automatizar checks.** Configurar GitHub Actions para backend lint/tests y frontend lint/typecheck/build; sin modelos ni credenciales. Cierre: comandos locales equivalentes pasan; CI remota solo se afirma si fue observada.
  - Verificado 2026-11-15: .github/workflows/checks.yml reutiliza scripts/check.sh, instala dependencias con locks y ejecuta Ruff/pytest/ESLint/tests Node/typecheck/build sin Ollama/GPU/modelos ni secretos manuales. Acciones fijadas a SHA, permisos contents:read y sin credenciales persistidas; detalles en docs/ci.md. Instalaciones y equivalentes locales en copia temporal sin .env/índice/venv/node_modules previos PASS:1165backend/70Node/lint/typecheck/build; actionlint1.7.12/guardas de inputs e integridad/revisión estática PASS. CI remota NO OBSERVADA, sin push; no es validación semántica RAG ni instalación completa09.4. Siguiente09.2, no iniciada.
- [x] **09.2 — README y arquitectura.** Explicar problema, RAG frente a MCP, requisitos, instalación limpia en WSL, indexación, arranque, pruebas, evaluación, privacidad, limitaciones y troubleshooting GPU. Añadir diagrama sencillo del flujo. Cierre: todos los comandos coinciden con la implementación.
  - Verificado 2026-11-15: README reorganizado y docs/architecture.md con flujo, contratos y límites reales; comandos contrastados con código/config/scripts/ayuda sin ejecutar operaciones reales. PASS:52enlaces/anclas,15bloquesbash,defaults/claves/versiones/puertos/DTOs,5casos de copia conservadora .env;1165backend/70Node/Ruff/ESLint/typecheck/build,fixtures sintéticos y verificador offline del reporte08.4 intacto. Investigación/revisión/verificación read-only acotadas leídas; detalle y límites en PROGRESS sección37. Sin inferencia/reindexado ni cambios de producto/deps/modelos/globals/push; CI remota no observada y ninguna certificación de instalación RAG limpia09.4/host interactivo/GPU. Siguiente09.3, no iniciada.
- [x] **09.3 — Demo y licencia.** Preparar guion de 60–90 segundos: consulta respaldada, fuente, abstención y herramienta MCP. Incluir captura real de UI si se puede obtener, sin inventar evidencia. Añadir LICENSE MIT para código propio y atribuciones/licencias de dependencias/modelos por separado; no distribuir pesos. Cierre: repo presentable y datos demo incluidos.
  - Verificado2026-11-15: docs/demo.md y registro real HTTP/SDKstdioMCP; consulta respaldada/fuente exacta/abstención, corpus ficticio incluido e intacto. Captura UI no disponible por timeout CDP previo a /ask; no inventada ni sustituida por fixtures. LICENSE MIT propio y avisos/textos28dependencias directas + modelos separados, Gemma no MIT/sin pesos; no auditoría legal/transitiva global. PASS74enlaces19bash1Python/licencias-textos-SHA/procedencia/112archivos protegidos-reporte08.4 intactos,1165backend/70Node/Ruff/ESLint/typecheck/build/verificador offline; critic/verifier read-only PASS con límites. Detalle/depuración/cierre PROGRESS sección38; sin cambios de producto/locks/modelos/globals/push ni instalación limpia09.4. Siguiente09.4 no iniciada.
- [x] **09.4 — Verificación desde instalación limpia.** Crear entorno nuevo, instalar con lockfiles, doctor, indexar, preguntar, reiniciar, consultar vía MCP y ejecutar checks. Cierre: sin depender de archivos privados o rutas personales del desarrollador.
  - Verificado 2026-11-15: arnés portable scripts/verify_clean.py y guía/evidencia pública docs/clean-install.md + docs/clean-install-evidence.json. Copia nueva desde e9329da más overlay SHA explícito, HOME/venv/npm/índice nuevos, sin .env/archivos privados; toolchain/Ollama/modelos existentes y cachés permitidos, no OS virgen. Misma corrida recuperada tras cancelación19:08:28–19:48:53UTC PASS: locks/doctor/10docs87chunks768medida/0errores, únicoaskHTTP200/answered89973ms/fuente exacta, otroPIDAPI/mismo documento+búsqueda real, SDKstdioMCP3tools10docs/get/search. Inputs/locks/ACTIVE/digests estables; intento inicialfailed conservado y detenido durante index antesask para corregir arnés, no respuesta descartada. PASS1165pytest/337warningsChroma existentes/70Node0skip/Ruff/ESLint/typecheck/build,17tests arnés/guardas offline/verificador08.4 intacto, critic/verifier read-only PASS con límites. Detalle PROGRESS sección39. Sin cambios de producto/deps/modelos/drivers/globals/índice principal ni reservadas/push; no certifica calidad/GPU/UI/host interactivo/CI remota. Siguiente09.5 no iniciada.
- [x] **09.5 — Cerrar v1.** Revisar TODO, actualizar progreso y documentar problemas pendientes. Preparar instrucciones para que el usuario cree el repo GitHub y haga push; no ejecutar publicación sin pedido. Cierre: resumen final de comportamiento, pruebas reales y límites.
  - Verificado 2026-11-15: docs/v1-status.md contrasta definiciónv1 con evidencia fechada/pruebas reales/fallos y problemas pendientes; docs/publishing.md distingue origin existente de repo nuevo vacío, publicación manual sin ejecutar; README/plan/progreso coherentes. Nuevos checks sin modelos PASS1165pytest/337warningsChroma existentes/70Node0skip/Ruff52/ESLint/typecheck/build/17helpers/Ruff2scripts/verificador offline08.4 SHAoriginal/humanNOT_VERIFIED; guardas122archivos protegidos byteidénticos/3evidencias JSON intactas/34IDs únicos/62links22bash10casosGitSIMULADO. Critic/verifier read-only PASS documental con límites, cierre administrativo y commit propios verificados por principal. Detalle PROGRESS sección40. Sin nueva inferencia/evaluación/indexado/instalación/globals/modelos/configuraciónGit/remotos/push/tag/release, sin alterar métricas ni resolver alucinaciones/abstención/CI/GPU/host/UI pendientes. No hay siguiente ID ni tarea nueva autorizada.

## 6. Flujo de uso esperado

Los nombres finales de comandos se fijan en 00.3 y se documentan. Implementar una CLI instalable con estas operaciones equivalentes:

```bash
# Desde la raíz, después de instalar dependencias del backend
uv run --project backend docvernia doctor
uv run --project backend docvernia index
uv run --project backend docvernia search "¿Cómo configuro el proyecto?"
uv run --project backend docvernia ask "¿Cómo configuro el proyecto?"
uv run --project backend docvernia api
# En otra terminal
npm --prefix frontend run dev
# Para un cliente MCP: proceso independiente
uv run --project backend docvernia mcp
```

No es obligatorio tener todos los procesos abiertos: CLI para diagnóstico/demo, API para UI, MCP para host externo. Detener API/MCP antes de reconstruir el índice en v1. Los modelos se ejecutan bajo demanda; no confundir pesos descargados con modelos residentes.

## 7. Definición de v1 terminada

- Instalación reproducible con lockfiles y documentación incluida.
- Indexación segura y persistente de ejemplos Markdown.
- Respuesta real local con citas navegables y abstención probada.
- Reinicio sin volver a generar todos los embeddings.
- UI funcional, estados accionables y manejo de errores.
- Las tres herramientas MCP invocadas mediante un cliente real del protocolo.
- Evaluación con resultados medidos, procedencia y límites.
- Checks automáticos sin necesitar GPU; integración local registrada aparte.
- Sin secretos, documentos privados, índices ni pesos en Git.
- TODO y PROGRESS.md coherentes con el estado real; pendientes transparentes.

## 8. Prompts para usar con Codex

### Primer inicio — desde una carpeta padre

```text
Vamos a crear Docvernia desde cero. Lee completo DOCVERNIA_CODEX_PLAN.md, que adjunto o cuya ruta te indico. Mi entorno es Ubuntu WSL 2 y Ollama ya tiene qwen3:4b y embeddinggemma; no reinstales Ollama ni drivers.
Ejecuta SOLO la tarea 00.1. Crea docvernia dentro del directorio actual si no existe, copia allí el plan y prepara AGENTS.md y PROGRESS.md con el protocolo de continuidad. Si ya existe, inspecciónala antes de editar. No crees repositorios remotos ni hagas push. Al terminar guarda todo, verifica el resultado y detente indicando el siguiente ID.
```

### Continuar — desde la raíz de Docvernia

```text
Lee AGENTS.md, DOCVERNIA_CODEX_PLAN.md y PROGRESS.md. Inspecciona git status y el diff para reconciliar el estado real con lo registrado. Si hay una tarea interrumpida, retómala; de lo contrario ejecuta SOLO la próxima tarea pendiente. No rehagas tareas completas ni avances a otra sin que yo lo pida. Actualiza el progreso al inicio y al cierre, ejecuta la verificación correspondiente y haz un commit local de tus cambios si Git está configurado. Detente al cerrar la tarea e indica el próximo ID y cualquier bloqueo.
```

### Ejecutar un paso específico

```text
Lee los archivos de continuidad y ejecuta SOLO la tarea XX.Y del plan de Docvernia. Verifica sus dependencias antes de empezar. Si no están completas, informa cuál falta sin implementar etapas adicionales. Conserva cambios existentes, verifica el criterio de cierre y actualiza TODO y PROGRESS.md.
```

### Pausar antes de agotar la cuota

```text
No empieces más tareas. Guarda los cambios actuales y actualiza PROGRESS.md con el ID en curso, archivos modificados, lo que falta, pruebas ejecutadas y siguiente acción exacta. Deja sin marcar lo incompleto. Si es seguro, crea un commit local solo con tu trabajo y aclara si es parcial. No hagas push. Finaliza con instrucciones breves para retomar.
```

### Recuperar tras cancelación abrupta

```text
La sesión anterior fue cancelada. No asumas que terminó el último paso. Lee AGENTS.md, el plan y PROGRESS.md; inspecciona archivos, git status y diff. Determina qué parte de la tarea en curso está implementada y qué falta verificar. Corrige el registro si quedó desactualizado y completa SOLO esa tarea. No borres ni reviertas cambios ajenos y no avances a la siguiente.
```

## 9. Referencias técnicas

Consultar documentación oficial durante la tarea 00.2 y registrar versiones elegidas; los comandos de este plan expresan contratos deseados, no sustituyen comprobar APIs actuales.

- Ollama Linux: https://docs.ollama.com/linux
- Ollama embeddings: https://docs.ollama.com/capabilities/embeddings
- Qwen3: https://ollama.com/library/qwen3
- EmbeddingGemma: https://ollama.com/library/embeddinggemma
- LlamaIndex: https://developers.llamaindex.ai/python/framework/
- MCP Python SDK: https://py.sdk.modelcontextprotocol.io/
- Chroma: https://docs.trychroma.com/
- FastAPI: https://fastapi.tiangolo.com/
- uv: https://docs.astral.sh/uv/
- Vite: https://vite.dev/guide/

No añadir frameworks, servicios o features por popularidad: cualquier cambio de alcance necesita una justificación concreta y debe quedar registrado.
