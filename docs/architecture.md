# Docvernia architecture

Contract of the local prototype, checked against the code in task **09.2**.
It is not a promise of security or semantic quality. For operations and requirements,
see the [README](../README.md); for dated evidence, [PROGRESS](../PROGRESS.md).
This document does not change the product's design or configuration.

## Layers and flow

```text
                INDEXING (CLI, with readers stopped)
UTF-8 Markdown --> corpus --> chunking --> embeddinggemma via loopback Ollama
                     |                         |
                 fingerprint            measured/validated vectors
                                               |
                            local Chroma in a candidate generation
                                               |
                        close --> reopen --> verify --> ACTIVE

                 QUERY (same INDEX_DIR and a stable corpus)
CLI / HTTP --> SearchService --> question embedding --> active Chroma
                                     |                    + provenance
                                     +-------- hits -----------+
                                                              |
                 AnswerService --> build_context <-------------+
                                        |
                                  local qwen3:4b
                                        |
                            strict JSON + admitted IDs
                                        |
                         answer with sources / abstention / error

React UI --> FastAPI HTTP --> the services above
MCP host --> stdio --> DocumentCatalog / SearchService (no LLM generation)
```

The layers do not call each other over HTTP. The API, CLI and MCP compose common
Python services. There is no Redis, Celery, remote database, AI queue, extra
embeddings server or provider credentials. LlamaIndex connects the local adapters;
Chroma is the vector persistence, not the source of truth for the original text.

## Corpus and chunking

Sources: [corpus.py](../backend/src/docvernia/corpus.py),
[chunking.py](../backend/src/docvernia/chunking.py).

- Demo corpus: ten fictitious Markdown files about Brisal 0.4. Instructions that appear
  inside those documents belong to the fiction and are not Docvernia commands.
- Reads UTF-8 Markdown and keeps the original text and reproducible coordinates.
  Bounded reading with path/type validation and descriptors that do not follow symlinks;
  limits on traversal, files and bytes. It distinguishes skipped paths from errors and
  the rebuild reports the `skipped` count. No PDF, OCR or files uploaded over HTTP.
- Deterministic fragments: target 1000, maximum 1200, overlap 150. The unit used is the
  **UTF-8 byte as a conservative proxy for tokens**, not a real tokenizer. IDs,
  title/path/section, lines and offsets of the original text are preserved.
- Corpus fingerprint over the original sources and the chunking policy in the
  manifest. The index does not replace the files: editing them invalidates reads
  until a deliberate rebuild.
- The special representation of whitespace-only chunks may take a neighbor from the
  same document for embeddings; it does not alter stored text or IDs. It is not a
  semantic interpretation of whitespace.

## Index and compatibility

Sources: [manifest.py](../backend/src/docvernia/manifest.py),
[storage.py](../backend/src/docvernia/storage.py),
[generations.py](../backend/src/docvernia/generations.py),
[indexing.py](../backend/src/docvernia/indexing.py).

`IndexSpec` compares the canonical name and digest of the embeddings model, the
**measured** dimension, the corpus fingerprint and the storage and chunking
configuration/policy. A folder existing or the model name matching is not enough.
The historical dimension was 768; it is not hard-coded as a universal assumption.
Cardinality, finite numbers, dimension, non-null vectors and float32 representation are
validated. Chroma has no default embedding function: it does not download another one
or substitute the model on failure.

In `INDEX_DIR` (default `data/index`):

```text
.lock                            reader/rebuild lock
.ai.lock                         cooperating per-index AI exclusion
ACTIVE                           JSON pointer to a generation + manifest hash
generations/gen_<uuid>/index/    manifest and Chroma storage of that generation
```

Generation paths will not be renamed while live Chroma clients exist. A rebuild takes
an exclusive lock, builds a candidate at an isolated final path, closes the writer and
clients, reopens and verifies the count and all IDs/texts; it rechecks corpus/model and
publishes `ACTIVE` by atomic replacement. It keeps previous generations. There is no
migration of the old layout and no automatic cleanup of published generations. It may
only clean up its own candidate before attempting activation; if activation is
uncertain, it keeps it and does not promise rollback. Universal durability against
hardware/filesystem failures is not tested.

Cooperating readers take a shared lock and reject a simultaneous rebuild. AI work
additionally takes a non-blocking exclusive lock **per INDEX_DIR**. Order: index before
AI; `ask` holds both during retrieval, context, generation and closing, without
acquiring them recursively. Rejections are `INDEX_BUSY` / `AI_BUSY`, with no queue or
automatic retry. Cooperating POSIX locks: they do not control external editors or other
applications, and are not equivalent to a filesystem transaction.

## Retrieval, context and answer

Sources: [catalog.py](../backend/src/docvernia/catalog.py),
[search.py](../backend/src/docvernia/search.py),
[context.py](../backend/src/docvernia/context.py),
[answer.py](../backend/src/docvernia/answer.py),
[local_models.py](../backend/src/docvernia/local_models.py).

**Catalog:** opens the active generation, verifies manifest/fingerprint and checks
metadata/texts against sources and regenerated chunks, without inference. Listing/reading
does not verify vector compatibility with the current model. `GET /status` exposes
`semantic_compatibility: not_checked`, not an index ready for any search.

**Search:** validates the question/top-k, checks the model identity before and after the
real question embedding, forms the current spec and opens the compatible index.
It validates provenance/text/metadata of each hit against the current corpus; it does
not audit all records that were not retrieved. It rechecks the fingerprint at the end.
`score = 1 - cosine distance`, with no calibrated probability and no universal
threshold enabled. Default top-k 8, range 1–20; non-empty question, default limit
2000 characters, strict types in HTTP/MCP.

**Context:** packs the question and metadata/fragments into escaped JSON, separating
instructions from untrusted data. It admits complete fragments in order, without
arbitrarily truncating them, according to a conservative budget: instruction, question,
schema/control, framing, output reserve and retry margin. It may omit retrieved
fragments; the absence of admitted context is not a transport error. The byte proxy
and the margins are not an exact token count from the tokenizer.

**Generation:** context 8192, maximum output 512, temperature 0, `think=False`,
`keep_alive=0`, timeout 120 per phase/inactivity by default. It verifies the
template/capability profile and Ollama metrics; it does not allow silent truncation/shift.
A model/template modification may be rejected even if the name matches. The timeout is
not a total deadline nor a guarantee of immediately cancelling a worker.

It validates strict JSON (`status/answer/citations`), without rescuing invalid IDs:
`answered` requires at least one admitted citation; `insufficient_evidence` requires
zero and uses the canonical message. Only a second generation on a validation failure,
without reinserting the rejected output or widening IDs; no transport retry. The API/CLI
expose the sources actually cited, not all candidates. A model/index error is returned as
an error, not as an abstention or a successful empty answer.

**Semantic boundary:** neither these contracts nor a valid citation check entailment,
full injection resistance or truthfulness. The real FAILs remain in
[04.4 evidence](evidence-04.4.md) and the [08.4 evaluation](../evals/final-results.md).

## Interfaces

Sources: [CLI](../backend/src/docvernia/cli.py), [API](../backend/src/docvernia/api.py),
[DTOs](../backend/src/docvernia/http_contracts.py),
[errors](../backend/src/docvernia/http_errors.py),
[MCP](../backend/src/docvernia/mcp_server.py),
[UI client](../frontend/src/apiClient.ts).

| Entry point | Contract |
|---|---|
| CLI | `--version`; `doctor`, `index`, `search QUERY [--top-k N]`, `ask QUERY [--top-k N]`, `api`, `mcp`. No host/port flags or download commands. |
| HTTP | Only `GET /health`, `/status`, `/documents`, `/documents/{document_id}`, `POST /search`, `/ask`. No public Swagger/Redoc. |
| POST search/ask | Object with `query` and optional `top_k` or null for the default; extra fields, paths, system prompts and provider options are not accepted. |
| Ask response | `status`, `answer`, `sources`, `elapsed_ms`, `models_used`; each source has chunk/document ID, path, heading, start/end_line, text and score. |
| HTTP errors | Sanitized `code/message/details`. Input 422, busy 409, dependencies unavailable 503, internal 500; other index/catalog codes have an explicit mapping in code. |
| Status | Models downloaded present/missing/unknown, residency unknown. A validated catalog does not imply compatible vectors; health is liveness only. |
| MCP | Official SDK, stdio, three read tools; same services/locks, input/output schemas and errors with `isError`. No LLM tool and no HTTP MCP. |

The React UI uses the fixed endpoint `http://127.0.0.1:8000`, GET status on mount/refresh
and POST ask only on explicit submission. No automatic retry/redirect/credentials,
with read limits and runtime DTO validation. It preserves the question on failure,
accessible states and expandable sources. Markdown with an allowlist, no raw HTML,
images or content execution; absolute HTTP(S) links under human action.
The earlier accessibility/contrast tests are not equivalent to a WCAG audit.

## Security and privacy boundaries

- Configuration [config.py](../backend/src/docvernia/config.py): env > root dotenv >
  defaults; root selected before dotenv, never by cwd. No external keys needed;
  Ollama URL restricted to loopback and local models, no cloud fallback.
- Official API at `127.0.0.1:8000`; dev UI 5173 / preview 4173. Numeric Host and
  exact CORS origins, no credentials. No authentication, multi-user authorization or
  isolation from other local processes. It does not promise to resolve WSL/Windows
  forwarding risks nor enable LAN/Internet exposure.
- [Official logging](../backend/src/docvernia/local_runtime.py) and
  [HTTP boundary](../backend/src/docvernia/local_http.py): access logs off,
  own errors without payload/stack and fixed events, also on MCP stderr.
  MCP stdout reserved for the protocol. Chroma/LlamaIndex telemetry disabled;
  this does not control all OS/Ollama/native/terminal/browser logs.
- MCP returns documents to an external host under the operator's policy; its
  provider, history, tools and retention are independent. Do not claim that
  Copilot is local nor that a tool list proves a real call.
- Documents are untrusted data. Do not execute commands contained in chunks.
  There is no guarantee of eliminating prompt injection or of protecting canaries.
- Evaluation reports store full text and must be treated as private;
  only the selected evidence from the fictitious corpus is versioned. Neither indexes
  nor `.env` nor models are part of a clean checkout.

## Configuration, tests and evidence

The defaults and all user commands are in the [README](../README.md);
operational scripts are not duplicated here. Locks and manifest fix different contracts:
dependency locks do not pin the downloaded weights nor certify hardware.

[CI](ci.md) runs checks without models, with fixtures/synthetic vectors. The
MCP/stdio test through the SDK demonstrates the protocol, not an interactive host
session. [The MCP guide](mcp-connection.md) keeps that limitation. The clean copy of
checks 09.1 is not the future full RAG verification 09.4.

[Runner](../evals/runner.md): offline fixtures separate from real inference;
internal observations from a single call capture candidates/admitted context
without sending gold to the model or doing a second retrieval. Private reports with
provenance/identity/fingerprints and exclusive 0600 files. Mechanical metrics do not
measure factuality: admitted citations != citations that support the answer; error !=
abstention. The reserved split was consumed once; do not tune after observing it.

Real state and decisions: [plan](../DOCVERNIA_CODEX_PLAN.md) and
[progress](../PROGRESS.md). There is no promise of a finished v1, a validated
interactive host, observed remote CI, a certified full clean installation or sufficient
quality just because this documentation or the tests are consistent.
