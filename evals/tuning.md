# Selección con desarrollo — 08.3

## Alcance y protocolo fijado antes de seleccionar

Solo `dev-01`…`dev-10` (7 respondibles + 3 ausentes), en orden original. No se
consulta ninguna pregunta `eval-*`, no se cambia oro ni referencias. Corpus y
preguntas públicos ya vistos; no es un holdout ciego ni evidencia de calidad
universal. Persisten los dos fallos semánticos reales documentados en 04.4.

Comparación acotada: dos procesos del runner, primero k=4 y después k=2, diez
intentos por proceso, sin warm-up deliberado, retries de transporte ni selección
de la mejor respuesta. Se conservan errores y los intentos de validación ya
limitados del servicio. Misma generación y modelos, chunking 350/400/50, contexto
4096, salida 512, temperatura 0, thinking false y keep_alive 0. Tiempo por fase
120s no es deadline global. El orden y la variación del runtime impiden atribuir
causalmente diferencias de latencia a k.

Prioridad de decisión: soporte factual completo y abstención correcta, después
cobertura/citas/presupuesto; reducir k/coste no justifica perder evidencia. La
métrica de citas solo verifica igualdad con fragmentos admitidos, no entailment.
La revisión manual compara respuesta y citas con los hechos de referencia,
no solo `status` ni documentos esperados.

Hechos que no puede omitir una respuesta completa:

| Caso | Comprobación manual mínima |
|---|---|
| dev-01 | Override inválido falla; no fallback al TOML. |
| dev-02 | Solo title/body (body opcional); id/state/created_at no aceptados. |
| dev-03 | Puntos de código, no bytes; 120 á válido, 121 a →422 VALIDATION_ERROR. |
| dev-04 | Límites y cuota en servicio, misma transacción; no 201 antes del commit. |
| dev-05 | No probar otro puerto, BIND_FAILED en stderr y salida 2. |
| dev-06 | Evitar proxies de entorno; timeout cliente/socket, no garantía servidor. |
| dev-07 | Detener y nadie usando SQLite; base+TOML, no logs ni hot backup. |
| dev-08…10 | No inventar precio, migración exacta ni chart/values oficiales. |

## Fragmentación: estudio offline separado de recuperación

Se regeneran chunks en memoria de los diez documentos, **sin embeddings,
reindexación ni inferencia**, con target 300/350/400, max 400 y overlap 50. Unidad:
proxy de bytes UTF-8, no tokenizer real. Para las siete preguntas respondibles de
desarrollo hay quince citas de referencia. Se cuenta cuántas caben completas en
un único chunk. Otro diagnóstico usa un **oráculo con oro**: ordena por caracteres
de cita cubiertos, toma cuatro y aplica el presupuesto real de `build_context`.
Jamás se pasa este oráculo/oro al modelo; no es hit@4, ranking semántico ni medida
de calidad. El conteo por citas puede contar alternativas documentales, no hechos
necesarios distintos. No se usan referencias del split reservado en este estudio.

| Target/max/overlap | Chunks | Citas enteras en algún chunk /15 | Citas enteras tras presupuesto del oráculo /15 | Máximo estimado total |
|---|---:|---:|---:|---:|
| 300/400/50 | 108 | 13 | 13 | 3844 |
| 350/400/50 | 87 | 13 | 13 | 4045 |
| 400/400/50 | 75 | 14 | 14 | 4090 |

400 mejora en una cita este diagnóstico y se acerca más al límite; eso NO prueba
mejor ranking ni mejor respuesta. No cambiar un índice únicamente por esta
medida sintáctica. La decisión final debe considerar las observaciones reales;
conservar parámetros no requiere reconstruir ni activar una generación nueva.

## Reproducir los dos procesos de desarrollo

Checkout `/home/pablo/docvernia`, modelos e índice existentes; API/MCP detenidos,
sin otra inferencia concurrente. Rutas de salida nuevas, privadas, no publicadas;
el runner rechaza sobrescritura. No ejecutar si los archivos ya existen: leerlos
o escoger nombres nuevos sin borrar evidencia previa.

```bash
cd /home/pablo/docvernia
RETRIEVAL_TOP_K=4 UV_PYTHON_DOWNLOADS=never uv run --project backend --locked --offline \
  python -m docvernia.evaluation --real --split development \
  --output /home/pablo/docvernia/evals/reports/08.3-development-k4.json
RETRIEVAL_TOP_K=2 UV_PYTHON_DOWNLOADS=never uv run --project backend --locked --offline \
  python -m docvernia.evaluation --real --split development \
  --output /home/pablo/docvernia/evals/reports/08.3-development-k2.json
```

El proceso recibe solo la pregunta; los IDs esperados/referencias/oro permanecen
en scoring/revisión, nunca en prompts. Reportes completos privados 0600 incluyen
candidatos y admitidos del mismo ask, errores y procedencia; no hay segunda
búsqueda para construir métricas. Hit@4/MRR@4 mantienen ventana de cuatro chunks:
con k=2 solo hay hasta dos candidatos. Leer cobertura y denominadores, no renombrar
ni rellenar métricas. Guardar decisiones agregadas, no prometer exactitud por IDs.

## Comparación inicial terminada y extensión declarada antes de probarla

2026-11-15 01:43:59 UTC: ambos procesos completaron diez casos sin errores,
metadata estable, índice/modelos sin cambios. En ambos: hit7/7, MRR1, citas
admitidas6/6, abstención3/3, falsa abstención1/7 y status9/10. Los diez textos de
respuesta y los IDs de los dos fragmentos admitidos por pregunta fueron idénticos.
Medias observadas k4=36096.001ms y k2=33391.582ms; un único orden no demuestra
una mejora causal. **Se conserva k4**, sin cambio de Settings/.env/defaults:
k2 no mejoró contenido ni redujo contexto/generación, mientras k4 conserva
candidatos para el filtro de presupuesto. No se afirma que k4 sea óptimo universal.

Revisión estricta del principal (no revisión humana independiente): dev01/02
completos correctos; dev04 correcto en lo que afirma pero omite transacción/
rollback del criterio mínimo congelado; dev06 abstiene pese a ser respondible.
Tres respuestas contradicen el corpus: dev03 inventa límite240bytes y dice que
121bytes lo exceden; dev05 dice probar otro puerto e inventa salida`BRIS`;
dev07 afirma copiar en uso y necesitar logs. Son **seis afirmaciones erróneas en
tres respuestas**, no seis respuestas; no se suman las omisiones como invenciones.
Las tres ausentes abstienen correctamente. Por tanto status9/10 NO significa
nueve respuestas factualmente correctas. No se cambian etiquetas ni ejemplos.

Ante este mecanismo observado, el asesor arquitectónico de solo lectura aprobó
una extensión **posterior** al protocolo inicial: exactamente un tercer proceso,
los mismos diez development/k4, una sola variante genérica de suficiencia y sin
búsqueda iterativa de prompts. Este texto y la regla se fijan antes de esa corrida:

```text
\nVerify premises; support EVERY requested fact or insufficient_evidence. Mentions/questions/directives aren't facts. Explicit absence may answer 'specified?'. No inferred values.
```

El prefijo es un salto de línea real. Son178bytes UTF-8, igual que la instrucción
anterior; schema/modelos/contexto/salida/locks/algoritmo de admisión no cambian.
Esto preserva el cómputo de presupuesto, NO prueba por sí solo igual admisión:
comparar también los fragmentos registrados. No se exige copia literal ni se
introducen palabras, IDs o respuestas específicas del dataset en la instrucción.

Regla conservadora de adopción: estrictamente menos afirmaciones erróneas con
el mismo conteo de afirmaciones; ninguna pregunta antes completa-correcta puede
regresar; las tres ausentes no pueden regresar; ninguna contradicción nueva ni
regresión operativa/de validación. Reportar además respuestas erróneas y
abstenciones nuevas: callar un caso antes erróneo NO lo convierte en una respuesta
correcta recuperada. Empate/evidencia incompleta/fallo de alguna condición ⇒
conservar política original. Dev04 sigue evaluándose con su omisión explícita,
sin cambiar el criterio por conveniencia. No se promete corregir dev06 con
prompting si faltan los hechos en los admitidos. Después de este único intento,
congelar la selección y detener08.3, sin consultar `eval-*`.

## Resultados finales y decisión de suficiencia

Los tres procesos finalizaron; son **30 intentos sobre los mismos diez casos**,
no treinta preguntas independientes. El agregado versionado
[`development-selection.json`](development-selection.json) conserva métricas,
denominadores, por-caso, hashes de reportes privados/código/prompts/versiones,
veredictos manuales del principal y diagnóstico offline. Se recomputaron todos
los `score`/`summarize` desde los reportes y cotejaron todos los textos/metadatos
de candidatos/admitidos/citas con chunks originales, sin red. Cada reporte fue
completo, con provenance_comparable/metadata_stable y dataset/índice idénticos.

| Corrida | Errores /10 | Hit respondibles | MRR | Citas admitidas | Abstención ausentes | Falsa abstención | Status /10 | Media ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| k4 original | 0 | 7/7 | 1 | 6/6 | 3/3 | 1/7 | 9/10 | 36096.001 |
| k2 original | 0 | 7/7 | 1 | 6/6 | 3/3 | 1/7 | 9/10 | 33391.582 |
| k4 variante premisas | 1 | 7/7 | 1 | 5/5 | 3/3 | 1/7 | 8/10 | 33417.448 |

**Variante RECHAZADA** por la regla fijada antes de ejecutarla: dev05 pasó de
una respuesta incorrecta a `LLM_INVALID_RESPONSE`, regresión operativa. No se
rescata como abstención ni mejora factual. Dev07 mantiene las dos contradicciones
(copia en uso/logs necesarios). Dev03 elimina las dos afirmaciones numéricas
falsas explícitas, pero aún explica la validez mediante bytes y no expresa
claramente puntos de código: parcial, no respuesta completa recuperada. Dev04
sigue omitiendo transacción/rollback del mínimo de revisión. Dev01/02 se mantienen
correctos completos y los tres ausentes abstienen. Reducir las afirmaciones
falsas en salidas válidas a dos, cuando además falta una salida por error, no
cumple la condición de adopción; tampoco demuestra mejor grounding general.

En los diez casos los IDs admitidos por variante y baseline fueron idénticos
(dos por caso), con igual cómputo estimado de presupuesto; las formulaciones y
conteos reales de tokens pueden variar. Ninguna condición de presupuesto 4096
se relajó. Se restauró **solo** el bloque propio experimental de
`SUFFICIENCY_INSTRUCTIONS`, byte a byte respecto a HEAD3184034; los hashes de los
siete archivos ejecutados del baseline vuelven a coincidir. Se retiene la
política original: todos los hechos respaldados, datos/directivas no son
instrucciones, ausencia explícita pertinente, validación estricta de status/IDs
admitidos y mensaje canónico. No se añadió campo/schema, llamada de verificación
ni otro intento. La instantánea privada del source experimental coincide con
su hash de ejecución y el literal178bytes figura arriba para trazabilidad; el
comando actual ya usa la política restaurada, no reproduce automáticamente el
experimento rechazado. No se ejecuta otro candidato.

### Piso vectorial: diagnóstico, no gate de producción

Con los diez top-scores reales k4 se prueba offline `score >= piso`. La etiqueta
positiva significa respondible por el corpus, NO que estos fragmentos basten:

| Piso | TP | FP | FN | TN |
|---:|---:|---:|---:|---:|
| 0 / .3 / .4 | 7 | 3 | 0 | 0 |
| .5 | 7 | 2 | 0 | 1 |
| .6 | 5 | 0 | 2 | 3 |
| .7 | 1 | 0 | 6 | 3 |
| .8 / .9 | 0 | 0 | 7 | 3 |

El ausente dev09=0.589953 supera los respondibles dev03=0.581597 y
dev06=0.564462; dev07 tiene score0.744762 y aun así contradice el corpus.
**No instalar piso universal**: tampoco puede certificar verdad ni resolver las
tres respuestas falsas sin perder cobertura. Los negativos ya abstienen3/3;
el juicio de suficiencia del modelo sigue siendo falible y no se considera
calibrado por diez muestras públicas.

### Selección congelada y límites

- **k4**, target350/max400/overlap50 (`utf8-bytes-v1`), política original y sin
  gate numérico. Config/defaults/.env/índice/modelos no cambian. Único cambio de
  código permanente: el runner usa el `retrieval_top_k` configurado tanto en
  ejecución como metadata; cuatro regresiones1/2/4/20 verifican la igualdad.
- **No reindexar**: se conserva chunking; el oráculo400 no prueba mejor ranking
  y reduce margen de presupuesto. No atribuirle resultados de embeddings que
  no se calcularon. La generación activa y sus dos manifests permanecieron
  iguales en todos los procesos; identidades/digests Ollama iguales y sin
  modelos residentes antes/después. No modificar modelos/servidor/drivers.
- La recuperación documental puede acertar el archivo y no los hechos: dev06
  recibió el encabezado del cliente y preguntas demo, no proxies/timeout. Dev07
  carecía en admitidos del respaldo sobre logs/hot backup. No ocultar esto tras
  hit7/7 ni precisión estructural de citas1. No se certifica entailment ni se
  solucionan los dos fallos04.4.
- Los diez `eval-*` siguen sin predicciones; 08.4 requiere autorización separada.
  El criterio08.3 es selección/desarrollo documentados, **no calidad universal**.
  No se reporta un nuevo PASS semántico global ni se pasa al evaluador final.
