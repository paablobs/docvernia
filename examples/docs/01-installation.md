# Brisal 0.4 — instalación ficticia

Este procedimiento describe el contrato inventado de [Brisal](00-overview.md).
El código y el ejecutable no se distribuyen con Docvernia; no hay nada que
instalar para leer o indexar estos Markdown.

## Entorno supuesto

Brisal 0.4 requiere Python 3.12 y SQLite 3.35 o posterior. Se asume Ubuntu 24.04
o Ubuntu bajo WSL 2, un checkout ficticio `brisal/` con `pyproject.toml` y espacio
local escribible. No requiere Node, Ollama, GPU ni claves de proveedores.

Desde ese supuesto checkout, la instalación de desarrollo sería:

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
brisal --version
# brisal 0.4
```

No se ofrece URL de descarga: Brisal es una ficción documental. Estos comandos
no deben ejecutarse en el checkout de Docvernia.

## Primer arranque descrito

Crear `brisal.toml` con el [ejemplo de configuración](02-configuration.md) y usar:

```bash
brisal serve --config ./brisal.toml
# listening at http://127.0.0.1:7310
```

En este contrato, `--config` es obligatorio y el TOML debe existir. Las rutas
relativas de datos/logs se resuelven respecto del directorio del TOML, no del cwd.
Al arrancar, Brisal crea los directorios padre del archivo SQLite y del log si no
existen. Un directorio no escribible impide iniciar; no cambia de ruta en silencio.

La comprobación de disponibilidad ficticia es `GET /health`:

```json
{"status": "ok", "version": "0.4"}
```

Detener con Ctrl+C cierra la conexión SQLite. Para copiar datos hay que parar el
proceso primero: ver [operación](07-operations.md). Un puerto ocupado se trata
como `BIND_FAILED`, según [errores](05-errors.md).
