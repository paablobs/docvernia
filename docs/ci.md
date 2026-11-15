# Checks automáticos — 09.1

El workflow [checks.yml](../.github/workflows/checks.yml) ejecuta un job en
`ubuntu-24.04` con cada `push`, `pull_request` o ejecución manual
`workflow_dispatch`. No publica, despliega ni genera índices. No hay filtros por
rutas: cambios en corpus, configuración y tests también ejecutan los checks.

## Contrato local y de CI

Se reutiliza [scripts/check.sh](../scripts/check.sh), sin duplicar sus checks:

1. `ruff check backend` y `ruff format --check backend`.
2. `pytest backend/tests`: fixtures, Chroma temporal con vectores sintéticos y
   transportes simulados; conexiones externas bloqueadas en las pruebas. Incluye
   la integración MCP por stdio, no un servidor Ollama.
3. ESLint y tests Node del frontend.
4. `npm run build`: primero `npm run typecheck` (TypeScript sin emisión) y después
   el build de Vite. No necesita un backend ejecutándose.

Versiones: Python `3.12` leído de `backend/.python-version` (el patch concreto
puede variar), uv `0.13.6` y Node `24.11.1`. Los paquetes se instalan desde
`backend/uv.lock` y `frontend/package-lock.json`; no se actualizan los locks.
Con esos runtimes ya disponibles, desde la raíz del proyecto:

```bash
UV_PYTHON_DOWNLOADS=never uv sync --locked --project backend --python python3.12
npm --prefix frontend ci --ignore-scripts --no-audit --no-fund
UV_OFFLINE=true ./scripts/check.sh
```

La instalación necesita Internet para dependencias no cacheadas. El flag offline
solo se aplica a uv durante los checks, **no** convierte el runner completo en un
sandbox sin red. No se ejecutan scripts de ciclo de vida de npm al instalar;
`npm run build` sí ejecuta explícitamente el build del proyecto. No se instalan
paquetes globales en el entorno del desarrollador.

## Seguridad y límites

- Acciones fijadas a SHA completo (tag de referencia en comentarios); al
  actualizarlas, comprobar procedencia e inputs, no sustituir por `@main`.
- Solo `contents: read`, sin secretos configurados ni claves de proveedores.
  GitHub suministra su token efímero de lectura para el checkout del repositorio
  privado/setup; `persist-credentials: false` evita dejarlo disponible para los
  comandos de checks. No hace falta crear un PAT.
- No usa `pull_request_target`, `workflow_run`, runners propios, cachés de
  dependencias de Actions, servicios, submódulos ni subida de artifacts.
- Timeout de20minutos; una corrida nueva del mismo ref cancela la anterior.
- No instala/ejecuta Ollama, drivers, modelos, evaluaciones reales ni smokes con
  GPU. No lee `.env` o índices privados de una máquina de desarrollo en el
  checkout limpio de CI. Fixtures no equivalen a validar calidad semántica RAG.
- No incluye los tests opcionales de navegador que necesitan Chromium, ni afirma
  compatibilidad de todos los parches de Python/Node o sistemas operativos.

## Evidencia y estado

Los comandos anteriores y validaciones locales se registran en
[PROGRESS.md](../PROGRESS.md). Una ejecución local correcta **no** demuestra que
GitHub haya ejecutado el workflow. Al cerrar09.1 la CI remota sigue **NO
OBSERVADA**: no se hizo push ni se ejecutó `workflow_dispatch`. La tarea09.2 de
README/arquitectura y la09.4 de instalación RAG limpia no forman parte de09.1.

Referencias oficiales consultadas para los pins e inputs de las acciones:
[checkout](https://github.com/actions/checkout),
[setup-python](https://github.com/actions/setup-python),
[setup-node](https://github.com/actions/setup-node) y
[setup-uv](https://github.com/astral-sh/setup-uv).
