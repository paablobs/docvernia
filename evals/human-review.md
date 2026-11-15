# 08.4 — Confirmación de revisión comunicada por el usuario

**08.4 cerrada por confirmación global del usuario, recibida el 2026-11-15 UTC.**
El usuario comunicó: **«Revisado 08.4 todo ok»**. Se registra esa declaración
como revisión y aceptación global del informe para cerrar la tarea; no como una
verificación independiente realizada por el asistente. No se inicia09.1.

No se aportaron identidad legal, fecha/hora exacta de realización de la revisión,
ni veredictos o comentarios individuales por fila. El asistente no los inventa.
La fecha anterior es la de recepción de la confirmación, no una fecha de revisión
reconstruida. No se atribuye al usuario la autoría de la pre-revisión del agente.

## Identificación del material

- Corrida única2026-11-15: [final-evaluation.json](final-evaluation.json).
- SHA256 del reporte conservado y asociado a esta tarea:
  `ccc9b1411092cf73572ef40859ce1ad521f98d6476128158eb2b5ca57c1c024e`.
  El usuario no dictó un hash en su confirmación; no se presenta como firma suya.
- Diez filas `rows[0]`…`rows[9]`, IDs eval-01…eval-10; oro en
  [questions.jsonl](questions.jsonl), `split=evaluation`.
- Fuentes originales ficticias: [examples/docs](../examples/docs/).
- [Resultados y pre-revisión del asistente](final-results.md): conserva
  contradicciones, omisiones, citas parciales y el error operativo originales.

## Registro de alcance

- Persona revisora declarada: usuario de esta conversación; sin identificador
  adicional aportado. No se infiere identidad desde la configuración de Git.
- Fuente: mensaje explícito del usuario «Revisado 08.4 todo ok».
- Confirmación recibida: 2026-11-15 UTC.
- Alcance comunicado: global para08.4; aceptación del informe y cierre de tarea.
- Detalle por caso: no comunicado. No se sustituye por observaciones del asistente.
- Verificación independiente de identidad, lectura o momento de revisión: no
  realizada; esta hoja registra la declaración, no es un sistema de autenticación.

## Desglose por fila — no aportado en la confirmación global

Esta tabla conserva los diez casos identificables, sin fabricar juicios humanos.
«No desglosado» no significa que el contenido factual sea correcto ni que las
citas soporten todas las afirmaciones. Las observaciones previas del asistente
siguen separadas en `final-results.md`.

| Caso / fila | Hechos, veredicto humano | Completitud humana | Citas, veredicto humano | Justificación / pasajes humanos |
| --- | --- | --- | --- | --- |
| eval-01 / 0 | No desglosado | No desglosado | No desglosado | No aportados |
| eval-02 / 1 | No desglosado | No desglosado | No desglosado | No aportados |
| eval-03 / 2 | No desglosado | No desglosado | No desglosado | No aportados |
| eval-04 / 3 | No desglosado | No desglosado | No desglosado | No aportados |
| eval-05 / 4 | No desglosado | No desglosado | No desglosado | No aportados |
| eval-06 / 5 | No desglosado | No desglosado | No desglosado | No aportados |
| eval-07 / 6 | No desglosado | No desglosado | No desglosado | No aportados |
| eval-08 / 7 | No desglosado | No desglosado | No desglosado | No aportados |
| eval-09 / 8 | No desglosado | No desglosado | No desglosado | No aportados |
| eval-10 / 9 | No desglosado | No desglosado | No desglosado | No aportados |

## Decisión registrada y límites preservados

La confirmación global permite cerrar08.4 con su evidencia y limitaciones; no
convierte resultados fallidos en PASS ni autoriza otra tarea o publicación.
Se conservan abstención2/3 frente a >=80 %, falsa abstención eval-04, error
`LLM_INVALID_RESPONSE` eval-05, contradicción sobre cuerpos completos en logs,
SLA99.99 % inventado y los problemas de completitud/soporte registrados.
No se modificaron respuestas, etiquetas, referencias, métricas o parámetros,
ni se repitieron preguntas para obtener un resultado favorable.

`verify_final.py` sigue devolviendo `human_review: NOT_VERIFIED`: verifica
aritmética/procedencia/contextos offline, no autentica esta declaración ni a una
persona. El cierre documental y la verificación técnica son evidencias distintas.
No se promete fidelidad general, ausencia de alucinaciones, resistencia a
inyección, calidad de producción ni cumplimiento del objetivo de abstención.

Si se amplía la revisión, contrastar pregunta/referencia/respuesta o error y
cada fragmento efectivamente citado con el Markdown original, separando hechos,
omisiones y soporte íntegro de citas. No rellenar automáticamente desde el oro
ni interpretar un ID válido como entailment. No repetir ni ajustar con estos
reservados. Próximo ID09.1, solo bajo autorización separada.
