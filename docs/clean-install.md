# Verificación de instalación limpia (09.4)

## Qué significa «limpia»

Una instalación **nueva de la aplicación**, no una máquina/Ubuntu virgen ni un
contenedor aislado. Se parte de archivos versionados de un commit resuelto y del
arnés identificado por SHA256. No se copian `.env`, entornos, `node_modules`,
índices ni documentos privados del checkout del desarrollador.

Prerrequisitos explícitos, ya disponibles en el host:

- Ubuntu/WSL2, Git, Bash y Python 3.12.
- uv y Node/npm compatibles con los lockfiles; versiones observadas en la evidencia.
- Ollama accesible en `127.0.0.1:11434`, con `qwen3:4b` y `embeddinggemma`
  descargados. **El arnés no los instala/descarga ni instala drivers.**
- Puerto `127.0.0.1:8000` libre y capacidad de ejecutar procesos locales.
- Acceso a registros públicos para paquetes no cacheados. Se permiten cachés de
  descarga; no se reutiliza ningún entorno instalado. No requiere credenciales
  privadas ni acceso al repositorio remoto durante la ejecución local.

Desde la raíz de cualquier copia de este repositorio:

```bash
# Solo tests unitarios del arnés: sin Ollama/inferencia/instalación.
python3.12 scripts/test_verify_clean.py

# OPT-IN: instala dependencias en directorio nuevo, indexa y genera de verdad.
python3.12 scripts/verify_clean.py --run
```

No usar `sudo`, `-O`, cambiar drivers, descargar modelos ni desactivar guardas.
El segundo comando puede tardar decenas de minutos: indexa los 87 chunks del
corpus público con los defaults existentes (`batch=1`/`keep_alive=0`). No acelera
cambiando chunking/modelos/configuración. No ejecutar junto con otra operación
que use el mismo Ollama si se desea evitar interferencia de recursos.

## Pasos y criterios observables

1. `git archive` de un commit fijo a un directorio temporal nuevo. Overlay
   **explícito** del arnés actual, ruta relativa/SHA registrados: no se afirma
   que ese overlay sea idéntico al commit base. Se rechazan symlinks que escapen.
2. HOME vacío, variables permitidas explícitamente, configuración uv deshabilitada
   y npm configs vacías independientes. Sin heredar ajustes de Docvernia,
   `PYTHONPATH`, `VIRTUAL_ENV`, proxies o credenciales. PATH/toolchain del host y
   cachés de paquetes son prerrequisitos permitidos, no una sandbox del SO.
3. `uv sync --locked --project backend --python python3.12` y
   `npm --prefix frontend ci --ignore-scripts --no-audit --no-fund`. Nueva `.venv`
   y nuevo `node_modules`; sin actualización de locks ni instalación global.
4. CLI oficial `doctor`, solo metadatos; luego `index`, que sí calcula embeddings.
   Éxito exige 10 archivos, 87 chunks, 0 errores y un índice nuevo, no copiar ACTIVE.
5. API oficial nueva: `/health`, `/status`, lectura documental y **un** `/ask`
   público conocido. Su status/cuerpo acotado se guarda inmediatamente, incluso
   ante error, antes de validación o pasos siguientes. Un único POST del arnés,
   sin reintento hasta acertar; el motor conserva su política existente de hasta
   dos chats por validación (no retry de transporte). Un POST no prueba un chat.
   Se exige `answered` y fuentes existentes/texto/líneas exactos; esto **no prueba
   entailment**, calidad general ni un nuevo resultado de evaluación.
6. Cerrar y esperar ese proceso; iniciar otro. Recuperar mismo documento/ID/texto
   y ejecutar búsqueda vectorial real. No basta que `/health` responda o ACTIVE
   siga igual. Importaciones de Docvernia deben resolver dentro de la copia nueva.
7. Con API ya detenida, cliente SDK oficial MCP por stdio: inicializar, listar
   las 3 tools, listar 10 documentos, recuperar un ID devuelto y comparar texto contra
   el corpus; `search_docs` real con hits/procedencia válidos. No solo catálogo,
   mocks ni certificación de un editor/asistente interactivo.
8. `UV_OFFLINE=true bash scripts/check.sh`: Ruff, pytest, ESLint, Node tests,
   typecheck/build. Verificar inputs archivados/locks byteidénticos, única
   generación, ACTIVE sin cambios tras ask/reinicio/MCP y digests de modelos
   iguales antes/después. Fallos no se convierten en PASS por existir ACTIVE.

Cada proceso creado tiene espera acotada/limpieza propia. No se adjunta a una API
ajena ni se mata Ollama. El preflight de puerto tolera TIME_WAIT, no listeners.
Límites por fase: instalación 900s cada una, doctor 60s, index 5400s,
ask/reinicio/MCP 1800s, checks 900s. El timeout de una operación aislada no es una
promesa de deadline global del producto. Una interrupción puede dejar staging o
activación incierta en el temporal: conservar evidencia/inspeccionar, **no**
reindexar automáticamente ni declarar éxito por inferencia.

## Evidencia y continuidad

El arnés imprime la ubicación temporal **local**, no una ruta personal necesaria
para reproducir. La carpeta se conserva con permisos privados: `report.json`
(checkpoints/estado), `probe.json` si el probe termina, `ask-checkpoint.json`, logs
de instalación/CLI/API/MCP/checks y la copia recién instalada. El índice original
no es destino de ninguna operación; no se borran datos automáticamente. Si hay
interrupción, leer primero el progreso y los artefactos de esa corrida.

Antes de publicar se seleccionan solo campos públicos (commit, overlay/hash,
lock hashes, versiones/digests, pasos/times, respuesta/fuentes del corpus ficticio,
MCP y protecciones). No publicar ambientes, logs íntegros ni rutas absolutas.
La [evidencia pública observada](clean-install-evidence.json) contiene la corrida
completa, respuesta/fuentes, búsqueda tras reinicio, resultados SDK MCP y el intento
previo fallido, conservado sin convertirlo en PASS.

### Resultado observado el 15 de noviembre de 2026

Corrida corregida **19:08:28.098296–19:48:53.282171 UTC**, base `e9329da` y overlay
`scripts/verify_clean.py` SHA256
`870e6171baa5b85168d56f3a9e72b5a21bdb588c43ce7c4f2b7c8eba10c0d412`.
La cancelación de la sesión de supervisión no detuvo el runner: se inspeccionó y
retomó **la misma corrida**, sin lanzar otra ni repetir `/ask`.

| Fase | Resultado | Segundos |
| --- | --- | ---: |
| Instalar backend locked | PASS | 0.165 |
| Instalar frontend locked | PASS | 2.773 |
| Doctor | PASS | 0.666 |
| Indexar | PASS, 10 documentos / 87 chunks / dimensión medida 768 / 0 errores | 2133.720 |
| Ask, reinicio HTTP y MCP | PASS | 158.170 |
| Checks en copia nueva | PASS | 129.460 |

Entornos recién creados, con cachés de paquetes permitidas. Python 3.12.3,
uv 0.13.6, Node 24.11.1/npm 11.6.2, Ollama 0.40.13; digests de ambos modelos sin cambios.
Nueva generación `gen_bd8408c7a17644b695a4c34b1d5fd095`, única en esa copia.

Un único POST `/ask`: HTTP 200, `answered`, «Brisal 0.4 necesita Python 3.12 y
SQLite >= 3.35», `elapsed_ms=89973`; fuente exacta `09-demo-questions.md`,
«Preguntas respondibles», líneas 8–12. Es la tabla de referencia pública, no una
prueba ciega ni una cita inventada de instalación. Tras cerrar el primer proceso,
otro proceso API recuperó el mismo documento íntegro y 4 hits vectoriales; MCP
independiente inicializó, listó 3 tools/10 documentos, leyó el texto original y buscó
4 hits reales. IDs/textos/líneas validados contra los 87 chunks regenerados offline;
ACTIVE se conservó y todos los inputs archivados/locks permanecieron idénticos.

Checks: Ruff 52 archivos, **1165 pytest PASS** en 119.02s, **337 warnings Chroma legacy
config existentes visibles**, ESLint, **70 Node PASS/0 skips**, typecheck y
Vite 8.3.5 build/178 módulos. Los **17 tests unitarios del arnés** y Ruff de sus dos
scripts también pasaron fuera de esa copia; no se presentan como inferencia.

Primer intento: se detuvo durante indexado, antes de `/ask`, para corregir
hallazgos confirmados del arnés (puerto TIME_WAIT y checkpoint ante errores).
Se conservaron reporte `failed`/staging/logs; hubo embeddings parciales, no una
respuesta LLM descartada. No se reutilizó esa copia ni se modificó el overlay de
la corrida activa. No se reconstruyó el índice original: sus ACTIVE y dos
manifests mantienen los hashes previos; eso no afirma una auditoría de cada byte
de todos los archivos operativos de Chroma.

Esta tarea no vuelve a ejecutar el split reservado, no modifica las métricas ni
fallos de [08.4](../evals/final-results.md), no repara el helper de captura opcional
ni certifica UI, GPU, host MCP interactivo, CI remota, seguridad universal o
licencias exhaustivas. La pregunta pública ya conocida no es un holdout.
