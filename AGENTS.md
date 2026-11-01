# Docvernia — Protocolo de trabajo y continuidad

## Fuente de verdad y alcance

- Leer completos `DOCVERNIA_CODEX_PLAN.md` y `PROGRESS.md`, además de estas instrucciones, antes de editar. Inspeccionar `git status` y los diffs, incluidos los cambios preparados; revisar también archivos sin seguimiento.
- `DOCVERNIA_CODEX_PLAN.md` es la única fuente de verdad del TODO. No duplicar su lista de tareas en otros archivos. `PROGRESS.md` conserva el estado para retomar y la evidencia real.
- Ejecutar solamente la próxima tarea pendiente o el ID exacto solicitado. Verificar sus dependencias; si faltan, informar sin implementar etapas adicionales. No completar toda la v1 en una sesión.

## Inicio y ejecución de cada tarea

1. Antes de empezar, registrar en `PROGRESS.md` el ID en curso, la intención, el estado real y la siguiente acción. Guardarlo en disco: el chat no sustituye el registro local.
2. Mantener cada tarea pequeña. Si excede una sesión, añadir subtareas con sufijos estables (por ejemplo `03.2a`) en el plan, conservar el ID original y explicar la división.
3. Actualizar la continuidad antes de cambios largos y al pausar. Si se agota la cuota, puede no ejecutarse un comando final.
4. No borrar, sobrescribir ni revertir trabajo sin confirmar su propósito. Preservar cambios ajenos y no incluirlos en commits propios.
5. Ante una interrupción abrupta, no confiar solo en el último estado escrito: reconciliar archivos, `git status`, diffs y pruebas relevantes antes de retomar. Completar únicamente la tarea interrumpida autorizada.

## Verificación y cierre

1. Marcar `[x]` en el plan solo cuando se cumple el criterio de cierre y se ejecutó su verificación. Ante un bloqueo, mantener `[ ]` y explicar causa y siguiente acción.
2. Al cerrar, actualizar tanto el plan como `PROGRESS.md`: última tarea completada, tarea en curso, próxima tarea, archivos afectados, partes completas e incompletas, decisiones, bloqueos y comandos con resultados y fechas reales.
3. Si una prueba requiere Ollama y no puede ejecutarse, registrar «no ejecutada» y el motivo. No declarar validación exitosa ni inventar métricas. Distinguir comprobaciones ejecutadas de pendientes.
4. Hacer un commit local de los archivos propios de la tarea si Git tiene identidad configurada. Preparar rutas explícitas; no usar `git add .` indiscriminadamente. Si falta identidad, pedir al usuario que la configure, sin inventarla ni modificar configuración global. La falta de commit no invalida el trabajo guardado: dejarla registrada.
5. Para evitar autorreferencias de hashes, `PROGRESS.md` puede identificar el commit que lo contiene por su asunto e indicar cómo consultar el hash mediante `git log -1 --oneline`. Tras un corte, verificar siempre que dicho commit exista realmente.
6. Detenerse al terminar la tarea solicitada e indicar el siguiente ID y cualquier bloqueo. No empezar la siguiente sin autorización.

## Límites del entorno y publicación

- Entorno del usuario: Ubuntu en WSL 2. Ollama ya instalado y modelos `qwen3:4b` y `embeddinggemma` disponibles según el usuario; comprobarlos en la tarea correspondiente, sin asumir pruebas ejecutadas.
- No instalar ni reinstalar Ollama, cambiar drivers ni configuración global: ya están preparados.
- No publicar, hacer push ni crear repositorios remotos durante la implementación. La publicación requiere un pedido explícito del usuario.
- Respetar la arquitectura, privacidad y alcance del plan. No añadir frameworks, servicios o funciones sin justificación registrada.

## Estado de este protocolo

- 2026-11-01, tarea 00.1: protocolo inicial creado. El estado de ejecución y las verificaciones se mantienen en `PROGRESS.md`; las casillas del TODO, solo en el plan.
