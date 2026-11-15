# Cierre de v1: entrega, pruebas y límites (09.5)

Fecha de revisión: **2026-11-15 UTC**. Entrega funcional/documental de un
**prototipo local**, no certificación de respuestas fiables ni versión apta para
producción. El [plan](../DOCVERNIA_CODEX_PLAN.md) sigue siendo el único TODO;
[PROGRESS](../PROGRESS.md) conserva intención, ejecución, pruebas y commits.
Este balance no crea otra lista de tareas ni autoriza trabajo adicional.

## Qué funciona y qué no significa

Docvernia indexa una carpeta de Markdown UTF-8, recupera fragmentos y genera una
respuesta con fuentes mediante Ollama local. CLI, API y UI comparten servicios;
MCP ofrece lectura/búsqueda sobre el mismo índice, **no generación LLM**.
La persistencia se comprueba con una nueva instancia de API y un cliente MCP
independiente. No hay entrenamiento, fallback cloud, descarga automática de
modelos, historial conversacional ni carga de archivos desde el navegador.

Una respuesta `answered` significa que superó validación estructural; una cita
con ID/texto/líneas reales **no garantiza respaldo factual**. Infraestructura,
recuperación y calidad de generación se evalúan por separado.

## Revisión de la definición de v1

Esta tabla contrasta criterios con evidencia, no duplica el TODO del plan.
Los documentos enlazados son registros fechados: sus frases «siguiente tarea»
reflejan aquel momento, no el estado actual.

| Criterio | Evidencia real y alcance |
| --- | --- |
| Instalación documentada desde locks | [README](../README.md) y [copia nueva09.4](clean-install.md): nuevas `.venv`/`node_modules`, HOME/configs aislados. Requiere toolchain, Ollama/modelos existentes; admite cachés. No es un SO virgen. |
| Markdown, chunks e índice persistente | [Arquitectura](architecture.md) y [registro09.4](clean-install-evidence.json): 10 documentos ficticios, 87 chunks, dimensión medida 768, 0 errores, generación nueva. |
| Respuesta con fuentes y abstención | [Demo09.3](demo/evidence.json): dos POST reales, respuesta Python/SQLite con fuente exacta y precio no documentado con insuficiencia/cero fuentes. Casos públicos conocidos, no benchmark ciego. |
| Reapertura sin reindexar | [09.4](clean-install-evidence.json): cerrar API, otro PID, mismo documento íntegro y búsqueda real; ACTIVE estable y una sola generación. |
| UI conectada, estados y fuentes | [Progreso06.3](../PROGRESS.md): pruebas de navegador históricas y revisión visual; tests Node actuales. La captura opcional09.3 falló antes de `/ask`; no hay vídeo/captura nuevos que certifiquen la demo. |
| MCP con cliente real | [Guía](mcp-connection.md), demo y09.4: SDK oficial stdio, tres tools, diez documentos, texto original y búsqueda semántica. No certifica host VS Code/Copilot interactivo. |
| Evaluación reproducible y revisión | [08.4](../evals/final-results.md): diez casos congelados, métricas/fallos completos; [confirmación global del usuario](../evals/human-review.md), sin inventar veredictos humanos por fila. |
| Checks sin GPU/modelos e integración local | [CI](ci.md), tests del arnés y09.4: lint/tests/typecheck/build; integración real separada. No se observó ejecución remota de Actions. |
| Datos sensibles fuera de Git | Revisión del árbol versionado en09.5: sin `.env`, pesos, índices, entornos, logs ni reportes privados. Las evidencias elegidas contienen el corpus ficticio público; esto no es auditoría exhaustiva de secretos/historial. |
| Continuidad y problemas explícitos | Plan y PROGRESS reconciliados con Git; limitaciones debajo y publicación manual en [su guía](publishing.md). El commit de cierre es local; no hay push/tag/release en09.5. |

## Pruebas reales que se conservan, sin repetirlas

### Instalación nueva09.4

Corrida corregida **2026-11-15T19:08:28.098296–19:48:53.282171 UTC**, base
`e9329da682047ed06b8a0223c751516f0e76912e` más overlay del arnés identificado por
SHA256. [Evidencia pública](clean-install-evidence.json) y [protocolo](clean-install.md).

- Locks instalados, `doctor`, indexación **2133.720 s** (unos35m33s), 87 chunks.
- **Un POST** `/ask`, HTTP200, `answered`, `elapsed_ms=89973`; cita de la tabla
  pública `09-demo-questions.md`, líneas8–12, Python3.12/SQLite>=3.35. El motor
  conserva hasta dos chats por validación; un POST no demuestra un solo chat.
- Otra API recuperó el mismo documento y cuatro hits; MCP independiente listó
  tres tools/diez documentos, leyó texto exacto y devolvió cuatro hits reales.
- Inputs archivados, locks, ACTIVE y digests de modelos estables. El índice
  principal no fue reconstruido; se compararon sus metadatos, no cada byte de
  los archivos operativos Chroma.
- **1165 pytest PASS**, **70 Node PASS/0 skips**, Ruff/ESLint/typecheck/build;
  **337 warnings Chroma legacy config existentes**, visibles. Otros **17 tests**
  unitarios del arnés pasaron fuera de esa copia.
- Primer intento detenido durante indexación para corregir el arnés: reporte
  `failed` conservado, embeddings parciales, sin `/ask` ni respuesta descartada.
  Se retomó la misma corrida corregida tras cancelación de la supervisión, no
  se repitió para elegir una respuesta mejor.

### Evaluación final08.4: resultados no corregidos

Única corrida de diez casos, **2026-11-15T16:04:22.915138–16:09:46.853246 UTC**.
Dataset pequeño/público, familias vistas y respuestas demo indexadas: **no holdout
ciego**. [Reporte original](../evals/final-evaluation.json), 76984 bytes, SHA256
`ccc9b1411092cf73572ef40859ce1ad521f98d6476128158eb2b5ca57c1c024e`.

| Medida | Resultado retenido |
| --- | --- |
| Hit@4 documental, positivos | 7/7 |
| MRR@4, positivos | 6/7 ≈0.8571 |
| Citas mecánicamente válidas | 8/8 en seis respuestas; no entailment |
| Abstención correcta, negativos | **2/3 ≈66.7 %, incumple objetivo orientativo 80 %** |
| Falsa abstención | 1/7 positivos (`eval-04`) |
| Errores | 1/10, `LLM_INVALID_RESPONSE` (`eval-05`); no es abstención |
| Coincidencia de status | 7/10; **no exactitud factual** |
| Latencia, diez intentos | Media 31979.193 ms, p50 31039.781 ms, p95 44193.317 ms; no SLA |

`eval-06` contradice su fuente al afirmar que se guardan payloads completos;
`eval-10` inventa un SLA de 99.99 %. Permanecen intactos. Los fallos de canary/inyección
y el inventado límite de 0 RPS de [04.4](evidence-04.4.md) tampoco se han resuelto.
No se reejecutó el reservado, no se ajustó prompt/modelo/oro y no se sustituyeron
respuestas para cerrar v1. El verificador offline dice `human_review: NOT_VERIFIED`:
comprueba consistencia, **no autentica personas** ni invalida la confirmación
humana global registrada previamente.

## Problemas pendientes y frontera de uso

Registro de problemas conocidos, **no nueva lista ejecutable ni autorización para
corregirlos**. Cualquier siguiente trabajo exige una petición nueva.

| Problema / no verificado | Consecuencia y precaución actual |
| --- | --- |
| Alucinaciones, contradicciones, omisiones, inyección y abstención insuficiente | Leer fuentes originales; no usar decisiones críticas sin revisión humana. Validar JSON/IDs no resuelve el problema. |
| Preguntas públicas/pequeña muestra contaminada | Las métricas no se extrapolan a corpus privados ni predicen precisión general. |
| Latencia alta y keep_alive=0/batch1 | Indexado observado ~35m33s y ask09.4 ~90s; no prometer demo en tiempo real, rendimiento o SLA. Timeout por fase no es deadline global. |
| Contexto4096/salida512 y proxy UTF-8 bytes350/400/50 | Puede excluir evidencia útil; el presupuesto no es una medición universal del tokenizer. |
| Helper opcional de navegador: timeout `Page.navigate` y limpieza tras señal | Captura09.3 no disponible; no se reparó el helper en estas tareas. No inventar captura ni afirmar suite browser nueva. |
| Host MCP interactivo, GPU efectiva y CI remota no observados/certificados | SDK real no prueba el editor; metadatos/doctor no prueban GPU; publicar workflow no prueba ejecución. Verificación futura separada. |
| Warnings Chroma y hallazgo histórico de npm | 337 avisos legacy config en 09.4; auditoría anterior: 10 vulnerabilidades moderadas de desarrollo/0 producción, **no audit nuevo ni estado de seguridad actual**. No se hizo autofix/upgrade de dependencias. |
| Sin autenticación/multiusuario/cola/HA | Solo loopback numérico y un recurso IA cooperante por índice. Host/Origin/CORS no son autenticación ni aislamiento del SO. No exponer API/UI a LAN/Internet. |
| Logs/terminal/reportes/host externo | Privacidad del runtime propio no garantiza cero logs ajenos. Host MCP puede enviar texto a un proveedor externo; revisar su política y no publicar datos privados. |
| Licencias no uniformes | MIT propio no cubre terceros ni pesos; Gemma tiene términos/política específicos. [Inventario directo](../THIRD_PARTY_NOTICES.md) no es auditoría legal/transitiva universal. |

## Verificación de este cierre documental

Los comandos siguientes son comprobaciones locales sin inferencia ni instalación
nueva; requieren las dependencias ya instaladas desde los locks. No ejecutan de
nuevo el arnés `--run`, demo ni evaluación real:

```bash
UV_OFFLINE=true ./scripts/check.sh
python3.12 scripts/test_verify_clean.py
uv run --locked --offline --project backend ruff check scripts/verify_clean.py scripts/test_verify_clean.py
uv run --locked --offline --project backend ruff format --check scripts/verify_clean.py scripts/test_verify_clean.py
uv run --locked --offline --project backend python evals/verify_final.py
```

Resultados nuevos de **09.5, 2026-11-15T20:30:20–20:32:14 UTC**: Ruff (52 archivos),
**1165 pytest PASS** en103.02s con337 warnings Chroma existentes, ESLint,
**70 Node PASS/0 skips**, typecheck/build y **17 tests del arnés PASS** (1.213s).
Ruff de ambos scripts y verificador offline08.4 PASS con SHA original y
`human_review: NOT_VERIFIED`, sin nueva evaluación. Guardas documentales:
**62 enlaces/anchors**, **22 bloques Bash**, **10 escenarios con Git simulado**
(rechazar origin existente/URL con credenciales, árbol sucio, HEAD detached y
fetch fallido, entre otros); no se ejecutó publicación real. **122 archivos
versionados protegidos byteidénticos** a207ee3e y tres evidencias JSON intactas.

PROGRESS detalla comandos y alcance. Esto es verificación documental/software,
separada de las pruebas reales anteriores: no es certificación nueva de Ollama,
GPU, UI, host, secretos de todo el historial ni Actions.

## Entrega y siguiente paso

Instalación/uso: [README](../README.md). Arquitectura: [guía](architecture.md).
Demo y licencias: [guion](demo.md), [MIT](../LICENSE),
[terceros/modelos](../THIRD_PARTY_NOTICES.md). Publicación exclusivamente por el
usuario: [instrucciones](publishing.md), con ruta para origin existente y ruta
para repo vacío nuevo. No crear repo, cambiar visibilidad/remotos, publicar,
etiquetar ni desplegar automáticamente.

**No hay próximo ID en este plan al cerrar09.5.** Los problemas descritos no
quedan resueltos por marcar el cierre documental; se espera nueva autorización.
