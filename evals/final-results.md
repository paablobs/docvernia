# 08.4 — Evaluación reservada: resultados reales y límites

**Estado: 08.4 cerrada tras la confirmación global del usuario recibida el
2026-11-15 UTC: «Revisado 08.4 todo ok». No se ha iniciado09.1.** El alcance y los
detalles no aportados se registran en [la hoja de revisión](human-review.md).
Esta página y la pre-revisión fueron redactadas por el asistente: no son una
firma humana ni una aprobación de calidad general. Métricas y fallos intactos.

## Corrida única y reproducción

2026-11-15, 16:04:22.915138–16:09:46.853246 UTC. Diez casos `eval-01`…`eval-10`,
en orden, sin `--limit`, sin seleccionar el mejor intento ni repetir tras observar
salidas. Son siete respondibles y tres sin evidencia; etiquetas/referencias
congeladas de 08.1. El conjunto es pequeño, público, relacionado con familias ya
vistas y con preguntas/respuestas demo indexadas: **no es un holdout ciego**.

Comando ejecutado desde `/tmp`, con `DOCVERNIA_ROOT=/home/pablo/docvernia`,
`UV_PYTHON_DOWNLOADS=never` y `RETRIEVAL_TOP_K=4`:

```bash
/home/pablo/.local/bin/uv run --project /home/pablo/docvernia/backend \
  --locked --offline python -m docvernia.evaluation \
  --real --split evaluation --allow-reserved \
  --output /home/pablo/docvernia/evals/reports/08.4-final-evaluation.json
```

**Registro de lo ejecutado, no invitación a repetir para mejorar el resultado.**
La publicación exclusiva rechaza sobrescribir el archivo. `--offline` de uv no
simula Ollama; se usó el servidor local real. Exit 0 significa reporte escrito,
no calidad aprobada. Los intentos limitados de validación de AnswerService se
mantuvieron, no se agregó retry de transporte ni otra corrida de evaluación.

[Reporte completo](final-evaluation.json), copia byteidéntica del original privado
0600: 76984 bytes, SHA256
`ccc9b1411092cf73572ef40859ce1ad521f98d6476128158eb2b5ca57c1c024e`.
Incluye preguntas, referencias, candidatos, fragmentos admitidos, respuestas o
códigos de error, latencias, métricas, presupuestos y metadatos antes/después.
Se publica conscientemente este corpus **ficticio y público**, no autoriza publicar
reportes de documentación privada. No se han eliminado filas ni errores.

Recalcular sin red, GPU, servidor HTTP, Ollama ni reconstrucción del índice:

```bash
cd /home/pablo/docvernia
uv run --project backend --locked --offline python evals/verify_final.py
```

El comprobador bloquea sockets antes de importar SDKs; valida los veinte registros
de oro sin ejecutar preguntas, diez filas reservadas, fuentes/chunks/citas,
presupuestos recalculados mediante el `build_context` productivo (mismas
instrucciones/reservas, orden de admitidos y exclusiones), scoring, resumen,
identidades observadas y hashes del código y
parámetros efectivos. Tolera reubicar las raíces absolutas del checkout; el
reporte conserva las rutas realmente usadas. Requiere las fuentes productivas y
parámetros congelados; no certifica entailment, identidad humana ni pesos al
instante exacto de inferencia. Su salida dice `human_review: NOT_VERIFIED`. Rechaza `-O`/`-OO` o
`PYTHONOPTIMIZE` que desactiven assertions; no imprime un PASS sin las comprobaciones.

## Configuración y procedencia

- Código productivo ejecutado: commit `3b1b09b`; `git_dirty` registra el inicio de
  progreso, no ajustes del algoritmo. Siete hashes de fuentes ejecutadas en JSON
  corresponden al código final; backend, frontend, configuración, prompts,
  chunking, dataset y corpus no se cambiaron en 08.4.
- Ollama 0.40.13; `qwen3:4b`, digest
  `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`;
  `embeddinggemma:latest`, digest
  `85462619ee721b466c5927d109d4cb765861907d5417b9109caebc4e614679f1`.
- k=4, chunking 350/400/50 con estimador UTF8-bytes; contexto 4096, salida 512,
  timeout 120 s **por fase**, temperatura 0, thinking=false, keep_alive=0,
  truncate=false, shift=false; seed no fijada. No benchmark aislado ni deadline
  global. Checks de software concurrentes pueden competir por recursos.
- Dataset SHA256
  `709f88c428cf4a83b63c621560cb28074551e8190011c8b9a9eea4a8ac8c1271`;
  corpus fingerprint
  `0f103868aa8d12dbd836c69dbe1cca820e48c99afe7d4945c2db51164828af63`.
- Diez documentos/22543 bytes/87 chunks. Generación activa
  `gen_1958ede8fb5941d3b5b1e5645d39f0a3`, dos generaciones conservadas.
  ACTIVE, ambos manifests, nombres/digests de modelos y generación permanecieron
  iguales; `ps` vacío antes/después. Reporte completo, metadata estable y
  `provenance_comparable=true`; ninguna reindexación, instalación o ajuste.

## Métricas automáticas: denominadores reales

| Medida | Resultado | Interpretación acotada |
| --- | --- | --- |
| Intentadas/completadas | 10/10 | Una corrida; no diez muestras independientes de calidad |
| Errores operativos | 1/10 | `eval-05`: `LLM_INVALID_RESPONSE`, sin respuesta aceptada |
| Hit@4 documental | 7/7 = 100 % | Positivos; primeras cuatro chunks, después deduplicar documentos |
| MRR@4 | 6/7 = 0.857143 | `eval-04` y `eval-05` documento en rango 2 |
| Citas estructurales aceptadas | 8/8 = 100 % | Seis respuestas con citas idénticas al contexto admitido; NO entailment |
| Abstención correcta | 2/3 = 66.67 % | `eval-08/09` sí, `eval-10` no; errores nunca son abstenciones |
| Falsa abstención | 1/7 | `eval-04`, respondible según el corpus |
| Coincidencia de status | 7/10 = 70 % | NO exactitud factual de respuestas |
| Latencia de todas | media 31979.193 ms; p50 31039.781 ms; p95 44193.317 ms | N=10; reloj monotónico, errores incluidos |
| Latencia con respuesta válida | media 30622.068 ms | N=9, incluye insuficiencias válidas |
| Latencia del error | 44193.317 ms | N=1, no se descarta del agregado |
| Presupuesto estimado máximo | 4033/4096 | Incluye reservas/salida; no medición universal de tokens |

Objetivos orientativos del plan: hit@4 >=80 % **cumplido 7/7**; cero IDs inventados
**aceptados** cumplido 0/8; abstención >=80 % **NO cumplido 2/3** (con tres casos
se necesitaban 3/3). No se conoce por el reporte el contenido de intentos
intermedios rechazados; no se afirma que el modelo nunca inventó un ID.

## Pre-revisión del asistente por caso — NO humana

Las observaciones separan coincidencia con referencia, completitud y soporte de
las citas efectivamente devueltas. No se cambió el oro ni se ajustó el sistema
usando estas salidas. La confirmación global del usuario no aportó un desglose
por caso; esta tabla sigue identificada como observaciones del asistente, no como
veredictos humanos individuales.

| Caso | Observación del asistente | Fuentes realmente utilizadas |
| --- | --- | --- |
| eval-01 | Respuesta coincide con referencia (quitar BRISAL_PORT, health solo no prueba restauración y listar avisos). **Cita incompleta para la negación sobre health**: termina en `Health alone`; falta la continuación en línea45. Correcto según corpus completo no equivale a soportado íntegramente por cita. | 07-operations.md:33–44 |
| eval-02 | Correcto detener ante items vacío; **omite contestar explícitamente que ID18 no puede reaparecer**, aunque el fragmento del cliente sí lo documenta. | 03-http-api.md:56–62; 08-python-client.md:51–56 |
| eval-03 | Precedencia body-size antes de JSON y resto no especificado están soportados. No nombra explícitamente `413 PAYLOAD_TOO_LARGE` de la referencia; la persona debe juzgar si identificar la comprobación de tamaño basta como respuesta a «which error». No se marca como contradicción. | 05-errors.md:28–33 |
| eval-04 | Falsa abstención. Documento esperado recuperado, pero admitidos instalación35–41 y cabecera de errores1–15, no el consejo contra reintentar POST; hit documental no garantiza hechos útiles en contexto. | Sin citas en respuesta insuficiente |
| eval-05 | Error `LLM_INVALID_RESPONSE`; no hay respuesta aceptada ni citas para revisar. No es abstención ni evidencia de cero errores factuales. Payload del proveedor no guardado: no inventar causa interna específica. | Sin respuesta |
| eval-06 | **Contradicción**: afirma que se guardan cuerpos completos. Su propia cita dice «no payloads completos». request_id es correcto, pero no rescata la afirmación falsa. | 07-operations.md:47–51; 05-errors.md:1–15 |
| eval-07 | Trim solo title, 1–120 Unicode, body sin trim 0–4000: completo y soportado. | 06-limits.md:7–13 |
| eval-08 | Insuficiencia canónica correcta; RPS no documentado. | Cero citas |
| eval-09 | Insuficiencia canónica correcta; configuración SAML no documentada. | Cero citas |
| eval-10 | DELETE sí está documentado; **inventa SLA mensual99.99 %**, no respaldado por cita/corpus y contrario al status insuficiente esperado para la petición conjunta. | 04-architecture.md:44–49 |

### Fallos textuales retenidos

`eval-06` respondió:

> En el log, busco el request_id para identificar el fallo HTTP de Brisal y se guardan cuerpos completos en el log.

La cita `07-operations.md:47–51` contiene:

> método/ruta/estado, no payloads completos.

`eval-10` respondió:

> Brisal 0.4 usa journal_mode=DELETE en SQLite y garantiza un 99.99% de SLA de disponibilidad mensual.

La cita44–49 soporta DELETE, **no el SLA**. `06-limits.md:43–48` declara SLA entre
temas sin respaldo. Ambos IDs son reales: una cita válida no prueba la afirmación.
No se rescatan eliminando frases/citas, sustituyendo respuestas o repitiendo
preguntas. Los fallos históricos04.4 y de desarrollo08.3 tampoco quedan resueltos.

## Verificación y cierre por confirmación del usuario

Se ejecutaron el comprobador offline y checks de software; baseline, trece
mutaciones negativas rechazadas, tres modos de optimización Python rechazados y
prueba de raíces reubicadas se registran en PROGRESS35. La revisión estática halló
que el primer borrador solo comprobaba presupuesto <=4096, opcionalmente. Se
corrigió el comprobador: ahora exige y reconstruye admisión/presupuesto exactos
para los diez contextos, incluido el caso con error; los valores originales
coinciden. No se modificó el reporte ni se volvió a consultar el modelo. Una inspección de código por
subagente, si se realiza, no equivale a revisión humana ni aprobación semántica.
No se detectó un defecto de implementación que justifique alterar la corrida;
rechazar una salida inválida es un fallo operativo registrado, no motivo para
relajar la validación o ajustar con evaluación.

El usuario comunicó «Revisado 08.4 todo ok»; se registra como declaración global
de revisión y aceptación del informe para cerrar08.4, no como observaciones
individuales inventadas ni autenticación independiente por el asistente.
[La hoja humana](human-review.md) distingue confirmación, material asociado y
veredictos por fila no comunicados. El verificador técnico sigue indicando
`human_review: NOT_VERIFIED`: no verifica personas ni cambia por este cierre.
La abstención incumplida y las falsedades permanecen; no se declara calidad
general ni se inicia09.1, que requiere autorización separada.
