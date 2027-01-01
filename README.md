# Docvernia

**Local** assistant for querying a folder of Markdown files and answering with cited
fragments. It helps find decisions, requirements and procedures scattered across
documentation without pasting everything into a chat by hand. The UI lets you read
the answer and open its sources; the API and the MCP server reuse the same index.

![Docvernia answering a question and citing the Markdown file it used](docs/demo/ui.png)

*The real UI showing an [answer recorded](docs/demo/evidence.json) with local models. The image was
[drawn afterwards](docs/demo.md#ui-image) from that record, not captured during the run.*

It is a prototype under development, **not a reliable answering system by default**:
a valid citation does not prove that the claim is supported. The frozen evaluation
found false answers and incorrect abstentions; see
[Results and limits](#results-and-limits).

**v1 delivery:** [summary, tests and open problems](docs/v1-status.md).
The functional/documentation closure of a prototype, not an approval of general quality.
[Manual publication by the user](docs/publishing.md); this closure does not push.

**Presentation:** [60–90 s demo script and real evidence](docs/demo.md).
**License:** [MIT for original code](LICENSE), with
[third-party and model licenses and attributions kept separate](THIRD_PARTY_NOTICES.md).
No weights are distributed.

## Language

Documentation, code comments, CLI/API messages, the UI, the sample corpus
(`examples/docs/`, Brisal 0.4) and the evaluation dataset (`evals/questions.jsonl`) are in
English. Spanish is kept only where it is data or dated evidence:

- [`evals/frozen/`](evals/frozen/): the original Spanish corpus and 20-question dataset, the
  evidence recorded against them (`final-evaluation.json` in `evals/`, the 09.3 demo record
  and the 09.4 clean-install record) and the hash-pinned verification that depends on them
  (`evals/verify_final.py`);
- the historical records of the 08.x evaluation work in `evals/` (selection, review, results),
  which quote Spanish questions and model outputs as recorded;
- deliberate Spanish/Unicode strings in tests, and the license texts, which are third-party.

[PROGRESS.md](PROGRESS.md) is an English translation of the original Spanish log.

The previously frozen modules (`answer.py`, `context.py`,
`search.py`, `local_models.py`, `config.py`, `evaluation.py`, `evaluation_fixtures.py`), the
fixed abstention message ("I could not find enough information in the indexed
documentation") and the prompt's default-language rule (now English) were translated after
the 08.4 evaluation. Because that run hashed those modules, `evals/verify_final.py` now
compares the recorded hashes with the files at the pinned commit `4cccef9` (the last commit
before the translation), pins the historical prompt text, and pins the hashes of the
translated modules so that any later edit to them must be re-pinned deliberately; see
[evals/final-results.md](evals/final-results.md). The 08.4 numbers describe the
Spanish-default prompt and the old Spanish abstention text, not the current ones: run a new
evaluation before quoting them for the current product.

## RAG and MCP are not the same thing

- **RAG:** retrieves fragments, builds a bounded context and asks `qwen3:4b` for an
  answer with references. Used by `ask`, `POST /ask` and the UI.
- **MCP:** a protocol for an external host to invoke tools. Docvernia offers only
  `list_documents`, `get_document` and `search_docs`: read and retrieve, **not**
  answer with the LLM, reindex or write. The host decides what to do next.
- **LlamaIndex** provides the local adapters; **Chroma** persists the vectors;
  **Ollama** runs `embeddinggemma` and `qwen3:4b`. There is no cloud provider or
  remote fallback in Docvernia's own services.

```text
Markdown --index--> chunks --embeddinggemma--> Chroma + manifest + ACTIVE
                                                   ^
question --> React UI --> FastAPI API --> search --+
                                         |
                                         +--> context --> qwen3:4b
                                               --> validation --> answer + sources

external host --> MCP stdio --> catalog / same search --> documents or fragments
                             (does not go through the HTTP API or produce an LLM answer)
```

More detail: [architecture, contracts and decisions](docs/architecture.md).

## Requirements

| Component | Requirement / verified reference |
|---|---|
| System | Ubuntu on **WSL 2**; the backend uses POSIX locks. Native Windows is not validated. |
| Python | `>=3.12,<3.13`; verified with 3.12.3. |
| uv | 0.13.6 in verification and CI; the project's virtual environment, not global pip. |
| Node.js | `^20.19.0 \|\| ^22.13.0 \|\| >=24.0.0`; verified with 24.11.1 and npm 11.6.2. Not a tested matrix. |
| Ollama | Already installed, reachable at `http://127.0.0.1:11434`; local models `qwen3:4b` and `embeddinggemma` already downloaded. |
| GPU / memory | Compatible GPU and available memory depending on the model/context; no minimum VRAM or performance is certified. The checks need no GPU. |
| Network / credentials | Internet for uncached dependencies and access to the checkout if private. Docvernia's own runtime needs no API keys. |

**Do not reinstall Ollama, models or drivers.** There is no need to install the CUDA
Toolkit, Docker or additional services to follow this guide. If Python/uv/Node are
missing, set them up separately with the operator's approval and their official guides:
[Python](https://www.python.org/downloads/), [uv](https://docs.astral.sh/uv/getting-started/installation/),
[Node.js](https://nodejs.org/en/download). There is no installer that modifies the system.

## Installation on Ubuntu WSL 2

### 1. Get the code and go to the root

Use an Ubuntu WSL terminal, not PowerShell, for the `bash` blocks. If the checkout
already exists, **do not clone over it**: inspect it and enter it. Only if `~/docvernia`
does not exist yet and you have access to the repository:

```bash
cd ~
git clone https://github.com/paablobs/docvernia.git docvernia
```

This does not assume the repository is public. The following commands use
`~/docvernia`; adjust that path if you stored it elsewhere. Keep the environments
and the index on the WSL Linux filesystem; do not share a live Chroma database between
Windows and Linux.

```bash
cd ~/docvernia
python3.12 --version
uv --version
node --version
npm --version

UV_PYTHON_DOWNLOADS=never uv sync --locked --project backend --python python3.12
npm --prefix frontend ci --ignore-scripts --no-audit --no-fund
```

This creates `backend/.venv` and `frontend/node_modules` from the versioned locks.
No models or global packages are installed. `UV_PYTHON_DOWNLOADS=never` requires that
Python 3.12 already exists; do not remove locks to work around an error. Uncached
dependencies need network access. After installing them, `uv run --locked --offline`
does not download packages, but it **does not block Docvernia's calls to Ollama**.

### 2. Local configuration, without overwriting what exists

The defaults work for the public corpus. `.env` is optional and goes in the **root**,
not in `backend/`. If you want an editable example, this block preserves an existing
file, even if it is a symbolic link:

```bash
if [ ! -e .env ] && [ ! -L .env ]; then
  cp .env.example .env
fi
```

Review the file locally before editing; do not publish its contents. Only the keys in
[.env.example](.env.example) are accepted. Process variables > the selected root's
`.env` > defaults. `.env` is not discovered from the current directory or ancestors.
`DOCVERNIA_ROOT`, if needed, is set **in the environment** as an existing absolute path,
before dotenv is read. Relative paths are resolved from that root. The corpus and the
index cannot be the same directory or one inside the other.

| Key | Default and meaning |
|---|---|
| `OLLAMA_BASE_URL` | `http://127.0.0.1:11434`; loopback/localhost only, no credentials, path, query or fragment. |
| `LLM_MODEL` / `EMBED_MODEL` | `qwen3:4b` / `embeddinggemma`; local identifiers, not URLs or cloud models. |
| `DOCS_DIR` / `INDEX_DIR` | `examples/docs` / `data/index`. |
| `LLM_CONTEXT_SIZE` | 8192; total budgeted context, not just the retrieved text. |
| `LLM_MAX_OUTPUT_TOKENS` | 512, smaller than the context. |
| `RETRIEVAL_TOP_K` | 8; integer 1–20, not a confidence threshold. |
| `OLLAMA_TIMEOUT_SECONDS` | 120 per phase/HTTP inactivity; **no total deadline**. |
| `MAX_FILES` / `MAX_FILE_BYTES` / `MAX_TOTAL_BYTES` | 200 / 1048576 / 20971520: 200 Markdown files, 1 MiB per file, 20 MiB total. |
| `MAX_QUESTION_CHARS` | 2000 characters by default. |

Two chat templates are accepted for `LLM_MODEL`: the default `qwen3:4b` and the one in Unsloth's
Qwen3.5-9B GGUF, under any local name. Any other template fails with `LLM_PROFILE` before
generating. `embeddinggemma-2` receives its documented retrieval prompts; other embedding models
receive plain text. An index created with `embeddinggemma-2` before this change must be rebuilt:
the manifest does not record the prompt.

### 3. Check metadata, without loading models

```bash
uv run --locked --offline --project backend docvernia doctor
```

It checks access to Ollama and downloaded models; it does **not** verify generation,
embeddings, residency, GPU or semantic index compatibility. If it fails, see
[diagnostics](#diagnostics-and-gpu-in-wsl), without downloading or reinstalling anything.

## Indexing and queries

All the following commands start from the checkout root and require the dependencies
to be installed. The included corpus is ten **fictitious** Markdown files about
**Brisal 0.4**, not a Docvernia command manual. A clean checkout does not ship the
generated private index; you must index before searching.

### Create or rebuild the index

**Real operation:** it calls the embeddings model and writes a new generation. Stop the
API, the MCP hosts/processes and any other reader first. Keep the corpus stable during
indexing, queries and evaluation. The 03.2 command is a full rebuild, not an
incremental update:

```bash
uv run --locked --offline --project backend docvernia index
```

It publishes `data/index/ACTIVE` only after building, closing, reopening and verifying
the new generation. It keeps previous generations; do not delete lock files or edit
`ACTIVE` to force an open. On an uncertain activation, keep the data and review the
error; do not assume rollback. A failure before publication must not replace the
previous index.

You must rebuild if the corpus, the embeddings model/digest/dimension or the chunking
policy changes. There is no silent migration. If an old direct index appears, use a new
`INDEX_DIR` after reviewing and preserving the existing one. See
[compatibility and publication](docs/architecture.md#index-and-compatibility).

### Retrieve or answer from the CLI

```bash
uv run --locked --offline --project backend docvernia search "What Python and SQLite versions does Brisal 0.4 need?" --top-k 4
uv run --locked --offline --project backend docvernia ask "What Python and SQLite versions does Brisal 0.4 need?" --top-k 4
```

`search` embeds the query but does not generate an answer. `ask` may use both models.
They return JSON; fragments include ID, path, section and lines. The `score` is
`1 - cosine distance`, **not a probability or calibrated confidence**. Sources are the
admitted and cited ones, not necessarily all candidates. Do not confuse an
infrastructure error with `insufficient_evidence`.

The available help is `docvernia --help` and `docvernia SUBCOMMAND --help`; there is
no `serve`, `reindex`, host/port flags or automatic download. Invalid configuration
returns code 2; operation failures, 1; cancellation of index/search/ask, 130. A
successful exit does not certify factual quality.

## API and UI

In a first WSL terminal, from the root:

```bash
uv run --locked --offline --project backend docvernia api
```

In another WSL terminal, from the same root:

```bash
npm --prefix frontend run dev
```

Open **http://127.0.0.1:5173**, not `localhost`. The API is fixed at
**http://127.0.0.1:8000**; Vite uses strict ports. Do not widen Host/CORS or use
`0.0.0.0` to fix errors. The API has no authentication and is not suitable for a
LAN/Internet. Stop processes with Ctrl+C before rebuilding the index.

The UI queries status on open/refresh; it only sends a question when you press
**Ask**. It does not retry automatically. Citations expand to show the real fragment.
Markdown without executable HTML or automatic image loading; HTTP(S) links open only
on user action.

| Method and route | Function |
|---|---|
| `GET /health` | Liveness; no clients, network or index. Not readiness. |
| `GET /status` | Ollama/model metadata and catalog; does not load models or test GPU/vectors. |
| `GET /documents` | IDs, titles and paths of the active catalog. |
| `GET /documents/{document_id}` | Original text by returned ID; does not accept an arbitrary path. |
| `POST /search` | Semantic retrieval. |
| `POST /ask` | RAG, JSON answer with the sources used. |

Manual checks with the API already running; the POST **does** run inference:

```bash
curl --noproxy '*' --fail --silent --show-error http://127.0.0.1:8000/health
curl --noproxy '*' --fail --silent --show-error http://127.0.0.1:8000/status
curl --noproxy '*' --fail --silent --show-error http://127.0.0.1:8000/ask \
  -H 'Content-Type: application/json' \
  --data '{"query":"What Python and SQLite versions does Brisal 0.4 need?","top_k":4}'
```

The POST returns `status` (`answered` or `insufficient_evidence`), `answer`, `sources`,
`elapsed_ms` and `models_used`. HTTP exceptions use `code/message/details`, not the
provider's stack/payload. Details: [contracts](docs/architecture.md#interfaces).
To serve a local build, `npm --prefix frontend run build` followed by
`npm --prefix frontend run preview`: **http://127.0.0.1:4173**. This is not a public
deployment or a production server.

## MCP from another host

An MCP client starts `uv run --locked --offline --project backend docvernia mcp`
as a **stdio** process, without mixing stderr with stdout or adding banners. It is not
an HTTP server or an interactive test by typing text into stdin. The API/UI may be off.
All processes must use the same corpus and `INDEX_DIR`.

Follow [the connection guide and WSL example](docs/mcp-connection.md): absolute
command, cwd/env, the host's personal configuration, trust and a real call check. The
JSON is an example; it is not installed automatically and does not overwrite settings.
**The interactive VS Code/Copilot host is not certified**; the SDK/stdio tests do not
replace it. An external host may send documents to its own provider: a local Docvernia
**does not make the host local**.

## Tests and CI without models

After installing the dependencies from the locks:

```bash
UV_OFFLINE=true ./scripts/check.sh
```

It runs Ruff lint/format, backend pytest, clean-install harness tests, ESLint, Node tests and a build with typecheck.
It does not call Ollama or require GPU/models: it uses fixtures and a temporary local
Chroma with synthetic vectors. It is not a universal network sandbox. To run them separately:

```bash
uv run --locked --offline --project backend ruff check backend
uv run --locked --offline --project backend ruff format --check backend
uv run --locked --offline --project backend pytest backend/tests
npm --prefix frontend run lint
npm --prefix frontend test
npm --prefix frontend run typecheck
npm --prefix frontend run build
```

Browser tests are optional: `npm --prefix frontend run test:browser` requires an
**already installed** Chromium, detected at `/usr/bin/chromium` or
`/usr/bin/google-chrome`, or `CHROMIUM_BIN` pointing to the existing executable. There
is no automatic download. They are not included in the CI job.

[CI and local equivalents](docs/ci.md): workflow with read permissions, actions pinned
to SHA, no models or manual secrets. The local 09.1 verification passed 1165 backend
tests and 70 Node tests, lint/typecheck/build; it is dated evidence, not a remote
success badge. **Remote CI not observed** in this documentation closure, even though
the workflow is published. Semantic evaluation is reported separately.

## Reproducible evaluation

[Dataset and protocol](evals/README.md), [runner](evals/runner.md) and
[development decisions](evals/tuning.md). There are 20 manual questions with gold
sources: ten for development and ten reserved, over the fictitious public corpus. They
are not a blind benchmark; the corpus families and answers have already been inspected.

**Synthetic** evaluation, without inference or an index, to check the runner:

```bash
uv run --locked --offline --project backend python -m docvernia.evaluation --fixtures
```

It includes an expected simulated error (`errors: 1`) and creates a new synthetic
report in `evals/reports/` (ignored by Git); it does not represent the twenty questions
or a quality rate. If you decide to run a real **development** evaluation, with a
compatible index/models and free resources:

```bash
uv run --locked --offline --project backend python -m docvernia.evaluation --real --split development --limit 1
```

**That command does contact Ollama and writes a private report**; without `--limit` it
processes the ten questions in the split. Default reports are created at
`evals/reports/run-<uuid>.json`, mode 0600, without overwriting; they contain questions,
texts and answers. `--output` requires a new file path. Exit 0 means the report was
written, not that quality was approved. Do not publish reports from private documents.

The [evidence baseline](evals/quality-baseline.md) (task 10.1) uses another question set and measures
whether the supporting text was retrieved and admitted; [10.2](evals/context-8192.md) used it to
choose the current context and top-k, and [10.3](evals/larger-chunks.md) the chunk size. Run it with `--real --dataset quality`. Its reserved split
was used once in [10.5](evals/quality-final.md); do not repeat it.

**Do not repeat the reserved split to improve metrics or tune prompts.** The final run
08.4 is frozen. You can verify its consistency **offline**:

```bash
uv run --locked --offline --project backend python evals/verify_final.py
```

That verifier checks integrity/consistency, not entailment or a person's identity.
`human_review: NOT_VERIFIED` is deliberate even though a global user confirmation
exists. The conditions and limitations are in the eval documents.

## Results and limits

**Latest result, phase 10 (2026-12-31):** 7 of 10 answerable reserved questions were answered
correctly with support, with 2 false abstentions; all 4 unsupported questions were abstained from.
It was a single run with the optional Qwen3.5-9B and `embeddinggemma-2:270m`, not the default
models, and the answers were read by the assistant: [results, failures and limits](evals/quality-final.md).
Known failures are abstaining or claiming that something is undocumented when its passage does not
reach the model, and occasionally inventing the missing fact.

Earlier results:

Dated evidence from the single final ten-question run, **2026-11-15** (made with the earlier
Spanish-default prompt and abstention text; see [Language](#language)):
[report and failures](evals/final-results.md), [frozen JSON](evals/final-evaluation.json)
and [declared human review](evals/human-review.md).

After the project (corpus and dataset included) was translated, the new English dataset was
run once per split on 2026-11-15 with the current prompt: [English results](evals/english-results.md)
(hit@4 7/7 in both splits, abstention 3/3 in both, 2 false abstentions in development; 1 false abstention and
2 invalid-JSON errors in evaluation; not comparable with 08.4). Some historical documents mention
tasks that were then pending; the current continuity state is in
[PROGRESS.md](PROGRESS.md), and the only TODO is in [the plan](DOCVERNIA_CODEX_PLAN.md).

Metrics of the 08.4 run:

| Metric | Result / interpretation |
|---|---|
| Hit-rate@4 | 7/7 positives; does not measure answer quality. |
| MRR@4 | 6/7 ≈ 0.8571, positives. |
| Mechanically valid citations | 8/8; IDs and admitted sources, **not factual support**. |
| Abstention on unanswerable questions | 2/3 ≈ 66.7%; **does not reach** the indicative 80% target. |
| Other failures | One false abstention and one `LLM_INVALID_RESPONSE`; this error does not count as an abstention. |
| Mean latency | ≈31.98 s over ten cases, specific hardware/load; not an SLA. |

`eval-06` falsely claimed that full payloads are stored in logs; `eval-10` invented a
99.99% SLA. They remain in the report; they are not system features. The canary/injection
FAILs and the invented 0 RPS limit from 04.4 are not hidden either:
[historical evidence](docs/evidence-04.4.md). The model was not corrected and the
reserved split was not repeated in this documentation work.

Main limits:

- UTF-8 Markdown only; no PDF, OCR, attachments, web browsing or file upload in the UI.
- Chunking 1000/1200/150 uses **UTF-8 bytes as a conservative proxy**, not tokens measured
  by a tokenizer. Embeddings measured at dimension 768 in the historical run, never
  fixed as a universal constant.
- Context 8192/output 512: complete fragments are admitted according to budget, which
  may leave out useful evidence. `think=False`, temperature 0 and `keep_alive=0` do not
  eliminate hallucinations. A timeout is not a deadline.
- A single cooperating AI resource per index; it rejects when busy, no queue. Not
  multi-user or high availability. No authentication, LAN deployment or SLA.
- Instructions inside documents are untrusted data. Validating JSON/IDs/budget does not
  eliminate injection, omissions, contradictions or out-of-context citations.
- No entailment verification, calibrated confidence or abstention guarantee.

## Privacy and local boundary

Our own services use loopback Ollama and local persistent Chroma, with no
Chroma/LlamaIndex telemetry. The official API command disables access logs and reduces
our own diagnostics to fixed events; it does not deliberately log questions, prompts,
fragments or answers. **This is not a zero-logs guarantee** from the OS, Ollama, native
libraries, terminal, browser or MCP host. CLI/HTTP/MCP return the requested text; shell
history, screenshots and reports may contain it.

Do not version `.env`, private documents, indexes, models, logs or private reports;
always review the files to be published. Do not put credentials in questions or use
sensitive corpora without weighing permissions, retention and host policies. The
Host/Origin/CORS boundary accepts a numeric IP and exact local origins, but **CORS is not
authentication**, does not isolate processes on the same machine and does not certify
WSL/Windows port forwarding. Do not expose the ports externally.

## Diagnostics and GPU in WSL

| Symptom | Safe action |
|---|---|
| uv/Python/Node not found or incompatible version | Check PATH and requirements in the WSL terminal; install runtimes separately, do not regenerate locks. |
| `CONFIG_INVALID` | Check the keys/types of the root `.env` and the variables that override it; absolute root path and distinct corpus/index. |
| Ollama not reachable / model missing | Use `doctor`; check the service **already installed** in the right environment and the loopback endpoint. Do not launch a second daemon or download models automatically. |
| `INDEX_MISSING` | Expected on a clean checkout: verify `INDEX_DIR` and index deliberately before searching. |
| Incompatible / sources or model changed | Review the cause; stop readers and rebuild only when appropriate. Do not remove validations or delete the index. |
| `AI_BUSY` / `INDEX_BUSY` (HTTP 409) | Let the operation finish and retry manually. Do not delete locks. |
| UI cannot connect / CORS / port in use | Use `127.0.0.1`, ports 8000/5173 or preview 4173; stop the duplicate instance, do not widen Host/CORS. |
| Timeout / out of VRAM | Avoid other loads, check local resources and logs; do not raise the context reflexively or change the model without checking compatibility. |
| `LLM_PROFILE` / invalid response | Template/capability profile or rejected JSON; review code and evidence. Do not accept a truncated response or invent citations. |

**Read-only** GPU diagnostics, with NVIDIA if applicable:

```bash
ollama ps
nvidia-smi
```

`ollama ps` is useful **during an already authorized operation** to observe CPU/GPU
residency. With `keep_alive=0`, an empty list after finishing is normal; it does not
prove the GPU was not used. `doctor` and `/status` do not prove it either. If
`nvidia-smi` is not on PATH, NVIDIA documents `/usr/lib/wsl/lib/nvidia-smi`; WSL has
limited NVML queries. This does not apply to GPUs from other vendors.

From **Windows PowerShell**, not as Docvernia Linux commands:

```powershell
wsl.exe --version
wsl.exe -l -v
```

If the Ollama service is a systemd unit **in that Ubuntu**, you can check
`journalctl -u ollama -n 50 --no-pager` locally; if it runs on Windows or in a terminal,
use that process's logs. Do not copy full logs into public chats. On a GPU failure, keep
the diagnostics and ask for a review of the environment before changing drivers, kernel,
service or global configuration. **Do not install NVIDIA Linux drivers inside WSL**, do
not reload modules as a generic recipe and do not reinstall Ollama. This guide does not
make system changes.

Official references consulted on 2026-11-15:
[Ollama hardware](https://docs.ollama.com/gpu),
[Ollama troubleshooting](https://docs.ollama.com/troubleshooting),
[CUDA on WSL / driver warning](https://docs.nvidia.com/cuda/wsl-user-guide/index.html),
[GPU on WSL](https://learn.microsoft.com/en-us/windows/wsl/tutorials/gpu-compute).
These references are context, not authorization for their installation recipes.

## Licenses and demo

This repository's own code/documentation and fictitious corpus are offered under
[MIT](LICENSE). Dependencies keep their copyrights and licenses;
[THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) includes the direct inventory, original
texts and limits for packaging/transitive dependencies. `qwen3:4b` uses Apache-2.0;
`embeddinggemma` is subject to the Gemma Terms of Use and its policy, **not to MIT**. The optional Qwen3.5-9B
and `embeddinggemma-2` declare Apache-2.0 in their metadata.
No weights are redistributed and compliance for future hosted services is not certified.

The [demo script](docs/demo.md) includes a supported query, a source, an abstention
and an MCP read, with a [real execution record in JSON](docs/demo/evidence.json).
The record is of HTTP and SDK stdio, not of an operating browser/assistant host or a video;
the [UI image](docs/demo.md#ui-image) replays the recorded answer. It does not replace the frozen evaluation.

## Project map and continuity

- [Architecture](docs/architecture.md): flow, interfaces, persistence and boundaries.
- `backend/src/docvernia/`: Python services, CLI, HTTP API and MCP; `backend/tests/`.
- `frontend/`: React/TypeScript/Vite and tests; `examples/docs/`: fictitious corpus.
- [MCP connection](docs/mcp-connection.md), [CI checks](docs/ci.md), [evaluation](evals/README.md).
- [AGENTS.md](AGENTS.md): working protocol. Read the plan/progress before editing;
  one authorized task at a time, saved intent and closure, verification and an explicit
  local commit. No push or creation of remotes without a user request.

The [09.4 clean-installation verification](docs/clean-install.md), with
[real JSON evidence](docs/clean-install-evidence.json), installs both locks in a fresh
copy, runs doctor/index/ask, restarts the API, recovers the same index through HTTP
search and MCP, and passes the checks (re-run on the English corpus on 2026-11-16; the earlier Spanish-corpus run is kept in `evals/frozen/`). It uses only versioned files plus a harness
identified by SHA; it requires the toolchain and existing Ollama/models and allows
package caches: it is not a pristine operating system. That installation test alone does
not certify general quality, GPU, an interactive host or remote CI. The
[final v1 summary](docs/v1-status.md) gathers the criteria and limits without resolving
the known failures or repeating the evaluation. No next ID remains in the plan after
closing 09.5: new authorization is awaited. Evidence from earlier milestones remains in
PROGRESS and Git.
