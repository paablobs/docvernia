# Brisal 0.4 — HTTP API contract

Fictional API, not implemented by Docvernia. Default base URL:
`http://127.0.0.1:7310`. Requests and responses use UTF-8 JSON. No authentication,
cookies or CORS support is defined: this contract is for local CLI clients only.

## Routes

| Method | Path | Success | Purpose |
| --- | --- | --- | --- |
| GET | `/health` | 200 | `{"status":"ok","version":"0.4"}` |
| POST | `/v1/notices` | 201 | Create an open notice |
| GET | `/v1/notices` | 200 | List notices with pagination |
| GET | `/v1/notices/{id}` | 200 | Read one notice |
| POST | `/v1/notices/{id}/close` | 200 | Close a notice, idempotently |

`id` is a positive, increasing integer allocated by SQLite, not an array offset.
Unsupported method on an existing route returns 405 `METHOD_NOT_ALLOWED`.
Unknown route or nonexistent notice returns 404 `NOT_FOUND`.

## Create a notice

POST requires `Content-Type: application/json` and a JSON object with `title`
(required) and `body` (optional, default empty string). Unknown fields are rejected.
Clients cannot set id, state or created_at. Title is trimmed before validation:
1–120 Unicode characters; body accepts 0–4000 Unicode characters without trimming.
Neither field accepts null. See [limits](06-limits.md) for byte and count quotas.

```bash
curl -i http://127.0.0.1:7310/v1/notices \
  -H 'Content-Type: application/json' \
  -d '{"title":"Check irrigation","body":"Synthetic example"}'
```

Illustrative 201 response (ID and timestamp are examples, not fixed values):

```json
{
  "id": 18,
  "title": "Check irrigation",
  "body": "Synthetic example",
  "state": "open",
  "created_at": "2026-01-15T09:35:00Z"
}
```

The response has `Location: /v1/notices/18`. Repeating POST creates another notice;
there is no deduplication or idempotency key. Timestamps are UTC RFC 3339 strings.

## List and read

GET `/v1/notices` supports `page_size` (default 10, integer 1–50), `after`
(default 0, nonnegative integer) and optional `state` (`open` or `closed`).
Results are ordered by increasing ID, filtered to `id > after`. Invalid or
unknown query parameters return 422 `VALIDATION_ERROR`.

```json
{"items": [{"id": 18, "title": "Check irrigation", "body": "Synthetic example", "state": "open", "created_at": "2026-01-15T09:35:00Z"}], "next_after": 18}
```

`next_after` is the last returned ID, or null if items is empty. It is **not** a
promise that another page exists; stop on an empty page. GET `/v1/notices/18`
returns a single notice with the same fields, without an items wrapper.

## Close

POST `/v1/notices/18/close` takes an empty body and returns the notice with
`state: "closed"`. Closing an already closed notice returns 200 unchanged,
including its original created_at. This operation cannot reopen or delete data.
For failure payloads and actions see [errors](05-errors.md).
