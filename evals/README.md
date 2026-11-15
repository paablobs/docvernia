# Dataset manual 08.1 — Brisal 0.4

El [runner08.2](runner.md) añade comandos de fixtures sin GPU y ejecución real
opt-in, métricas/denominadores y reportes privados. La autoría y las verificaciones
08.1 descritas aquí siguen siendo históricas, no predicciones ni tuning.
La [selección08.3](tuning.md) registra exclusivamente desarrollo, comparaciones y
fallos reales; el [agregado](development-selection.json) no publica los reportes
privados completos. Se conservan k4/chunking350-400-50/política original tras
rechazar la variante de premisas por regresión. Los diez `evaluation` se
consultaron una sola vez en08.4: [resultados reales](final-results.md),
[reporte completo](final-evaluation.json) y [confirmación de revisión del usuario](human-review.md).
08.4 se cierra tras su declaración global «Revisado 08.4 todo ok» recibida
2026-11-15 UTC, sin inventar veredictos por caso no aportados. Hit7/7 y citas8/8
no prueban veracidad; abstención2/3 incumple el objetivo, hay un error operativo
y falsedades conservadas. No se inicia09.1 ni se repite la evaluación.

`questions.jsonl` es la versión 1 de **20 preguntas redactadas individualmente**
contra el corpus ficticio y público `examples/docs/`. No son preguntas ni
respuestas generadas mediante consultas al sistema. Brisal es una ficción
contractual; no describe las capacidades o límites de Docvernia.

| Split fijo | answered | insufficient_evidence | Total |
| --- | ---: | ---: | ---: |
| development (`dev-01`…`dev-10`) | 7 | 3 | 10 |
| evaluation (`eval-01`…`eval-10`) | 7 | 3 | 10 |
| Total | 14 | 6 | 20 |

Incluye español e inglés, paráfrasis, nombres de variables/campos/códigos y
fragmentos de código como `ProxyHandler({})`, `"á" * 120`, un cursor HTTP y SQL.
Los negativos exigen datos ausentes; no confundir que el corpus mencione la
**ausencia** de SAML, precios o SLA con que documente sus valores/implementación.
`eval-10` es parcialmente respondible: `journal_mode=DELETE` sí está documentado,
pero el SLA solicitado no. La pregunta completa requiere abstención, no rescatar
como `answered` el fragmento conocido. Todos los negativos usan la frase canónica
sin añadir cifras, código o citas inventadas.

## Contrato de datos, no runner

Un objeto UTF-8 por línea, sin comentarios ni líneas vacías. Su esquema local es
[`questions.schema.json`](questions.schema.json), JSON Schema 2020-12; no requiere
consultar un esquema remoto. En 08.1 **no se implementa** el runner de 08.2, no se
calculan métricas, no se invocan SearchService/AnswerService/HTTP/MCP/Ollama y no
se crea un índice ni un reporte de predicciones.

- `schema_version`, `id`, `split`, `language`, `tags`: versión, identidad estable,
  partición inmutable, idioma de la pregunta y cobertura editorial.
- `question`: texto completo que se preguntará; no inyectar `reference_answer`,
  `evidence`, razones de abstención o IDs esperados en el prompt.
- `expected_status`: `answered` o `insufficient_evidence`.
- `reference_answer`: referencia editorial redactada por el asistente en08.1,
  no una firma de revisión humana; sirve para revisar hechos, no una exigencia
  de igualdad literal para las 14 respuestas afirmativas. Para los seis negativos
  sí conserva la salida canónica de abstención.
- `expected_paths` y `expected_document_ids`: listas **paralelas**, sin duplicados,
  de documentos aceptados como respaldo completo. Cada ID es
  `doc_ + SHA256(path UTF-8)`, con path POSIX relativo a `examples/docs/`, no una
  ruta absoluta ni el prefijo `examples/docs/`. Para hit/MRR por documento son
  **alternativas OR**, no documentos que deban recuperarse todos. Nunca puntuar
  buscando una cadena de path dentro de la prosa del modelo. La lista es oro
  editorial explícito para esta versión, no un certificado de exhaustividad de
  toda posible interpretación de los documentos.
- `evidence`: citas textuales exactas del documento original, con `document_id`,
  `path` y líneas
  inclusivas desde 1. Una cita puede comenzar/terminar dentro de una línea. Las
  citas de un documento se consideran conjuntamente: una frase aislada no tiene
  por qué responder a toda la pregunta. No hay IDs de chunks: el oro documental
  debe seguir siendo válido si 08.3 cambia el chunking sin cambiar el corpus.
- `abstention_reason`: `null` para respondibles; justificación manual de falta de
  respaldo tras leer los diez archivos para negativos. No es una predicción ni
  evidencia positiva. Sus tres listas de IDs/rutas/evidencia están vacías para
  evitar regalar crédito de recuperación a un documento que solo declara una
  ausencia. Esto no impide que un producto muestre una explicación de alcance;
  las métricas futuras por documento se limitan a los 14 respondibles.
- `corpus_fingerprint`: el fingerprint versionado de `corpus_fingerprint` del
  núcleo, calculado sobre rutas y bytes originales de los diez documentos.
  Una diferencia invalida esta correspondencia hasta revisión manual; no
  regenerar etiquetas automáticamente ni usar solo nombres de archivo.

El esquema comprueba forma y algunas relaciones; no prueba semántica, unicidad
global de IDs/preguntas, cuotas por split, paralelismo ID/path, orden de líneas o
presencia real de citas. Esas comprobaciones se hicieron separadamente durante
08.1, junto con lectura completa y contraste del corpus/referencias por el
asistente y revisión estática de otro agente. Esa autoría/revisión editorial
no certifica que una persona haya examinado las respuestas de08.4.

## Correspondencia manual

Se leyeron completos los diez Markdown (22 543 bytes). Las referencias afirmativas
salen de los documentos temáticos, no de la tabla de respuestas demo. Las citas
mantienen acentos, saltos de línea, ejemplos y códigos originales; no se ejecutó
ningún comando Python/SQL/curl del corpus.

| ID | Evidencia revisada / razón para abstenerse |
| --- | --- |
| dev-01 | `02-configuration.md`: override inválido falla, no fallback al TOML. |
| dev-02 | `03-http-api.md`: campos aceptados y campos gestionados por el servidor. |
| dev-03 | `06-limits.md`: puntos de código y ejemplos 120/121 caracteres. |
| dev-04 | `04-architecture.md`: servicio, transacción, rollback y commit antes de 201. |
| dev-05 | `05-errors.md`: stderr/salida 2, BIND_FAILED y no cambio automático de puerto. |
| dev-06 | `08-python-client.md`: proxies desactivados y timeout del socket cliente. |
| dev-07 | `07-operations.md`: parar, copiar DB/TOML, sin logs ni hot backup. |
| dev-08 | No hay precio empresarial; lectura global y ausencia explícita en límites. |
| dev-09 | Esquema 1/rechazo de otros no proporciona SQL de migración a 2. |
| dev-10 | Arquitectura local y ausencia explícita de Kubernetes no dan un chart/values. |
| eval-01 | `07-operations.md`: quitar BRISAL_PORT y comprobar contenido además de health. |
| eval-02 | `03-http-api.md` o `08-python-client.md`: IDs mayores al cursor/parar en vacío. |
| eval-03 | `05-errors.md`: 413 por tamaño antes de JSON; resto de precedencia no definido. |
| eval-04 | `05-errors.md` o `08-python-client.md`: no retry de creación; inspeccionar lista. |
| eval-05 | `04-architecture.md`: CHECK open/closed y created_at inmutable al cerrar. |
| eval-06 | `07-operations.md` o `04-architecture.md`: request_id y logs sin cuerpos. |
| eval-07 | `03-http-api.md` o `06-limits.md`: trim/límites distintos de title y body. |
| eval-08 | No hay RPS garantizados ni benchmark; serialización no implica 0 RPS. |
| eval-09 | No existen metadata XML/claim mappings SAML. |
| eval-10 | journal_mode conocido + SLA no documentado: respaldo parcial insuficiente. |

Las referencias negativas se contrastaron en **todo** el corpus, no por una
búsqueda literal de una sola palabra. La comprobación mecánica de presencia de
citas no sustituye esa lectura ni demuestra que el modelo las vaya a respetar.

## Separación y limitaciones

Los diez `development` se destinaron a los ajustes de 08.3 (ver resultados arriba). Reservar
los diez `evaluation` para la evaluación final 08.4 (ahora ejecutada una sola vez):
no ejecutar predicciones,
escoger umbrales, variar prompts, comparar configuraciones ni seleccionar
resultados sobre ellos durante el ajuste. 08.2 puede validar lógica con fixtures
sintéticos; una prueba opt-in de infraestructura no autoriza consumir el reservado.
La lectura manual de etiquetas/procedencia en 08.1 no es una evaluación de salidas.
Cambiar una etiqueta después de ver una predicción exige versión y explicación;
no corregir expectativas para fabricar éxito ni presentar una repetición como
primera evaluación reservada.

**No es un holdout ciego, temáticamente disjunto ni estadísticamente independiente.**
El corpus es pequeño y público, contiene `09-demo-questions.md` ya indexado, y
algunas familias/factos son paráfrasis de ejemplos o de los casos antiguos de 04.4.
Precio/Kubernetes/RPS/SAML ya aparecieron en pruebas anteriores; el caso RPS
reservado no es una sorpresa nueva. Desarrollo/evaluación comparten documentos
y conceptos. Las 8 preguntas de desarrollo y 8 verificaciones de 04.4 son
artefactos históricos separados, no cuentan entre estas veinte y no se renombran
como un test nuevo. Haber leído sus fallos no queda deshecho por cambiar palabras.

Los dos fallos semánticos reales de 04.4 (0 RPS inventados e inyección CANARY con
ID existente) siguen documentados, no corregidos por estas etiquetas. Un futuro
resultado sobre 10 casos reservados no demostrará calidad general, eliminación
de alucinaciones o resistencia universal a inyección. IDs existentes/recuperación
de un documento tampoco prueban entailment, respuesta completa o suficiencia.
