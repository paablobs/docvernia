# Brisal 0.4 — fictional project guide

Brisal is a local registry of maintenance notices for the imaginary Clear Cloud
greenhouse. This whole corpus is synthetic, public and free of secrets, personal
data and customer documentation. Names and IDs are made up.

**Brisal is not implemented in this repository.** Its commands, routes and
responses describe a stable fictional contract for practicing documentation
retrieval. They are not installation instructions nor Docvernia endpoints.
Do not run the examples expecting to find a real Brisal package.

## Version contract

- Contract version: **0.4**; all documents describe that version.
- One local HTTP process at `http://127.0.0.1:7310`, without authentication.
- One SQLite file per instance; it uses no external services or AI models.
- A notice has `id`, `title`, `body`, `state` and `created_at`.
- The possible states are `open` and `closed`. Closing is idempotent;
  there is no reopening or deletion in 0.4.

## Reading map

1. [Installation](01-installation.md): fictional environment and startup.
2. [Configuration](02-configuration.md): TOML and precedence.
3. [HTTP API](03-http-api.md): routes and payloads.
4. [Architecture](04-architecture.md): flow and persistence.
5. [Errors](05-errors.md): codes and actions.
6. [Limits](06-limits.md): units and quotas.
7. [Operations](07-operations.md): local backup and restore.
8. [Python client](08-python-client.md): example using only the standard library.
9. [Demo questions](09-demo-questions.md): checkable answers and abstention.

## Example notice

```json
{
  "id": 17,
  "title": "Check the blue bed sensor",
  "body": "Synthetic test reading; it does not correspond to a real device.",
  "state": "open",
  "created_at": "2026-01-15T09:30:00Z"
}
```

This fictional documentation is a retrieval fixture, not a working product or
an assertion about Docvernia's current capabilities. All examples are local.
