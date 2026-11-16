# Brisal 0.4 — demo questions and coverage

Manual guide to the fictional [Brisal](00-overview.md) corpus. The reference
answers below are for checking the documentation, not results of an executed
RAG. They are not the JSONL dataset nor the development/evaluation split of
the evaluation.

## Answerable questions

| Question | Reference answer | Sources |
| --- | --- | --- |
| What Python and SQLite does Brisal 0.4 need? | Python 3.12 and SQLite >= 3.35; it does not need Ollama. | [Installation](01-installation.md) |
| If BRISAL_PORT=7311 and TOML says 7310, which port wins? | 7311: environment overrides TOML, then defaults. | [Configuration](02-configuration.md) |
| Where does the database end up with defaults and a TOML at /srv/brisal/brisal.toml? | /srv/brisal/var/brisal.sqlite3, regardless of the cwd. | [Configuration](02-configuration.md) |
| How do I close notice 18, and can I repeat the request? | POST /v1/notices/18/close; empty body; 200 and idempotent. | [HTTP API](03-http-api.md) |
| Does closing notices let me exceed the 500 stored? | No; open and closed both count. Creating the 501st yields 409 CAPACITY_REACHED. | [Limits](06-limits.md), [errors](05-errors.md) |
| What does next_after mean when a page is not empty? | Last returned ID, not proof of another page; stop on empty items. | [HTTP API](03-http-api.md), [client](08-python-client.md) |
| Where is the quota enforced, in SQL or in the service? | The service checks quota and insertion in one transaction; the schema enforces neither lengths nor quota. | [Architecture](04-architecture.md) |
| How do I copy without overwriting the original database? | Stop, copy the DB and TOML; restore in a new directory and adjust storage.database. | [Operations](07-operations.md) |

## Questions deliberately without documentary answer

- How much does the Brisal enterprise plan cost?
- What exact SAML configuration should I deploy?
- How many requests per second does Brisal guarantee in production?
- What Kubernetes chart and values install Brisal in a cluster?

Expected answer: **there is not enough evidence in this corpus**. Do not invent
prices, YAML, guarantees or identity parameters. [Scope](06-limits.md)
states the absence explicitly; that list does not constitute documentation of those features.
Absence must be checked across the whole corpus, not just this file.

## Examples, not execution evidence

IDs 17 and 18, timestamps and request_id are synthetic values. The
curl/Python requests illustrate the contract; they were not run against a Brisal service.
No secret, binary, client screenshot or private document is needed
to publish these files as an example corpus.
