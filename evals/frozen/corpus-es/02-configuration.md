# Brisal 0.4 — configuración TOML

Configuración del proyecto ficticio [Brisal](00-overview.md), no de Docvernia.
El único argumento de arranque es `brisal serve --config RUTA`.

## Defaults y ejemplo

```toml
[server]
host = "127.0.0.1"
port = 7310

[storage]
database = "var/brisal.sqlite3"

[logging]
level = "INFO"
file = "var/brisal.log"
```

El TOML puede estar vacío: se aplican estos defaults. Se rechazan claves o
secciones desconocidas con `CONFIG_INVALID`. `server.host` solo admite el literal
`127.0.0.1`; `server.port` debe ser un entero entre 1024 y 65535. `logging.level`
admite `DEBUG`, `INFO`, `WARNING` y `ERROR`. El archivo database y el archivo log
no pueden ser la misma ruta normalizada.

Las rutas `storage.database` y `logging.file` pueden ser absolutas. Si son
relativas, se resuelven respecto del directorio que contiene el TOML. Por ejemplo,
`/srv/brisal/brisal.toml` con defaults usa `/srv/brisal/var/brisal.sqlite3` aunque
el proceso se invoque desde otro directorio.

## Environment override

Only two environment variables are supported:

| Variable | Overrides | Validation |
| --- | --- | --- |
| `BRISAL_PORT` | `server.port` | Integer, 1024–65535 |
| `BRISAL_LOG_LEVEL` | `logging.level` | DEBUG, INFO, WARNING or ERROR |

Precedence is **environment > TOML > defaults**. An invalid environment override
fails startup; it does not fall back to the TOML value. Other environment variables
do not configure Brisal. There is no dotenv loader, cloud endpoint or API key.

```bash
BRISAL_PORT=7311 BRISAL_LOG_LEVEL=WARNING brisal serve --config ./brisal.toml
```

The override changes only the port and log level, not the database location.
Client examples use the default port 7310; adapt their base URL after overriding.
The quotas in [limits](06-limits.md) are fixed in 0.4, not TOML settings.
