# Demo de Docvernia — guion de 60–90 segundos

Demo de **documentación ficticia pública**, no de un cliente: los diez Markdown
[de Brisal](../examples/docs/00-overview.md) ya están incluidos en el repositorio.
Brisal no es un programa que haya que instalar. Las preguntas elegidas son
públicas/conocidas; esto no es una evaluación ciega ni reemplaza
[los resultados y fallos de 08.4](../evals/final-results.md).

## Evidencia obtenida, sin montaje de resultados

[Registro real de esta demo](demo/evidence.json), 2026-11-15
18:11:31–18:12:42 UTC, sobre código base `e355e1d`:

| Paso ejecutado una vez | Resultado observado |
| --- | --- |
| `POST /ask`: ¿Qué Python y SQLite necesita Brisal 0.4? | HTTP200, `answered`: «Brisal 0.4 necesita Python 3.12 y SQLite >= 3.35». 35.431s de pared; `elapsed_ms=33900` del backend. |
| Fuente realmente citada | `09-demo-questions.md`, sección «Preguntas respondibles», líneas 8–12. Texto e IDs exactos en el registro. No se sustituye por otra fuente más vistosa. |
| `POST /ask`: ¿Cuánto cuesta el plan empresarial de Brisal? | HTTP200, `insufficient_evidence`, «No encontré información suficiente en la documentación indexada», sin fuentes. 32.990s de pared. |
| SDK MCP oficial por stdio | `list_tools`: las tres herramientas; `list_documents`: diez documentos; `get_document` con el ID devuelto de `01-installation.md`, texto igual al Markdown original. |

Ollama0.40.13, `qwen3:4b` y `embeddinggemma:latest` existentes; digests y puntero
ACTIVE antes/después en el registro. No hubo descargas, cambio de parámetros,
reindexado, fixtures, nuevas preguntas reservadas ni ajuste para mejorar esta
salida. Es una **demo puntual**, no prueba de calidad general. Los dos tiempos
incluyen comunicación real; el tiempo HTTP de pared no es igual a `elapsed_ms`.

### Capturas de UI: no disponibles en este entorno

Se construyó la UI real y el preview respondió GET200. Chromium existente conectó
por CDP y evaluó `1+1`, pero `Page.navigate` expiró antes de cargar la página.
No se ejecutó `/ask` desde el navegador en esos intentos. **No se incluyen
capturas inventadas, de fixtures ni de una UI reconstruida**. Las consultas de
la tabla se ejecutaron después desde un cliente HTTP contra la API real, no
desde la UI. Tampoco hay un vídeo grabado ni un host asistente interactivo
certificado: el guion de abajo es material preparado para presentar/grabar.

La limpieza del arnés temporal se corrigió solo en `/tmp` tras detectar una
espera indefinida por procesos terminados mediante señal; no se cambió el helper
versionado ni el producto. Los procesos de API/preview/Chromium propios quedaron
cerrados. Si más adelante se obtiene una captura, añadir procedencia/fecha y
estado real, sin presentarla retroactivamente como evidencia de esta ejecución.

## Preparación fuera de cámara

Seguir [instalación, configuración e índice](../README.md) y
[la conexión MCP](mcp-connection.md). Usar el corpus ficticio incluido y el índice
ya compatible; no reconstruirlo solo para grabar. No abrir datos privados.
Comprobar puertos libres; ejecutar desde la raíz del checkout:

```bash
# Terminal API; dejar abierto durante las dos consultas.
uv run --locked --offline --project backend python -m docvernia api
```

Si la UI puede abrirse en el navegador del presentador, usar **el producto real**:

```bash
npm --prefix frontend run build
npm --prefix frontend run preview -- --host 127.0.0.1 --port 4173
```

Abrir `http://127.0.0.1:4173/` (no `localhost` como sustituto de Origin). En caso
contrario, presentar la terminal/API, como en la evidencia obtenida. No hacer un
mock de la UI para suplir una captura fallida. No mostrar terminales con secretos,
variables privadas ni configuraciones personales del host.

## Guion propuesto: 90 segundos, sin prometer latencia

| Tiempo objetivo | Acción / voz |
| --- | --- |
| 00–05 | «Docvernia consulta documentación local. Estos diez archivos son inventados; no salen de un cliente». Mostrar el corpus o el nombre del proyecto, no configuración privada. |
| 05–42 | Enviar la consulta respaldada. «Recupera fragmentos y genera con Ollama local». Mantener visible la espera real. Cuando termine, mostrar respuesta y fuente: Python3.12 / SQLite>=3.35, líneas8–12. Si hay UI operativa, expandir la fuente; con terminal, mostrar el objeto `sources` tal cual. |
| 42–77 | Preguntar el precio empresarial. «El corpus no documenta precios». Mostrar la abstención real, sin inventar una tarifa ni reemplazar una respuesta incorrecta. |
| 77–85 | Mostrar `list_documents` / `get_document` desde MCP: «Otro host puede leer el mismo corpus mediante herramientas; MCP no es RAG ni genera esta respuesta». Para esta demo se usó el SDK stdio, no un asistente certificado. |
| 85–90 | «Una cita válida no garantiza verdad. Hay fallos conocidos y condiciones de modelos separadas de MIT». Mostrar enlaces a evaluación y licencias. |

Los dos POST observados sumaron **68.421s de pared**, más arranque/MCP/narración.
La duración depende del equipo/carga/modelo: si excede90s, usar un recorte de
espera **rotulado explícitamente**, o presentar una reproducción del registro
marcada **«ejecución registrada, no en vivo»**. No acelerar silenciosamente ni
prometer que cualquier equipo acabará en90s. No hay garantía de repetir las
mismas respuestas. Ante fallo/error/alucinación, mostrarlo y detener, no volver a
preguntar hasta obtener un resultado bonito ni cambiar el corpus/prompt.

## Consultas de la presentación (operación real, opt-in)

Con API ya arrancada, cada comando siguiente realiza inferencia real una vez.
No es necesario repetirlos para leer/verificar el registro incluido:

```bash
curl --noproxy '*' --fail-with-body --silent --show-error \
  http://127.0.0.1:8000/ask -H 'Content-Type: application/json' \
  --data '{"query":"¿Qué Python y SQLite necesita Brisal 0.4?"}'

curl --noproxy '*' --fail-with-body --silent --show-error \
  http://127.0.0.1:8000/ask -H 'Content-Type: application/json' \
  --data '{"query":"¿Cuánto cuesta el plan empresarial de Brisal?"}'
```

El precio no está en todo el corpus; una abstención puntual no borra la abstención
negativa2/3 ni las afirmaciones falsas de la evaluación final. La cita de esta
demo procede de una tabla de respuestas de ejemplo; no es un benchmark neutral.
La instalación ficticia recuperada vía MCP ofrece otra lectura documental,
pero no se hace pasar por la fuente elegida por el modelo.

## Herramientas MCP, cliente SDK real sin asistente externo

Este ejemplo reproduce el mismo transporte y llamadas observados, sin LLM,
HTTP recursivo ni necesidad de abrir un editor/host con credenciales. Usa el ID
devuelto por el servidor; no construye uno a mano. Requiere el índice compatible:

```bash
uv run --locked --offline --project backend python - <<'PY'
import asyncio
import json
import os
import sys
from pathlib import Path
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

async def main():
    root = Path.cwd().resolve()
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "docvernia", "mcp"], cwd=str(root),
        env={**os.environ, "DOCVERNIA_ROOT": str(root)},
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as client:
            await client.initialize()
            listed = await client.call_tool("list_documents", {})
            if listed.is_error:
                raise RuntimeError("list_documents failed")
            print(json.dumps(listed.structured_content, ensure_ascii=False))
            doc = next(d for d in listed.structured_content["documents"]
                       if d["path"] == "01-installation.md")
            fetched = await client.call_tool("get_document", {"document_id": doc["id"]})
            if fetched.is_error:
                raise RuntimeError("get_document failed")
            print(json.dumps(fetched.structured_content, ensure_ascii=False))

asyncio.run(main())
PY
```

Para un host interactivo seguir la [guía MCP](mcp-connection.md): puede transmitir
contenido al proveedor de ese host. No se afirma haber probado esa integración
humana en esta tarea. Detener con Ctrl+C los procesos iniciados para presentar;
no detener ni reconfigurar un Ollama ajeno.

## Licencia y límites de publicación

[MIT](../LICENSE) para el código/documentación propios;
[atribuciones, textos y términos separados](../THIRD_PARTY_NOTICES.md) para
terceros/modelos. **No se distribuyen pesos.** EmbeddingGemma está sujeto a Gemma
Terms of Use y su política, incluyendo condiciones para servicios alojados;
MIT no elimina esas obligaciones. API/UI siguen siendo solo loopback, sin auth,
no un servicio listo para Internet. Esta demo no verifica instalación limpia09.4,
CI remota, GPU ni seguridad universal.
