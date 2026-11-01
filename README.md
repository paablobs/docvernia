# Docvernia

Asistente local de documentación Markdown, **en construcción**. Estado actual:
esqueletos ejecutables (00.3), sin indexación, consultas RAG ni herramientas MCP.
El TODO está únicamente en [DOCVERNIA_CODEX_PLAN.md](DOCVERNIA_CODEX_PLAN.md);
[PROGRESS.md](PROGRESS.md) registra verificaciones y continuidad.

## Preparar los esqueletos (Ubuntu / WSL 2)

Requisitos: Python 3.12, uv 0.13.6, Node compatible con
`^20.19.0 || ^22.13.0 || >=24.0.0` y npm. Verificado con Python 3.12.3,
Node 24.11.1 y npm 11.6.2. Usar el Python existente; no instalar drivers ni
reinstalar Ollama. Los comandos siguientes se ejecutan desde la raíz del repo:

```bash
UV_PYTHON_DOWNLOADS=never uv sync --locked --project backend --python python3.12
npm --prefix frontend ci
```

La primera instalación descarga paquetes Python/npm, **no pesos de modelos**.
`backend/uv.lock` y `frontend/package-lock.json` están versionados. El backend usa
LlamaIndex core y las integraciones locales explícitas, no el metapaquete con
proveedores OpenAI. Instalar integraciones no equivale a configurar RAG.

## Ejecutar

En terminales separadas:

```bash
uv run --locked --project backend docvernia api
npm --prefix frontend run dev
```

- API: <http://127.0.0.1:8000/openapi.json>, solo esquema OpenAPI vacío. Aún no hay
  endpoints funcionales; `/health`, por ejemplo, responde 404. `/docs` y `/redoc`
  están desactivados para no cargar JavaScript/CSS desde CDNs externos.
- React/Vite: <http://127.0.0.1:5173>, pantalla estática que indica el estado del
  proyecto. No contacta la API ni Ollama. Puerto fijo: falla si está ocupado.
- Detener cada proceso con `Ctrl+C`. Ambos escuchan únicamente en loopback.

```bash
uv run --locked --project backend docvernia --help
uv run --locked --project backend docvernia --version
./scripts/check.sh
# Build y preview local opcional (127.0.0.1:4173)
npm --prefix frontend run build
npm --prefix frontend run preview
```

Los checks ejecutan Ruff, pytest sin conexiones de red, ESLint, typecheck y build.
No requieren Ollama, GPU, claves ni modelos. `scripts/check.sh` también funciona
desde otro directorio. Los servidores no se inician al importar el paquete.

### Contrato de comandos reservado por el plan

Los nombres finales quedan fijados: `doctor`, `index`, `search`, `ask`, `api` y
`mcp`, bajo `uv run --project backend docvernia ...`. **Solo `api` está disponible
actualmente**, además de `--help` y `--version`. Los demás se incorporarán cuando
se ejecuten sus tareas; no hay comandos simulados que declaren éxito.

## Archivos locales y privacidad

Git ignora `.env` (conservando la futura `.env.example`), entornos, dependencias,
builds, `data/`, índices, `models/` y pesos conocidos. Si necesitas ubicar documentos
externos dentro del checkout, usa `external-docs/`, `private-docs/` o `documents/`
(ignorados); preferiblemente mantenlos fuera. No pongas documentos privados en
`examples/docs/`: ese directorio se reservará para ejemplos públicos versionados.
No se puede inferir si un Markdown arbitrario contiene información privada: revisar
siempre `git status` antes de preparar archivos.

Todavía no hay configuración tipada ni `.env.example`; corresponden a 01.1.
Las pruebas de consultas, embeddings reales y MCP quedan para sus etapas.
No se crearon remotos ni se requiere publicar para ejecutar los esqueletos.
