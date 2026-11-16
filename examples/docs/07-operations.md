# Brisal 0.4 — operations and manual backups

Example procedure for the [fictional Brisal](00-overview.md). Do not run these
instructions on real Docvernia data. The paths are synthetic and contain
no credentials.

## Consistent backup

1. Stop Brisal with Ctrl+C and wait for the process to exit.
2. Confirm that no process uses that instance's SQLite file.
3. Copy `storage.database` and the TOML to a new backup directory.
4. Restart Brisal with the same `--config` if you want to keep operating.

Example from the TOML's directory using the defaults and a new destination:

```bash
# Only after stopping the fictional service.
mkdir backup-demo
cp -- var/brisal.sqlite3 backup-demo/brisal.sqlite3
cp -- brisal.toml backup-demo/brisal.toml
```

The copy does not include logs; they are not needed to restore notices. Do not copy a
database in use: this procedure does not implement hot backup. Since
journal_mode=DELETE and a clean shutdown are used, no WAL files are expected for this copy.

## Restore without overwriting the original

Create a new empty directory, copy the database and config there, and set
`storage.database = "brisal.sqlite3"` in that copied TOML. Relative paths resolve
from the copied TOML, not from the old working directory. Stop the old service
or choose a different port before starting the restored instance.

```toml
[server]
port = 7311

[storage]
database = "brisal.sqlite3"
```

Remove BRISAL_PORT from the process environment if the restored TOML port must
win. The default log path remains `var/brisal.log` under the restored TOML folder.
Check GET `/health`, then list notices to inspect restored content. Health alone
does not prove that the expected database was copied.

## Local diagnostics

For an HTTP failure, look for the request_id in `logging.file`. Logs include
method/path/status, not full payloads. For startup failures, read stderr and
the [error table](05-errors.md). Do not enable public exposure in order to debug.
There is no automatic backup schedule, scheduled retention or defined failover.
