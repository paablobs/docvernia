# Brisal 0.4 — local architecture

This is the architecture of the fictional [Brisal](00-overview.md) project.
It does not describe Docvernia's RAG architecture.

## Components and flow

```text
CLI client (curl / Python)
          |
          v
HTTP router on 127.0.0.1:7310
          |
          v
Notice service: validation and fixed quotas
          |
          v
SQLite repository -> var/brisal.sqlite3
```

A single process serves requests and a single SQLite connection serializes
writes. There are no workers, broker, vector store, LLM or provider calls.
Configuration is loaded and validated before the port is opened; an error prevents
the whole startup, without accepting requests partially.

## Persistence model

The `notices` table has five columns:

```sql
CREATE TABLE notices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    body TEXT NOT NULL DEFAULT '',
    state TEXT NOT NULL CHECK (state IN ('open', 'closed')),
    created_at TEXT NOT NULL
);
```

The service, not the SQL schema, enforces character lengths and the 500-notice
quota. Count checking and insertion are performed in one transaction. A failed
write rolls back; the process must not report 201 before the transaction commits.
Closed notices remain stored and still count toward the quota.

Brisal 0.4 uses SQLite journal_mode=DELETE, not WAL. Clean shutdown closes the
connection; [backup](07-operations.md) requires stopping the service first.
Schema version is stored as `PRAGMA user_version = 1`. Startup refuses another
schema version with `SCHEMA_UNSUPPORTED`; no migration procedure is specified.

## Consistency

Reading a notice after its creation returned 201 lets you see it on the same
instance. Pagination by ID offers no snapshot between requests: new notices may
appear when continuing a list. Closing does not alter `id` or
`created_at`. There is no replication or synchronization between instances.

Logs store request_id, method, path and HTTP status. They do not store bodies or
full headers. Notices are persisted as plain text; see
[limits and scope](06-limits.md) before using sensitive data.
