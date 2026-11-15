# Runner reproducible — 08.2

Desde Ubuntu/WSL, checkout `/home/pablo/docvernia` con las dependencias ya
sincronizadas. No instala Ollama, modelos, drivers ni dependencias adicionales.
No levanta API/MCP ni reconstruye el índice.

## Comandos

Sin GPU, Ollama ni consultas reales (también es el modo por defecto):

```bash
cd /home/pablo/docvernia
uv run --project backend --locked --offline python -m docvernia.evaluation --fixtures
```

Cinco escenarios **sintéticos**, NO predicciones de las veinte preguntas. Incluyen
un timeout deliberado y una cita de un documento existente que no fue admitido:
`errors: 1` es esperado, no una medición de Ollama. Las latencias son valores de
fixture, **no benchmarks**. El comando imprime solo ruta/estado/conteo de errores.
Validación con sockets bloqueados y pruebas de captura/métricas:

```bash
uv run --project backend --locked --offline pytest -q backend/tests/test_evaluation.py
```

Opt-in real: usa el índice existente y los modelos locales, solo **un caso de
DEVELOPMENT**, en orden del dataset, sin warm-up ni muestreo/selección favorable:

```bash
uv run --project backend --locked --offline python -m docvernia.evaluation \
  --real --split development --limit 1
```

`--offline` impide resolver/descargar paquetes con uv; no convierte la inferencia
en offline simulado: este modo contacta el Ollama loopback configurado. `--limit`
acepta 1…10; omitido procesa los diez del split. No hay retries HTTP, cambio de
parámetros ni bucle para conseguir una respuesta buena. Los dos intentos de
validación ya definidos en AnswerService se mantienen; no son un nuevo retry.
El timeout de 120 s por fase es el configurado en Settings, **no una deadline
global**. Cancelar no prueba que una inferencia ya enviada al servidor termine.

### Top-k de desarrollo (08.3)

El runner ahora respeta `RETRIEVAL_TOP_K` de Settings tanto en la llamada real
como en `metadata.params.top_k` (default 4, rango 1…20). Antes estaba fijado a 4
en ambos lugares. Para una comparación deliberada, sin cambiar `.env` ni los
valores del servicio:

```bash
RETRIEVAL_TOP_K=2 uv run --project backend --locked --offline \
  python -m docvernia.evaluation --real --split development
```

El scoring conserva su nombre/ventana **primeros cuatro chunks** y deduplicación
documental: con k=2 solo dispone de hasta dos, no recupera otros para rellenar
ni los llama hit@2. Comparar conteos y presupuesto/cobertura además del agregado.
Cada proceso/archivo identifica su configuración; no mezclar filas de corridas ni
reintentar para seleccionar un resultado favorable. Decisiones en `tuning.md`.

El selector `evaluation` requiere además el flag deliberado `--allow-reserved`;
sin él se rechaza antes de contactar Ollama. Durante08.2/08.3 no estaba autorizado.
En08.4 se ejecutó una sola vez con parámetros congelados: [resultados](final-results.md)
y [confirmación global de revisión comunicada por el usuario](human-review.md),
recibida2026-11-15UTC para cerrar08.4; no se inventan juicios humanos por fila.
No repetir para mejorar métricas
ni usar sus diez casos para ajustar. Validar estructura/fuentes
de los veinte registros no ejecuta sus preguntas. Nunca pasan al answering path
referencias, status esperado, IDs de oro, evidence o razones de abstención: solo
`question` y top-k 4. No se cambia `questions.jsonl` ni su partición.

## Qué se observa y puntúa

Un hook **interno, por llamada y en memoria** en AnswerService conserva los
candidatos de la misma recuperación y los fragmentos efectivamente admitidos por
build_context, más fingerprint/generación/manifest. `ask(query, top_k)` público,
Answer, HTTP y MCP no cambian. No hay segunda búsqueda, monkeypatch global ni
callback con acceso al oro. Un fallo de contexto conserva candidatos; un fallo
de generación conserva candidatos y contexto. Un fallo del observer tiene código
`EVAL_OBSERVER_FAILED`, no se disfraza como timeout/abstención del modelo.

- **hit@4 por documento y MRR@4:** solamente respondibles. Tomar los primeros
  CUATRO CHUNKS devueltos, después deduplicar document_id conservando orden;
  no buscar más para completar cuatro documentos. `[A,A,B,C]` da a B rango 2.
  Cualquier documento en `expected_document_ids` es una alternativa OR válida;
  hit=1 si hay alguna y reciprocal rank=1/primer rango. Nunca buscar paths dentro
  de la prosa ni confundir citas utilizadas con candidatos de recuperación.
- Si falla recuperación, valores crudos por caso son `null` y se informa coverage.
  Agregados `*_failure_penalized` aportan cero por ese fallo, con denominador de
  TODAS las respondibles intentadas. Si solo falla generación, el hit/MRR
  recuperado sigue siendo medible. En una ejecución completa, intentadas equivale
  a seleccionadas. Un reporte interrumpido declara seleccionadas/completadas/no
  intentadas y su resumen parcial no es comparable con una evaluación completa.
- **Validez de citas:** válidas/total de citas DEVUELTAS y número de answered con
  todas sus citas válidas. Se compara el SearchHit completo (ID, documento, path,
  sección, líneas, texto y score) contra el contexto admitido de esa llamada;
  duplicados no ganan crédito. Una cita existente pero excluida, o metadata/texto
  alterados, es inválida. Cero citas da proporción `null`, no 100%.
  La producción ya rechaza IDs extraños: esta métrica describe una propiedad
  estructural impuesta, **no entailment/completitud/veracidad**, y no cuenta los
  intentos intermedios inválidos como citas aceptadas. Los errores de validación
  siguen registrados como errores, no como prueba de cero alucinaciones.
- **Abstención:** insuficiencias válidas predichas / todos los negativos intentados.
  Los errores no son predicciones ni abstenciones correctas. Se informan también
  falsas abstenciones en positivos y `expected_status_accuracy` separado; coincidir
  en status no verifica contenido factual.
- **Latencia:** reloj monotónico alrededor del pipeline intentado, también en
  error; `Answer.elapsed_ms` se conserva separado. N/media/p50/p95 separados para
  todos, éxitos y errores. p50=mediana; p95=nearest rank `ceil(.95*n)`. Denominadores
  vacíos son `null`, nunca NaN. Las fixtures identifican latencia sintética.

No hay nuevo umbral de score, calibración, búsqueda de prompts ni ajustes de
chunking en el runner. La medición original08.2 y la final08.4 usan k=4;
desde08.3 el parámetro real y su metadata respetan Settings, como se explica arriba. Sigue vigente la condición del
modelo/plantilla inspeccionada y las reservas del contexto 04.3. Las respuestas
suficientes o citas existentes no prueban calidad: los dos FAIL semánticos reales
04.4 siguen declarados y la revisión humana de afirmaciones corresponde a 08.4.

## Reporte, procedencia y privacidad

Por defecto escribe un archivo nuevo `evals/reports/run-<uuid>.json`. Se puede
indicar `--output /ruta/reporte-nuevo.json`. **Rechaza sobrescribir** cualquier
archivo existente, y rechaza destinos dentro del corpus o índice. El directorio
de salida debe ser de confianza; no es un sandbox frente a un dueño hostil que
reemplace archivos concurrentemente.

Cada caso terminado se publica con tempfile+fsync+reemplazo atómico y modo 0600;
la publicación inicial es exclusiva. Se conserva un checkpoint inicial y estados
`running/completed/interrupted`, IDs seleccionados/no intentados y conteos.
Interrupción detiene el recorrido sin fabricar respuestas restantes; no realiza
una consulta post-metadata adicional. El resumen es recomputable con
`docvernia.evaluation.summarize(report['rows'])`. No se promete recuperación ante
fallo eléctrico del filesystem, ni determinismo de tiempos/salidas del modelo.

El JSON incluye por pregunta status/oro documental y referencia PARA REVISIÓN,
candidatos, contexto admitido/exclusiones/budget, respuesta o código de error,
latencia y métricas. El oro está en el scoring/reporte, **no en el prompt**.
Incluye versión de reporte/scoring, hashes dataset/schema/corpus, split/límite e
IDs efectivamente seleccionados, revisión Git/dirty/diff y hashes de fuentes
(incluso módulos aún sin seguimiento), Python/dependencias, opciones de generación,
identidades de prompt/schema y parámetros efectivos. No se inventa una seed:
la fábrica no fija ninguna y se registra `null`.

En modo real se observan metadatos ANTES/DESPUÉS: versión Ollama, digests actuales
seleccionados, ACTIVE/manifest y su identidad de embedding persistida/dimensión,
chunking y fingerprint fuente. Son observaciones, no atestación del instante
exacto de inferencia. Cambios/incompletitud o fingerprint/generación diferentes
producen `provenance_comparable: false` y razones; se retienen datos y errores,
pero no usar sus métricas como evaluación comparable. Un error de metadata no se
convierte en modelo/dimensión inventados.

**El reporte puede contener preguntas y documentación privada íntegra**. La ruta
por defecto está ignorada por Git y el archivo es 0600; no subirlo automáticamente.
Conservarlo localmente si se quiere reproducir/revisar una corrida. Los errores
se guardan por código seguro, no mensajes/trazas del proveedor. El exit code 0
significa reporte escrito, **no objetivos de calidad aprobados**; 2 es error de
configuración/datos/destino y 130 cancelación con checkpoint cuando ya comenzó.

El corpus/demo pequeño público y las familias de preguntas ya vistas NO son un
holdout ciego. No reetiquetar tras observar resultados, filtrar fallos ni presentar
una repetición como primera evaluación reservada. La comprobación de 08.2 usa
solo `dev-01`, no autoriza ejecutar evaluación final, tuning08.3 ni publicar
métricas como calidad general.

## Observación de infraestructura 2026-11-14

Comando real anterior, desde `/tmp` con el proyecto absoluto: solo `dev-01`,
Ollama0.40.13/modelos existentes, answered/0errores, cuatro chunks recuperados y
dos admitidos. Documento esperado en rango1, hit1/RR1; una cita devuelta idéntica
al fragmento admitido (1/1 validez estructural). Latencia pipeline33482.651ms,
budget estimado3878/4096. No hubo negativos, por tanto abstention_accuracy=null,
**no 100%**. No ejecutar el resto para mejorar este resultado en08.2.

El JSON completo queda local/ignorado en
`evals/reports/08.2-real-development-smoke.json`; incluye hashes de las fuentes
realmente ejecutadas. Después se reforzaron las guardas de cancelación (incluida
la finalización) e identidad de modelos completos/no ambiguos; no cambian la
pregunta, el answering path ni los parámetros, y tienen regresiones offline.
El checkpoint sigue no comparable mientras falta la observación post.
ACTIVE/dos manifests/nombres-digests de modelos se
conservaron, ps vacío antes/después; no reindexado ni consulta reservada. Esto no
es evaluación de calidad ni resuelve los FAIL04.4.

Confirmación final tras esas guardas, **mismo dev-01**, sin seleccionar una pregunta
más favorable ni modificar generación: 17:51:00–17:51:33UTC, 0errores/answered,
4candidatos/2admitidos, rango1/hit1/RR1/cita válida1/1, budget3878, latencia
31269.989ms; negativos0/abstenciónnull. Reporte ignorado
`evals/reports/08.2-real-development-smoke-final.json`, metadata estable y
`provenance_comparable: true`. Se conservan ambas corridas y sus hashes/revisiones,
no se escoge la mejor ni se usan como comparación de rendimiento. Índice/modelos
sin cambios y ps vacío antes/después, ninguna pregunta evaluation ejecutada.
