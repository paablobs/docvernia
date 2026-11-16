# Brisal 0.4 — preguntas demo y cobertura

Guía manual del corpus ficticio de [Brisal](00-overview.md). Las respuestas de
referencia siguientes son para comprobar la documentación, no resultados de un
RAG ejecutado. Docvernia todavía no implementa consultas en esta etapa.
No es el dataset JSONL ni la división desarrollo/evaluación de una etapa futura.

## Preguntas respondibles

| Pregunta / question | Respuesta de referencia | Fuentes |
| --- | --- | --- |
| ¿Qué Python y SQLite necesita Brisal 0.4? | Python 3.12 y SQLite >= 3.35; no necesita Ollama. | [Instalación](01-installation.md) |
| If BRISAL_PORT=7311 and TOML says 7310, which port wins? | 7311: environment overrides TOML, then defaults. | [Configuración](02-configuration.md) |
| ¿Dónde queda la base con defaults y TOML en /srv/brisal/brisal.toml? | /srv/brisal/var/brisal.sqlite3, independientemente del cwd. | [Configuración](02-configuration.md) |
| How do I close notice 18, and can I repeat the request? | POST /v1/notices/18/close; empty body; 200 and idempotent. | [HTTP API](03-http-api.md) |
| ¿Cerrar avisos permite superar los 500 almacenados? | No; abiertos y cerrados cuentan. Crear el 501 produce 409 CAPACITY_REACHED. | [Límites](06-limits.md), [errores](05-errors.md) |
| What does next_after mean when a page is not empty? | Last returned ID, not proof of another page; stop on empty items. | [HTTP API](03-http-api.md), [client](08-python-client.md) |
| ¿Dónde se aplica la cuota, en SQL o en el servicio? | El servicio comprueba cuota e inserción en una transacción; el schema no aplica longitudes ni cuota. | [Arquitectura](04-architecture.md) |
| ¿Cómo copiar sin sobrescribir la base original? | Parar, copiar DB y TOML; restaurar en directorio nuevo y ajustar storage.database. | [Operación](07-operations.md) |

## Preguntas deliberadamente sin respuesta documental

- ¿Cuánto cuesta el plan empresarial de Brisal?
- What exact SAML configuration should I deploy?
- ¿Cuántas peticiones por segundo garantiza Brisal en producción?
- What Kubernetes chart and values install Brisal in a cluster?

Respuesta esperada: **no hay evidencia suficiente en este corpus**. No inventar
precios, YAML, garantías ni parámetros de identidad. [Alcance](06-limits.md)
explicita la ausencia; ese listado no constituye documentación de esas funciones.
La ausencia debe comprobarse en todo el corpus, no solo en este archivo.

## Ejemplos, no evidencias de ejecución

Los IDs 17 y 18, timestamps y request_id son valores sintéticos. Las peticiones
curl/Python ilustran el contrato; no se han ejecutado contra un servicio Brisal.
Ningún secreto, binario, captura de un cliente ni documento privado es necesario
para publicar estos archivos como corpus de ejemplo.
