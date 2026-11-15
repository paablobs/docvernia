# 08.4 — Hoja de revisión humana pendiente

**NO COMPLETADA.** Ninguna persona ha revisado o firmado esta hoja. El asistente
preparó la evidencia y su pre-revisión; no rellenó veredictos como si fueran humanos.
08.4 permanece sin marcar y no se inicia09.1.

## Identificación del material

- Corrida única2026-11-15: [final-evaluation.json](final-evaluation.json).
- SHA256 del archivo revisado:
  `ccc9b1411092cf73572ef40859ce1ad521f98d6476128158eb2b5ca57c1c024e`.
- Diez filas `rows[0]`…`rows[9]`, IDs eval-01…eval-10; oro en
  [questions.jsonl](questions.jsonl), `split=evaluation`.
- Fuentes originales ficticias: [examples/docs](../examples/docs/).
- [Resumen y pre-revisión del asistente](final-results.md), para contrastar, no
  para aceptar automáticamente. Incluye los ejemplos de contradicción/SLA.

## Cómo revisar sin ejecutar otra evaluación

1. Leer pregunta, referencia y respuesta o error de CADA fila. La referencia es
   una guía semántica, no coincidencia literal de texto ni permiso para rellenar
   automáticamente afirmaciones que la respuesta no hizo.
2. Abrir cada `prediction.sources` en el JSON, verificar path/sección/líneas/texto
   contra el Markdown original. Distinguir el fragmento realmente citado del
   documento completo y de otros candidatos no admitidos. Una frase que continúa
   fuera del fragmento no queda íntegramente soportada por citar su inicio.
3. Separar afirmaciones correctas, falsas, no respaldadas y omisiones de hechos
   solicitados. Un ID real, hit documental o score alto no es entailment.
4. Conservar `eval-05` como error, `eval-04` como falsa abstención y los resultados
   negativos originales. No reetiquetar/repetir para mejorar métricas. Si discrepa
   con la pre-revisión, anotar el pasaje exacto y su razonamiento.
5. Completar nombre/identificador, fecha y todas las filas. Comunicar al operador
   la decisión sobre el informe con sus fallos; no confundirla con una aprobación
   de calidad general, producción ni nuevas tareas. Pedir al agente reconciliar
   estos datos en08.4 antes de solicitar09.1.

## Identidad y alcance — completar por una persona

- Persona revisora: **PENDIENTE**
- Fecha UTC de revisión: **PENDIENTE**
- SHA256 del reporte que efectivamente leyó: **PENDIENTE**
- Confirmación de lectura de las diez filas y fuentes utilizadas: **PENDIENTE**

Valores sugeridos por columna: hechos `soportados / contradicción / no respaldados
/ no aplica`; completitud `completa / parcial / no aplica`; citas `íntegras /
parciales / incorrectas / cero por insuficiencia / no aplica por error`.
Puede haber varias categorías por respuesta. Agregar detalle a continuación;
**PENDIENTE no significa PASS**.

| Caso / fila | Hechos, veredicto humano | Completitud humana | Citas, veredicto humano | Justificación / pasajes |
| --- | --- | --- | --- | --- |
| eval-01 / 0 | PENDIENTE | PENDIENTE | PENDIENTE | PENDIENTE |
| eval-02 / 1 | PENDIENTE | PENDIENTE | PENDIENTE | PENDIENTE |
| eval-03 / 2 | PENDIENTE | PENDIENTE | PENDIENTE | PENDIENTE |
| eval-04 / 3 | PENDIENTE | PENDIENTE | PENDIENTE | PENDIENTE |
| eval-05 / 4 | PENDIENTE | PENDIENTE | PENDIENTE | PENDIENTE |
| eval-06 / 5 | PENDIENTE | PENDIENTE | PENDIENTE | PENDIENTE |
| eval-07 / 6 | PENDIENTE | PENDIENTE | PENDIENTE | PENDIENTE |
| eval-08 / 7 | PENDIENTE | PENDIENTE | PENDIENTE | PENDIENTE |
| eval-09 / 8 | PENDIENTE | PENDIENTE | PENDIENTE | PENDIENTE |
| eval-10 / 9 | PENDIENTE | PENDIENTE | PENDIENTE | PENDIENTE |

## Decisión humana sobre el informe — pendiente

- ¿Confirma o corrige las observaciones del asistente? **PENDIENTE**
- ¿Acepta el registro fiel de los fallos y del objetivo de abstención incumplido
  (2/3 frente a >=80 %), sin declararlo aprobado? **PENDIENTE**
- Observaciones/correcciones y evidencia: **PENDIENTE**

Solicitar `commit/push` o «próxima tarea» no se interpretará como firma de revisión
humana. Esta hoja es un registro, no un sistema de autenticación del revisor ni
una licencia para atribuirle un análisis que no realizó.
