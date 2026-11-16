# Brisal 0.4 — fictional installation

This procedure describes the invented contract of [Brisal](00-overview.md).
The code and the executable are not distributed with Docvernia; there is nothing
to install in order to read or index these Markdown files.

## Assumed environment

Brisal 0.4 requires Python 3.12 and SQLite 3.35 or later. It assumes Ubuntu 24.04
or Ubuntu under WSL 2, a fictional `brisal/` checkout with `pyproject.toml` and
writable local space. It does not require Node, Ollama, a GPU or provider keys.

From that assumed checkout, the development installation would be:

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
brisal --version
# brisal 0.4
```

No download URL is offered: Brisal is a documentary fiction. These commands
must not be run in the Docvernia checkout.

## Described first startup

Create `brisal.toml` with the [configuration example](02-configuration.md) and use:

```bash
brisal serve --config ./brisal.toml
# listening at http://127.0.0.1:7310
```

In this contract, `--config` is mandatory and the TOML must exist. Relative
data/log paths are resolved against the TOML's directory, not the cwd.
On startup, Brisal creates the parent directories of the SQLite file and of the log
if they do not exist. A non-writable directory prevents startup; it does not change
path silently.

The fictional availability check is `GET /health`:

```json
{"status": "ok", "version": "0.4"}
```

Stopping with Ctrl+C closes the SQLite connection. To copy data you must stop the
process first: see [operations](07-operations.md). A busy port is treated
as `BIND_FAILED`, per [errors](05-errors.md).
