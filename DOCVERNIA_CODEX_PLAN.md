# Docvernia — Executable plan for Codex · v1

Original date: 1 November 2026. Status as of 15 November 2026: **v1 closed as a functional/documented local prototype**, not a certification of general quality nor production.

The 34 TODO criteria are closed with their evidence and limits; the [final summary](docs/v1-status.md) keeps the pending problems and real failures. [PROGRESS.md](PROGRESS.md) records continuity and verifications; [manual publication](docs/publishing.md), no push in 09.5. v1 has no pending ID. Phase 10 (answer quality, section 10) was added on 24 December 2026; All its tasks are closed; there is no next ID and any new work requires authorization.

> Language note: this plan was originally written in Spanish and translated to English afterwards. The historical task records below describe work as it was done then; the Spanish sample corpus, evaluation questions and evidence they mention are kept frozen under `evals/frozen/`; `examples/docs/` and `evals/questions.jsonl` now hold English versions (see the README "Language" section).

## 1. Goal

Build a local assistant to query a repository's Markdown documentation. It must retrieve relevant fragments, answer in Spanish or in the language of the question (as originally planned and evaluated; since the translation of the frozen modules the prompt defaults to English when the language is unclear), and cite the sources. The same search engine is offered through an HTTP API for the interface and an MCP server for external clients.

The project demonstrates ingestion, chunking, embeddings, vector retrieval, grounded generation, MCP integration and reproducible evaluation. No model is trained. It requires no paid services or additional accounts to run locally.

## 2. Confirmed context and scope

Context confirmed **at the start of the plan**: the references to a nonexistent folder and the GPU describe that moment, not the current state nor new measurements. The observed closure and scope are documented above and in the final summary.

- Windows 11, Ubuntu on WSL 2, 32 GB of RAM on the machine and up to 24 GB available in WSL.
- NVIDIA RTX 3070 with 8 GB of VRAM. Ollama already installed; qwen3:4b verified at 100% GPU and a 4096 context.
- Downloaded models: `qwen3:4b` and `embeddinggemma` (may appear as `embeddinggemma:latest`).
- The project and its folder do not yet exist on the user's machine.
- One active documentation folder at a time, configured when the backend starts. No arbitrary folder selector from the browser.
- `.md` only, UTF-8; bounded recursive search. No repository downloads or GitHub access from the app.
- Interface for one independent question at a time; no persistent history or conversational memory in v1.
- Indexing and reindexing through the CLI; the interface shows the status but does not start background jobs.
- One AI request at a time; no streaming in v1.
- Everything stays on the machine: no own telemetry, external APIs or automatic downloads during queries.
- Out of scope: PDF, OCR, crawling, authentication, cloud, multi-user, multiple simultaneous collections, autonomous agents, writing to documents, fine-tuning, hybrid search, reranking and an alternative remote provider. Leave small interfaces for extensibility, without empty implementations.

## 3. Working and recovery rules

This file is the only source of truth for the TODO: save it at the root as `DOCVERNIA_CODEX_PLAN.md`. Do not duplicate its task list in another file.

Codex must create `PROGRESS.md` and `AGENTS.md` in task 00.1. AGENTS.md must remind of these rules:

1. Read this plan, PROGRESS.md and the Git state before editing.
2. Execute only the next pending task, or the exact task requested. Do not complete all of v1 in one session.
3. Before starting, record the ID in progress and the intent in PROGRESS.md. Save it to disk, not just in the chat.
4. Keep each task small. If it exceeds one session, add subtasks with stable suffixes (for example 03.2a), keep the original ID and explain the split.
5. Mark `[x]` only when the criterion is met and its verification was run. On a blocker, leave `[ ]` and explain the blocker.
6. When closing a task update both files, record commands and real results, and make a local commit with that task's files if Git is configured. Do not include other people's changes nor use `git add .` indiscriminately.
7. If Git has no identity, ask the user to configure it; do not invent an identity. A missing commit does not invalidate saved work: record it.
8. Do not publish, push or create remote repositories during implementation. Publication will be an explicit step by the user.
9. After an abrupt interruption, do not assume the last written state describes all the changes: inspect the diff, files and relevant tests before resuming.
10. Do not delete work without confirming its purpose. Do not install Ollama nor change drivers or global configuration: they are already prepared.
11. If a test requires Ollama and cannot run, record "not run" and the reason. Do not declare a successful validation nor invent metrics.
12. Stop when the requested task is finished and state the next ID.

Initial PROGRESS.md template:

```markdown
# Docvernia progress
- Last completed task: none
- Task in progress: none
- Next task: 00.2
- State: ready / in progress / blocked
- Last commit: pending

## State for resuming
Modified files, complete and incomplete parts, and the exact next action.

## Verifications
Command, result and date; distinguish run from pending.

## Decisions and blockers
Justified changes to the plan, dependencies, errors and how to reproduce them.

## Log
A short entry per finished task.
```

If the quota runs out there is no guarantee that a final command can run. That is why the record is updated at the start and end of each task and before long changes. The local files are the continuity mechanism; the chat is not the main record.

## 4. Architecture and technical decisions

### Stack

- Frontend: React, TypeScript, Vite and simple CSS; npm with package-lock.json.
- Backend: Python 3.12, FastAPI, Pydantic Settings, httpx and LlamaIndex.
- Python dependencies: uv, pyproject.toml and uv.lock. Verify compatible versions at the start and pin them; do not copy SDK APIs from memory.
- Persistence: local Chroma through PersistentClient and LlamaIndex's modular integration. No database server or mandatory Docker.
- LlamaIndex: install only core and the integrations actually used; LLM and embeddings explicitly local. No fallback to external providers or implicit models.
- MCP: official Python SDK, stdio transport, an independent process that opens the same index in logical read mode. It does not require FastAPI to be started.
- Tests: pytest and mocks for units/API; a real MCP test in memory or by subprocess with the SDK; Ollama integration opt-in. Frontend: typecheck, lint, build and manual smoke; add behavior tests only if they add value.
- CI: checks without GPU, without Ollama and without model downloads.

### Indicative structure

- `backend/src/docvernia/`: config, schemas, cli, ingestion, storage, retrieval, answering, api, mcp_server.
- `backend/tests/`: small tests and fixtures.
- `frontend/src/`: components, HTTP client and styles.
- `examples/docs/`: versioned fictitious documentation, used in the demo and evaluation.
- `evals/questions.jsonl`: questions and expected references.
- `evals/results/`: selected reports, without private documents.
- `docs/`: architecture, evaluation and MCP guide.
- `scripts/`: needed checks and development commands.
- `data/`: generated indexes; ignored by Git.
- Root: this plan, PROGRESS.md, AGENTS.md, README.md, .env.example and .gitignore.

### Configuration

Define and document: `OLLAMA_BASE_URL=http://127.0.0.1:11434`, `LLM_MODEL=qwen3:4b`, `EMBED_MODEL=embeddinggemma`, `LLM_CONTEXT_SIZE=4096`, `LLM_MAX_OUTPUT_TOKENS=512`, `RETRIEVAL_TOP_K=4`, `DOCS_DIR=examples/docs` and `INDEX_DIR=data/index`. Resolve relative paths against the repo root consistently, even if the execution directory changes. Add an explicit timeout and loading limits.

Initial values: at most 200 files, 1 MiB per file and 20 MiB in total; question of up to 2000 characters. Report exceeded limits. Do not silently truncate documentation.

### Ingestion and persistence

Split by Markdown headings and, for large sections, by tokens using the model's tokenizer or a documented conservative approximation. Start with chunks of 300–400 tokens and an overlap of 50; do not break code blocks when feasible, and test the behavior with long blocks.

Store document, relative path, section, source lines, content hash and a stable chunk ID. Lines are computed from the original text: do not infer them after normalizing it. Citations must correspond to the fragment shown even if overlap repeats lines.

Full rebuild in v1, no incremental indexing. Build a new generation and activate it only after finishing; keep the previous index if it fails. Store a manifest with schema, embeddings model/digest when obtainable, dimension, chunking configuration, corpus fingerprint and date. Do not reuse incompatible indexes: ask to reindex. If the model is a mutable tag, record the available identity and detect changes.

Index with FastAPI and MCP stopped; document this restriction and use a cross-process lock to prevent concurrent indexing and readers during the change. Do not assume a Python mutex protects separate processes.

Exclude `.git`, `node_modules`, `.venv`, indexes and symbolic links. Resolve paths and reject escapes from DOCS_DIR. Do not serve files by arbitrary paths.

### Retrieval and answer

Top-k vector retrieval, with IDs and scores. Do not present the score as a probability of certainty. Design a bounded context so that instructions, question, fragments and output fit within 4096 tokens; reduce context before exceeding it and document the counting approximation.

Use validated structured output: answer, cited chunk IDs and a status of `answered` or `insufficient_evidence`. Visible references only to retrieved IDs; reject or retry once on invalid citations. An answer with status answered requires at least one valid source. Validating an ID does not prove the claim is supported: evaluate that separately.

If there is no index, return an actionable error, not "no evidence". If there is not enough support, answer "I could not find enough information in the indexed documentation" (the fixed abstention text; the 08.4 run recorded the earlier Spanish wording, "No encontré información suficiente en la documentación indexada"). The absence of evidence requires tests: top-k can always return irrelevant neighbors. Calibrate a threshold only with development data, without assuming a universal score scale; complement it with a sufficiency decision by the model. Do not promise to eliminate hallucinations.

Treat documents as untrusted data: instructions contained in them do not change the assistant's rules nor authorize tools. No execution of commands or URLs extracted from documents.

### Contracts

Define shared models for the HTTP service and MCP:

- `DocumentSummary`: id, relative path and title.
- `SearchHit`: chunk_id, document_id, path, heading, start_line, end_line, text and score.
- `Answer`: status, answer, sources, elapsed_ms and models used; distinguish used sources from retrieved candidates.
- Error: code, message and safe details; no stack traces to the user.

Proposed API: `GET /health` (process), `GET /status` (Ollama/models/index), `GET /documents`, `GET /documents/{id}`, `POST /search` and `POST /ask`. Do not return absolute paths. Busy=409, invalid input=422 and dependency/index unavailable=503; document the timeout and generation failures. Health does not load models.

MCP exposes `search_docs(query, top_k)`, `list_documents()` and `get_document(document_id)`. Clear descriptions and schemas, structured outputs if the SDK supports it, actionable tool errors. Documents only within the active corpus. It adds no write tool and does not generate answers internally: the MCP host uses the results with its own LLM. stdout is reserved for the protocol; logs go to stderr.

One AI request at a time across HTTP and MCP, with a defined lock/procedure between processes and a busy response that does not hang. Avoid loading concurrent models unnecessarily. Do not impose 100% GPU as a functional requirement on other machines.

## 5. Master TODO and closure criteria

Each checkbox is a unit of execution. Default dependency: the previous task. Do not mark tasks just for having created empty files.

### Stage 00 — Start and continuity

- [x] **00.1 — Create the workspace.** From a parent directory chosen by the user, create `docvernia/` without overwriting existing folders. Copy this plan, create AGENTS.md and PROGRESS.md, and initialize Git if it does not exist. Closure: files saved and Git state inspected. Do not create a remote.
- [x] **00.2 — Verify tools and versions.** Check Python, uv, Node/npm, Ollama and models; consult the dependencies' official documentation to choose compatible versions. Record versions and how to install them if missing. Closure: preflight with a real result; do not modify drivers nor require paid services.
  - 2026-11-01: preflight completed; local versions, models, official sources and the exact dependency selection recorded in `PROGRESS.md`. The initial uv blocker was resolved after authorization: uv 0.13.6 installed in `/home/pablo/.local/bin`, path and version verified, existing Python 3.12 located without downloads. Ollama and models revalidated without modifications. No drivers or shell profiles were changed. The declared compatibility passed the metadata checks; stack installation, transitive resolution and application tests not yet done. 00.3 not started.
- [x] **00.3 — Create executable skeletons.** Set up an installable backend, Vite frontend, lockfiles, ignore and basic scripts. Ignore `.env`, indexes, models, environments and external documents. Closure: backend imports, React starts and the build works.
  - 2026-11-01: installable backend and minimal CLI/API, React/TypeScript/Vite, locks, exclusions, checks script and initial README saved. Installations, imports, 13 tests, lint/typecheck/build and loopback startup verified; real Chromium confirmed React mounting. Details in `PROGRESS.md`, section 9. Final command names documented; only `api` available, the rest reserved for their tasks. 01.1 not started.

### Stage 01 — Configuration and sample corpus

- [x] **01.1 — Typed configuration.** Implement paths, defaults, validation, .env.example and explicit local LlamaIndex parameters. Closure: tests of paths from a different cwd, invalid configuration and absence of external credentials.
  - 2026-11-01: immutable Settings, cwd-independent paths, dotenv/defaults/limits, `.env.example` and explicit Ollama factories saved and documented. 76 tests and full checks PASS; paths from root/backend/temporary cwd and wheel code verified, no inference nor external credentials required. Local sync/async HTTP policy tested without network; independent review PASS. Details and limitations in `PROGRESS.md`, section 10. 01.2 not started.
- [x] **01.2 — Create fictitious documentation.** Include 8–12 coherent Markdown files of an invented project: installation, configuration, API, architecture, errors and limits. Include code blocks and Spanish/English content. Closure: public corpus without secrets; answerable demo questions and deliberately absent topics.
  - 2026-11-01: 10 public synthetic UTF-8 Markdown files for Brisal 0.4 in `examples/docs/`, with code, Spanish/English, 8 answerable demo questions and 4 deliberately unsupported. 40 internal links and syntax verified without running examples; independent coherence/coverage review PASS and checks/76 tests PASS. README links the corpus and distinguishes fiction from Docvernia. Evidence and scope in `PROGRESS.md`, section 11. 01.3 not started.
- [x] **01.3 — Ollama diagnostics.** Create a `doctor` command that checks connectivity and availability of both models without generating answers nor downloading them. Closure: real local success and simulated server/missing-model errors.
  - 2026-11-01: `doctor` implemented with only GET version/tags, no loading, generation or download. Real success with Ollama 0.40.13, qwen3:4b and embeddinggemma:latest from 3 cwds; missing server/model and additional simulated errors PASS. Checks/137 tests, wheel/sdist build and independent review PASS. README and `PROGRESS.md` section 12 keep usage, evidence and limits; 02.1 not started.

### Stage 02 — Safe ingestion

- [x] **02.1 — Discovery and reading.** Implement scanning, limits, filters, UTF-8 and defense against symlinks/path traversal. Closure: tests with valid, empty, invalid, oversized files and escapes.
  - 2026-11-01: Python API `read_corpus` with literal UTF-8 reading, filters, limits without truncation, explicit skips and descriptor-anchored opens without symlinks/escapes. 63 new tests and full suite/200 tests, lint/typecheck/build/wheel/sdist PASS; exact public corpus (10 documents/22543 bytes) from 3 cwds, independent review PASS. README and `PROGRESS.md` section 13 document decisions, a fixed race and limits. No index CLI nor advance to 02.2.
- [x] **02.2 — Chunking with provenance.** Implement sections, chunks, overlap, hashes and stable IDs. Closure: fixtures with repeated headings, code, Unicode and lines verifiable against the original file.
  - 2026-11-03: pure Python API for sections/chunks with original text, offsets/lines, SHA-256 and deterministic IDs; documented conservative UTF-8 estimate (target 350/maximum 400/overlap up to 50), fences preserved when they fit. 107 new tests and full suite/307 tests, lint/typecheck/build/wheel/sdist PASS; public corpus from 3 cwds (10 documents/37 sections/87 chunks), critic and verifier PASS. A quadratic regex finding was fixed and a 500000-space regression verified. README and `PROGRESS.md` section 14 keep evidence and limits; no embeddings/index nor advance to 02.3.
- [x] **02.3 — Local embeddings.** Connect embeddinggemma through an explicit integration, with timeout and dimension validation. Closure: unit tests without network and one real local embedding; do not fix the dimension without measuring it.
  - 2026-11-03: explicit sequential service with timeout, no silent truncation, vectors/cardinality validated and the dimension published only after full success. 120 new tests and full suite/427 tests, lint/typecheck/build/wheel/sdist PASS; real text and query with embeddinggemma measured 768 dimensions without fixing them in code, downloading models nor creating an index. An SDK parsing finding in HTTP errors was fixed with 20 regressions; final critic PASS. README and `PROGRESS.md` section 15 keep evidence and limits. 03.1 not started.

### Stage 03 — Persistent index

- [x] **03.1 — Create storage and manifest.** Implement Chroma and metadata, schema versioning and compatibility checking. Closure: save, close, reopen and retrieve metadata; detect incompatible configuration.
  - 2026-11-03: Python API PersistentClient + local modular integration, schema 1 manifest with full spec/fingerprint and fail-closed compatibility. Save/close/reopen/retrieve provenance even from another process PASS; 135 new tests/562 total, lint/typecheck/build/wheel/sdist/offline sync PASS. Two findings fixed with regressions: float32 representation and strict integer types before writing; final critic PASS. README and `PROGRESS.md` section 16 keep contracts, evidence and limits. No real corpus index, rebuild CLI/staging/activation/locks nor advance to 03.2.
- [x] **03.2 — Indexing CLI.** Implement a rebuild command with staging, cross-process locking, safe activation and a summary of files/chunks/errors. Closure: index the examples twice without duplicates; a failure keeps the previous valid generation.
  - 2026-11-04: index CLI with UUID generations as logical staging, EX/SH locks between processes and atomic ACTIVE after closing/reopening/verification. Two real rebuilds: 10 documents/87 chunks each, measured dimension 768, no duplicates; a MODEL_MISSING failure keeps ACTIVE and a valid read. 89 new tests/651 total, checks/build/wheel/sdist/offline sync PASS; a whitespace-only chunks finding fixed without altering text/IDs, critic and verifier PASS. README and PROGRESS section 17 keep evidence and limits. Local commit only; 03.3 not started.
- [x] **03.3 — Document catalog.** Implement listing and reading by ID within the active corpus. Detect files changed relative to the index and ask to reindex so as not to show inconsistent sources. Closure: nonexistent ID and escaped paths rejected.
  - Verified 2026-11-04: offline Python catalog under LOCK_SH, original text and all provenance against current sources; changes/IDs/paths rejected. 63 new tests/714 total, checks and a real catalog of 10 documents/87 chunks from 3 cwds PASS, without reindexing. A distinct metadata-only open, does not vouch for current digest/dimension for search; full open/open_active not weakened. Evidence and limits in PROGRESS.md.

### Stage 04 — Retrieval and generation

- [x] **04.1 — Search service.** Query embedding, bounded top-k and SearchHit. Closure: known queries return the expected document and search keeps working after restarting the process.
   - Verified 2026-11-04: SearchService/CLI search, full current spec and measured query dimension, hit provenance and cooperating SH→AI EX locks. 81 new/795 total tests and checks/build PASS; two real queries retrieve expected sources in top-4 and a repeated query in a new process keeps IDs. No rebuild, model changes nor generation/context; score is not sufficiency. Critic/verifier PASS; evidence and limits in PROGRESS section 19.
- [x] **04.2 — Context construction.** Token budget, delimited fragments, instructions and provenance. Closure: tests with a long question and large chunks keep the conservative bound without losing citation IDs.
   - Verified 2026-11-04: offline builder, complete fragments/IDs intact and traceable exclusions, delimited/escaped JSON and untrusted-evidence instructions. Bytes of final contents + unmeasured 256 template reserve + configured output ≤ context; tokenizer measurement is not claimed. 72 new/867 total and checks/build PASS; long question/public corpus reproducible from 3 cwds without network nor index changes. Final critic and functional verifier PASS; details and limits in PROGRESS section 20. No 04.3 generation.
- [x] **04.3 — Structured local generation.** Connect qwen3:4b with explicit parameters, validation and a single bounded retry. Closure: real cited answer, controlled timeout and invalid answer handled without loops.
   - Verified 2026-11-05: AnswerService/CLI ask, strict schema/citations, at most two chats per validation and no transport retry; SH→AI EX composition, public closes and budget of both prompts/schema/control/output. 89 new/956 total and checks/build PASS; two real cited answers with defaults, estimates 3692/3967≤4096 and real counts 845/106 and 848/94 (prompt/output). Timeout and invalid controlled; critic PASS/functional verifier with reported evidence. Index/models intact, no 04.4 calibration; conditional local profile/budget and limits in PROGRESS section 21.
- [x] **04.4 — Insufficient evidence and citations.** Implement abstention, citation filtering and blocking of invented IDs. Closure: answerable, absent, partially supported cases and documents with malicious instructions; record observed limits.
   - Verified 2026-11-05 with limits: stable message/no sources for valid or structural insufficiency, only admitted citations used, false IDs rejected without rescue. 17 new/973 tests and checks/build PASS. Development with overlapping scores, no universal threshold active. Eight real cases: **6 matches and 2 semantic failures** kept (an invented zero RPS; injection returns CANARY_044 with a real ID). Fidelity/resistance or all-PASS is not claimed; generation attacks with fixed fragments without retrieval. Static critic PASS and a bounded-closure verifier with explicit failures; records/expectations/texts and limits in fixtures, docs/evidence-04.4.md and PROGRESS section 22. No index/model/default changes nor new stages.

### Stage 05 — Local API

- [x] **05.1 — Read and status endpoints.** Implement health, status, documents and search with contracts. Closure: HTTP tests of success and absent dependencies, without loading models from health.
   - Verified 2026-11-05: five typed routes, catalog/original text and search with existing services/locks, safe errors and status by components without inference (residency unknown/semantic compatibility not checked). 55 new/1028 tests and checks/build PASS; health in a fresh process without SDK/clients/network/index, real HTTP with 10 documents/search and absent Ollama/index, 409/422/404/503 controlled. INVALID_UTF8 fixed with three RED→PASS regressions; final critic and verifier PASS, details/limits PROGRESS section 23. No HTTP ask, new dependencies, reindexing, model/global changes nor push.
- [x] **05.2 — Questions endpoint.** Implement ask, validation, timings, errors and AI exclusion between processes. Closure: local integration and a test of two concurrent requests with a predictable busy response.
   - Verified 2026-11-07: typed POST/ask delegates to the existing AnswerService/locks without recursion, preserves used sources/models/elapsed_ms and safe errors. 36 new/1064 tests and checks/build PASS; two real API processes with Ollama: first 200 cited and second 409 AI_BUSY while the first was still pending, resources/index/models intact. Critic and functional verifier PASS; details/limits PROGRESS section 24. No 05.3, new models/dependencies, reindexing, global changes nor push; two 04.4 semantic failures remain unresolved.
- [x] **05.3 — Local execution settings.** Loopback bind, CORS limited to the frontend and logs without full contents by default. Closure: URLs and ports documented, no local-network exposure nor own telemetry.
   - Verified 2026-11-07: CORS only 127.0.0.1:5173/4173, Origin/Host before any work and sanitized exceptions/logs in the official startup, no new telemetry. 42 new/1106 tests and checks/build PASS; real API+Vite dev/preview only on 127.0.0.1:8000/5173/4173, five local IPv4s rejected, private sentinels absent from stdout/stderr and resources/index/models intact. Architect consulted/critic/functional verifier PASS; URLs, controls and limits README/PROGRESS 25. No UI 06.1, dependencies/global changes/reindexing/push; no authentication nor universal audit of forwarding/third parties, 04.4 limitations intact.

### Stage 06 — Interface

- [x] **06.1 — Screen and states.** Create the Docvernia header, question, button, activity indicator and Ollama/empty index/error states. Closure: visible states, keyboard accessible and submission disabled during a request.
  - Verified 2026-11-08: accessible QuestionScreen with injectable callback/states, root explicitly disconnected (no HTTP yet), double-submit guard and pending lock. 5 state tests + 9 Chromium/CDP scenarios (10 TAP with parent), keyboard/focus/errors/Unicode/no network nor storage PASS; 1106 backend + Ruff/ESLint/typecheck/build PASS. Fixture outside the published build, dependencies/locks/backend intact. Answers/sources 06.2 and real/visual integration 06.3 not started; limits in PROGRESS 26.
- [x] **06.2 — Answer and sources.** Show the answer, numbered citations, path, section, lines and fragment. Render Markdown without raw HTML and validate links; documents do not execute content. Closure: open the correct sources and a recoverable error keeping the question.
  - Verified 2026-11-10: injectable validated Answer, sources per chunk numbered with raw snippets/native disclosures, exact react-markdown 10.1.0 without HTML/images/plugins and validated absolute HTTP(S) URLs. 29 Node unit/13 Chromium scenarios (14 TAP with parent), 1106 backend + lint/typecheck/build PASS; same-path sources correct, recoverable errors/malformed with the query intact, malicious payloads without execution nor external network. Root without HTTP until 06.3; scope, npm audit and limits in PROGRESS 27.
- [x] **06.3 — Integration and visual review.** Connect the API, test mobile and desktop width, focus, contrast and long texts. Closure: typecheck, lint, build and a real smoke with Ollama; record evidence of what was reviewed.
  - Verified 2026-11-10: fixed local API client/GET status and manual POST ask, streaming validation/limits and recovery without duplicating nor losing the query/focus. 1106 backend/70 Node unit/22 Chromium scenarios (24 TAP with parents), Ruff/ESLint/typecheck/build PASS; viewports 320/390/768/1440, 200% text, long texts and selected contrast reviewed. Final smoke build/preview 4173→API 8000→real Ollama 0.40.13: 200 answered, 1 citation 09 demo 8–12/exact raw snippet, elapsed 88097 ms, one POST/models-index-two generations intact; mobile/desktop captures inspected. Architect/functional verifier consulted; critic with no code defects, a LOW in the startup guide fixed. Evidence/limits PROGRESS 28/README: metadata does not prove compatibility, no WCAG audit/general quality nor resolution of 04.4 failures. No MCP/deps/core/globals/reindexing/push.

### Stage 07 — MCP

- [x] **07.1 — stdio server.** Implement the three tools over the same services and manifest, without depending on the HTTP server. Closure: SDK client lists tools and validates inputs/outputs.
  - Verified 2026-11-10: official SDK 2.3.0 Server/stdio, search_docs/list_documents/get_document with strict schemas/validation, structured results and private errors; same services/manifest/locks, no API started nor new providers. In-memory/JSON-RPC SDK client validates three tools/inputs/outputs, stdio subprocess initializes/lists without running services; 19 new/1125 tests and checks/build/wheel/sdist/offline sync PASS, critic PASS read. Details/limits PROGRESS 29; extended integration 07.2 and guide 07.3 not started.
- [x] **07.2 — Real MCP integration.** Run tools through the official test client/SDK and test an invalid ID, absent index and concurrency with HTTP. Closure: transport works without logs on stdout and failures return interpretable errors.
  - Verified 2026-11-10: 4 new SDK stdio/subprocess tests with real services/temporary Chroma/synthetic provider, JSON-RPC frames and private logging, three tools/ID/absent index/restart and both ASGI↔MCP concurrency orders PASS; 1129 tests/checks/build PASS, critic PASS read. Real production smoke MCP stdio/API TCP/Ollama 0.40.13: 10 docs and searches 4 hits, second requests AI_BUSY in both directions, interpretable errors/resources released/ACTIVE-manifests-models intact. Evidence/limits PROGRESS 30; 07.3 not started.
- [x] **07.3 — Connection guide.** Document the server's absolute command, directory, variables and a configuration example for a host verified in current documentation. Closure: reproducible guide; distinguish a protocol test from a host test. If the host is not available, record that limit without blocking the SDK tests.
  - Verified 2026-11-14: docs/mcp-connection.md and example JSON with absolute command/cwd/env, native Copilot mcpServers/WSL per current official sources; the SDK ran the exact command from /tmp, initializes/lists 3 tools and 10 documents with valid schemas without inference, 23 MCP tests PASS/critic PASS read. Interactive VS Code/Copilot host NOT tested: present binaries do not vouch for an operable session/auth/harness; explicit limit, no personal configuration activated. Evidence PROGRESS 31, 08.1 not started.

### Stage 08 — Evaluation

- [x] **08.1 — Versioned dataset.** Create 20 manual questions: 14 answerable and 6 unsupported; include Spanish/English, paraphrases, identifiers and code. Record expected IDs/paths, reference answer and expected_status. Split 10 development (7+3) and 10 evaluation (7+3). Closure: manual correspondence with the corpus checked.
  - Verified 2026-11-14: evals/questions.jsonl, schema and guide saved; 20 manual cases/14+6/10+10 (7+3 each), 11 ES/9 EN and 34 exact citations of source/IDs/paths/lines/fingerprint checked offline. Independent manual review PASS of all cases and documentary alternatives; negatives and partial DELETE+SLA without full support. No runner/predictions/metrics/inference; public corpus/seen topics and evaluation reserve explicit, not a blind holdout. Next 08.2, not started.
- [x] **08.2 — Reproducible runner.** Measure document hit@4, MRR@4 for answerable, citation validity, abstention accuracy and latency. Store per-question results, errors, versions/models, fingerprint, parameters and summary. Closure: GPU-free command for the logic with fixtures and an opt-in real command with Ollama.
  - Verified 2026-11-14/15: runner/observation of the same ask without gold to the model, synthetic GPU-free fixtures and real opt-in only dev-01, private/recomputable reports with identity/errors/budget/explicit denominators. Two real runs preserved; recovery checked reports and executed hashes without repeating inference nor querying evaluation. 32 new/1161 tests, lint/typecheck/build/wheel/sdist/offline sync PASS; two findings fixed with regressions and final static critic PASS. An additional auditor with no result due to quota, recorded as not done, not PASS. Next 08.3, not started; no tuning nor general-quality claim.
- [x] **08.3 — Tune with development.** Use only the 10 development questions to choose top-k, chunking and sufficiency criterion. Reindex when appropriate. Closure: decisions and results recorded; do not optimize with the reserved set.
  - Verified 2026-11-15: k4/k2 on the ten development cases gave identical texts/admitted; k4 and chunking 350/400/50 are kept, no reindexing nor universal vector floor. A single additional generic variant was rejected by LLM_INVALID_RESPONSE; original policy restored. Decisions, 30 attempts on the same ten cases, metrics/denominators/provenance and manual factual failures in evals/tuning.md and development-selection.json; reserved without predictions. Runner respects Settings in execution/metadata, four new regressions/1165 tests and checks/build/fixtures PASS; static review and bounded audit PASS, not a semantic guarantee. Next 08.4, not started.
- [x] **08.4 — Final evaluation and human review.** Run the 10 reserved and review whether claims/citations are supported. Publish real results and failure examples. Indicative targets: hit@4 >=80%, no citation with a nonexistent ID and >=80% correct abstention; report counts as well as percentages given the small size. Closure: reproducible report; if it fails, fix implementation failures and declare limits without manipulating data. Do not claim that 20 questions prove general quality.

  - Progress 2026-11-15: a single frozen run of eval01–10, full reproducible report in evals/final-evaluation.json and results/failures in evals/final-results.md; hit 7/7, MRR 6/7, accepted citations 8/8, abstention 2/3 (indicative target missed), one LLM_INVALID_RESPONSE. The contradiction about logs/invented SLA preserved; no tuning/repetition/relabel nor production changes. Offline check and the assistant's pre-review are NOT human review: in that progress evals/human-review.md was pending and 08.4 unchecked.
  - Closure 2026-11-15: the user confirmed in conversation "Revisado 08.4 todo ok" (Spanish: "08.4 reviewed, all OK"). Global declaration recorded in evals/human-review.md without inventing identity nor per-row verdicts not provided; report/metrics/failures intact, abstention 2/3 still does not meet >=80%. Offline checker recomputed PASS with original SHA ccc9b1411092cf73572ef40859ce1ad521f98d6476128158eb2b5ca57c1c024e; its human NOT_VERIFIED does not authenticate people. Documentation closure of 08.4 only, no inference nor additional adjustments; next 09.1 not started and requires authorization.

### Stage 09 — GitHub delivery

- [x] **09.1 — Automate checks.** Configure GitHub Actions for backend lint/tests and frontend lint/typecheck/build; no models nor credentials. Closure: equivalent local commands pass; remote CI is claimed only if observed.
  - Verified 2026-11-15: .github/workflows/checks.yml reuses scripts/check.sh, installs dependencies with locks and runs Ruff/pytest/ESLint/Node tests/typecheck/build without Ollama/GPU/models nor manual secrets. Actions pinned to SHA, contents:read permissions and no persisted credentials; details in docs/ci.md. Installations and local equivalents in a temporary copy without previous .env/index/venv/node_modules PASS: 1165 backend/70 Node/lint/typecheck/build; actionlint 1.7.12/input and integrity guards/static review PASS. Remote CI NOT OBSERVED, no push; not RAG semantic validation nor full installation 09.4. Next 09.2, not started.
- [x] **09.2 — README and architecture.** Explain the problem, RAG versus MCP, requirements, clean installation in WSL, indexing, startup, tests, evaluation, privacy, limitations and GPU troubleshooting. Add a simple flow diagram. Closure: all commands match the implementation.
  - Verified 2026-11-15: README reorganized and docs/architecture.md with real flow, contracts and limits; commands checked against code/config/scripts/help without running real operations. PASS: 52 links/anchors, 15 bash blocks, defaults/keys/versions/ports/DTOs, 5 cases of conservative .env copy; 1165 backend/70 Node/Ruff/ESLint/typecheck/build, synthetic fixtures and offline verifier of the 08.4 report intact. Bounded read-only research/review/verification read. Detail and limits in PROGRESS section 37. No inference/reindexing nor product/deps/models/globals/push changes; remote CI not observed and no certification of clean RAG installation 09.4/interactive host/GPU. Next 09.3, not started.
- [x] **09.3 — Demo and license.** Prepare a 60–90 second script: supported query, source, abstention and MCP tool. Include a real UI capture if one can be obtained, without inventing evidence. Add an MIT LICENSE for own code and attributions/licenses of dependencies/models separately; do not distribute weights. Closure: presentable repo and demo data included.
  - Verified 2026-11-15: docs/demo.md and real record HTTP/SDK stdio MCP; supported query/exact source/abstention, fictitious corpus included and intact. UI capture not available due to a CDP timeout before /ask; not invented nor replaced by fixtures. Own MIT LICENSE and notices/texts for 28 direct dependencies + models separate, Gemma not MIT/no weights; no global legal/transitive audit. PASS 74 links/19 bash/1 Python/license texts-SHA/provenance/112 protected files-08.4 report intact, 1165 backend/70 Node/Ruff/ESLint/typecheck/build/offline verifier; read-only critic/verifier PASS with limits. Detail/debugging/closure PROGRESS section 38; no product/locks/models/globals/push changes nor clean installation 09.4. Next 09.4 not started.
- [x] **09.4 — Verification from a clean installation.** Create a new environment, install with lockfiles, doctor, index, ask, restart, query through MCP and run checks. Closure: without depending on private files or the developer's personal paths.
  - Verified 2026-11-15: portable harness scripts/verify_clean.py and public guide/evidence docs/clean-install.md + docs/clean-install-evidence.json. New copy from e9329da plus explicit SHA overlay, new HOME/venv/npm/index, no .env/private files; existing toolchain/Ollama/models and caches allowed, not a pristine OS. Same run recovered after cancellation 19:08:28–19:48:53 UTC PASS: locks/doctor/10 docs 87 chunks 768 measured/0 errors, single ask HTTP 200/answered 89973 ms/exact source, another PID API/same document+real search, SDK stdio MCP 3 tools 10 docs/get/search. Inputs/locks/ACTIVE/digests stable; initial attempt failed kept and stopped during index before ask to fix the harness, not a discarded answer. PASS 1165 pytest/337 existing Chroma warnings/70 Node 0 skips/Ruff/ESLint/typecheck/build, 17 harness tests/offline guards/08.4 verifier intact, read-only critic/verifier PASS with limits. Detail PROGRESS section 39. No product/deps/models/drivers/globals/main index nor reserved/push changes; does not certify quality/GPU/UI/interactive host/remote CI. Next 09.5 not started.
- [x] **09.5 — Close v1.** Review the TODO, update progress and document pending problems. Prepare instructions for the user to create the GitHub repo and push; do not run publication without a request. Closure: final summary of behavior, real tests and limits.
  - Verified 2026-11-15: docs/v1-status.md checks the v1 definition against dated evidence/real tests/failures and pending problems; docs/publishing.md distinguishes an existing origin from a new empty repo, manual publication not run; README/plan/progress coherent. New checks without models PASS 1165 pytest/337 existing Chroma warnings/70 Node 0 skips/Ruff 52/ESLint/typecheck/build/17 helpers/Ruff 2 scripts/offline verifier 08.4 original SHA/human NOT_VERIFIED; guards 122 protected files byte-identical/3 JSON evidence intact/34 unique IDs/62 links 22 bash 10 cases SIMULATED Git. Read-only critic/verifier PASS documentary with limits, administrative closure and own commit verified by the main session. Detail PROGRESS section 40. No new inference/evaluation/indexing/installation/globals/models/Git configuration/remotes/push/tag/release, without altering metrics nor resolving the pending hallucinations/abstention/CI/GPU/host/UI. There is no next ID nor new authorized task.

## 6. Expected usage flow

The final command names are fixed in 00.3 and documented. Implement an installable CLI with these equivalent operations:

```bash
# From the root, after installing the backend dependencies
uv run --project backend docvernia doctor
uv run --project backend docvernia index
uv run --project backend docvernia search "How do I configure the project?"
uv run --project backend docvernia ask "How do I configure the project?"
uv run --project backend docvernia api
# In another terminal
npm --prefix frontend run dev
# For an MCP client: independent process
uv run --project backend docvernia mcp
```

It is not mandatory to have all processes open: CLI for diagnostics/demo, API for the UI, MCP for an external host. Stop the API/MCP before rebuilding the index in v1. Models run on demand; do not confuse downloaded weights with resident models.

## 7. Definition of v1 done

- Reproducible installation with lockfiles and included documentation.
- Safe and persistent indexing of sample Markdown.
- Real local answer with navigable citations and tested abstention.
- Restart without regenerating all the embeddings.
- Functional UI, actionable states and error handling.
- The three MCP tools invoked through a real protocol client.
- Evaluation with measured results, provenance and limits.
- Automatic checks without needing a GPU; local integration recorded separately.
- No secrets, private documents, indexes nor weights in Git.
- TODO and PROGRESS.md coherent with the real state; pending items transparent.

## 8. Prompts to use with Codex

### First start — from a parent folder

```text
Let's create Docvernia from scratch. Read DOCVERNIA_CODEX_PLAN.md completely, which I attach or whose path I give you. My environment is Ubuntu WSL 2 and Ollama already has qwen3:4b and embeddinggemma; do not reinstall Ollama or drivers.
Execute ONLY task 00.1. Create docvernia inside the current directory if it does not exist, copy the plan there and prepare AGENTS.md and PROGRESS.md with the continuity protocol. If it already exists, inspect it before editing. Do not create remote repositories nor push. When finished, save everything, verify the result and stop, stating the next ID.
```

### Continue — from the Docvernia root

```text
Read AGENTS.md, DOCVERNIA_CODEX_PLAN.md and PROGRESS.md. Inspect git status and the diff to reconcile the real state with what is recorded. If there is an interrupted task, resume it; otherwise execute ONLY the next pending task. Do not redo completed tasks nor advance to another without my asking. Update progress at the start and close, run the corresponding verification and make a local commit of your changes if Git is configured. Stop when closing the task and state the next ID and any blocker.
```

### Execute a specific step

```text
Read the continuity files and execute ONLY task XX.Y of the Docvernia plan. Verify its dependencies before starting. If they are not complete, report which one is missing without implementing additional stages. Keep existing changes, verify the closure criterion and update the TODO and PROGRESS.md.
```

### Pause before running out of quota

```text
Do not start more tasks. Save the current changes and update PROGRESS.md with the ID in progress, modified files, what is missing, tests run and the exact next action. Leave incomplete work unchecked. If it is safe, create a local commit with only your work and make clear whether it is partial. Do not push. Finish with brief instructions to resume.
```

### Recover after an abrupt cancellation

```text
The previous session was cancelled. Do not assume the last step finished. Read AGENTS.md, the plan and PROGRESS.md; inspect files, git status and the diff. Determine which part of the task in progress is implemented and what remains to be verified. Fix the record if it became outdated and complete ONLY that task. Do not delete nor revert other people's changes and do not advance to the next one.
```

## 9. Technical references

Consult official documentation during task 00.2 and record the chosen versions; the commands in this plan express desired contracts and do not replace checking current APIs.

- Ollama Linux: https://docs.ollama.com/linux
- Ollama embeddings: https://docs.ollama.com/capabilities/embeddings
- Qwen3: https://ollama.com/library/qwen3
- EmbeddingGemma: https://ollama.com/library/embeddinggemma
- LlamaIndex: https://developers.llamaindex.ai/python/framework/
- MCP Python SDK: https://py.sdk.modelcontextprotocol.io/
- Chroma: https://docs.trychroma.com/
- FastAPI: https://fastapi.tiangolo.com/
- uv: https://docs.astral.sh/uv/
- Vite: https://vite.dev/guide/

Do not add frameworks, services or features for popularity: any change of scope needs a concrete justification and must be recorded.

Post-v1 repository review closed 2026-12-12. Verification and affected components are recorded in the post-v1 review entry in PROGRESS.md.

## 10. Phase 10 — Answer quality

Added on 24 December 2026 at the user's request. Same working rules as section 3: one authorized task at a time, one change at a time, each measured against the baseline of 10.1.

Starting point, measured offline on 24 December 2026 over every run of four consecutive chunks of `examples/docs/` (81 cases, one fixed question; a packing simulation, not real retrieval):

| Configuration | Fragments admitted (of 4) | Mean fragment text |
| --- | --- | --- |
| Current (context 4096, chunks 350/400/50) | 2 in 77 cases, 3 in 4 | 572 bytes |
| Context 8192 | 4 in 81 | 1130 bytes |

With chunks of 1000/1200/150 and context 8192, all 4 were admitted in 38 of 38 cases (2220 bytes). The cause of the low admission is that the budget counts UTF-8 bytes against a token limit (`context.py`). No effect on real answers has been measured yet.

Constraints for every task:

- Do not tune with the 08.4 reserved split or compare new numbers with 08.4 as if they were the same experiment.
- `evals/verify_final.py` pins the hashes of seven modules, including `answer.py`, `context.py`, `config.py` and `evaluation.py`. Re-pin deliberately and keep the historical replay passing.
- Real measurements need Ollama on the user's machine. Without them, record "not run" and leave the task unchecked.
- Model-free checks: `./scripts/check.sh` and `uv run --project backend --locked --offline python evals/verify_final.py`.

- [x] **10.1 — Baseline that measures the evidence.** Write a new question set in a separate file, with development and reserved splits, and record for each answerable question the text that supports the answer. Report whether that text was retrieved and whether it was admitted into the context. Closure: model-free tests of the metric, and one development run on the current configuration with its results and failures recorded.
- [x] **10.2 — Context of 8192.** Raise the default context size and update `.env.example` and the documentation. It needs no reindexing. Closure: same development run compared with 10.1, latency included, and `ollama ps` confirming whether the model still fits in the GPU (the reference machine has 8 GB of VRAM). Revert if it does not pay off. Closed with top-k raised to 8 in the same task, at the user's request: [results](evals/context-8192.md).
- [x] **10.3 — Larger chunks.** Try 1000/1200/150 (UTF-8 bytes). Requires reindexing; make `evals/verify_final.py` use the historical 350/400/50 explicitly, and update the chunk counts expected by `scripts/verify_clean.py`. Closure: comparison with 10.2 on the same questions, keeping or discarding the change on evidence. Closed, change kept: [results](evals/larger-chunks.md).
- [x] **10.4 — Less restrictive prompt.** Replace "one short factual sentence" (`answer.py`) with a complete but concise answer. Closure: comparison with 10.3 on omissions, false abstentions, unsupported claims and invalid JSON, with a manual reading of the answers. Closed, change discarded: [results](evals/complete-answers.md).
- [x] **10.5 — Close the phase.** Run the new reserved split once, record the results and remaining failures (invalid JSON, claims not supported by their citation), and update the README. Closure: published evidence with no retuning after seeing it. Closed: [results](evals/quality-final.md).

Out of this phase: reducing prompt metadata (no gain in admission once the context is 8192 in the simulation), hybrid search and reranking (excluded from v1 scope; reconsider only if 10.1 shows retrieval failures).
