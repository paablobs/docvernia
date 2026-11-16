# Brisal 0.4 — TOML configuration

Configuration of the fictional [Brisal](00-overview.md) project, not of Docvernia.
The only startup argument is `brisal serve --config PATH`.

## Defaults and example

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

The TOML may be empty: these defaults apply. Unknown keys or sections are rejected
with `CONFIG_INVALID`. `server.host` only accepts the literal `127.0.0.1`;
`server.port` must be an integer between 1024 and 65535. `logging.level` accepts
`DEBUG`, `INFO`, `WARNING` and `ERROR`. The database file and the log file cannot
be the same normalized path.

The `storage.database` and `logging.file` paths may be absolute. If they are
relative, they are resolved against the directory containing the TOML. For example,
`/srv/brisal/brisal.toml` with defaults uses `/srv/brisal/var/brisal.sqlite3` even
if the process is invoked from another directory.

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
