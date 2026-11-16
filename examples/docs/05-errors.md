# Brisal 0.4 — errors and actions

Fictional contract. Every HTTP failure uses this JSON structure, with a readable
message and a request_id to correlate with the log, never a traceback:

```json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "The requested notice does not exist.",
    "request_id": "demo-req-001"
  }
}
```

`demo-req-001` is a made-up identifier, not a credential. Messages may change
wording; clients must use the code, not compare texts.

## HTTP failures

| HTTP | Code | Cause | Action |
| --- | --- | --- | --- |
| 400 | `INVALID_JSON` | Body is not valid UTF-8 JSON | Encode UTF-8 and fix JSON syntax |
| 404 | `NOT_FOUND` | Unknown path or missing notice | Check path and notice ID |
| 405 | `METHOD_NOT_ALLOWED` | Wrong method for an existing route | Use the API route table |
| 409 | `CAPACITY_REACHED` | Creating would exceed 500 stored notices | Use another empty local database; closing does not free capacity |
| 413 | `PAYLOAD_TOO_LARGE` | Body exceeds 16384 bytes | Reduce the body before retrying |
| 415 | `UNSUPPORTED_MEDIA_TYPE` | Create lacks application/json | Set Content-Type correctly |
| 422 | `VALIDATION_ERROR` | Invalid fields or query parameters | Fix the value; see limits |
| 503 | `STORAGE_UNAVAILABLE` | SQLite write/read failed | Check disk space, permissions and logs |

When multiple problems coexist, body-size checking precedes JSON parsing and
field validation. Other error-precedence cases are unspecified. Do not infer
a complete precedence ordering from this table.

## Startup failures

These errors are written to stderr and end with exit code 2; there is no HTTP
response because the server never started:

- `CONFIG_INVALID`: missing/invalid TOML, unknown keys, invalid port or level.
  Review [configuration](02-configuration.md) and environment overrides.
- `BIND_FAILED`: the port is already in use. Stop the other process or choose
  `BRISAL_PORT=7311`; no other port is tried automatically.
- `STORAGE_UNAVAILABLE`: data/log path not writable or disk full.
  Fix permissions/space; do not delete the SQLite file to hide the failure.
- `SCHEMA_UNSUPPORTED`: user_version other than 1. Recover a compatible copy;
  this contract does not document schema migration.

Do not automatically retry a creation POST after an ambiguous network failure:
the write may have been committed. Inspect the list before repeating.
The close operation is idempotent per the [HTTP API](03-http-api.md).
