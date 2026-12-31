# Clean-installation verification (09.4)

## What "clean" means

A **fresh installation of the application**, not a pristine machine/Ubuntu nor an
isolated container. It starts from versioned files of a resolved commit and from the
harness identified by SHA256. `.env`, environments, `node_modules`, indexes and
private documents from the developer's checkout are not copied.

Explicit prerequisites, already available on the host:

- Ubuntu/WSL2, Git, Bash and Python 3.12.
- uv and Node/npm compatible with the lockfiles; versions observed in the evidence.
- Ollama reachable at `127.0.0.1:11434`, with `qwen3:4b` and `embeddinggemma`
  downloaded. **The harness does not install/download them nor install drivers.**
- Port `127.0.0.1:8000` free and the ability to run local processes.
- Access to public registries for uncached packages. Download caches are allowed;
  no installed environment is reused. It requires no private credentials nor access
  to the remote repository during the local run.

From the root of any copy of this repository:

```bash
# Harness unit tests only: no Ollama/inference/installation.
python3.12 scripts/test_verify_clean.py

# OPT-IN: installs dependencies in a new directory, indexes and really generates.
python3.12 scripts/verify_clean.py --run
```

Do not use `sudo`, `-O`, change drivers, download models or disable guards.
The second command can take tens of minutes: it indexes the 41 chunks of the
public corpus with the existing defaults (`batch=1`/`keep_alive=0`). It is not sped up
by changing chunking/models/configuration. Do not run it alongside another operation
that uses the same Ollama if you want to avoid resource interference.

## Steps and observable criteria

1. `git archive` of a fixed commit into a new temporary directory. **Explicit**
   overlay of the current harness, relative path/SHA recorded: that overlay is not
   claimed to be identical to the base commit. Symlinks that escape are rejected.
2. Empty HOME, explicitly allowed variables, uv configuration disabled and
   independent empty npm configs. No inheriting Docvernia settings,
   `PYTHONPATH`, `VIRTUAL_ENV`, proxies or credentials. The host's PATH/toolchain and
   package caches are allowed prerequisites, not an OS sandbox.
3. `uv sync --locked --project backend --python python3.12` and
   `npm --prefix frontend ci --ignore-scripts --no-audit --no-fund`. New `.venv`
   and new `node_modules`; no lock updates or global installation.
4. Official `doctor` CLI, metadata only; then `index`, which does compute embeddings.
   Success requires 10 files, 41 chunks, 0 errors and a new index, not a copied ACTIVE.
5. New official API: `/health`, `/status`, document reading and **one** known public
   `/ask`. Its bounded status/body is saved immediately, even on error, before
   validation or later steps. A single harness POST, no retrying until it succeeds; the
   engine keeps its existing policy of up to two chats per validation (no transport
   retry). One POST does not prove a chat.
   `answered` and existing sources/exact text/lines are required; this **does not prove
   entailment**, general quality or a new evaluation result.
6. Close and wait for that process; start another. Recover the same document/ID/text
   and run a real vector search. It is not enough that `/health` responds or ACTIVE
   stays the same. Docvernia imports must resolve inside the new copy.
7. With the API already stopped, the official MCP SDK client over stdio: initialize, list
   the 3 tools, list 10 documents, fetch a returned ID and compare the text against the
   corpus; real `search_docs` with valid hits/provenance. Not just the catalog,
   mocks nor certification of an interactive editor/assistant.
8. `UV_OFFLINE=true bash scripts/check.sh`: Ruff, pytest, harness unit tests,
   ESLint, Node tests, typecheck/build. Verify archived inputs/locks byte-identical, a single
   generation, ACTIVE unchanged after ask/restart/MCP and model digests
   equal before/after. Failures are not turned into PASS because ACTIVE exists.

Each created process has its own bounded wait/cleanup. It does not attach to a foreign
API nor kill Ollama. The port preflight tolerates TIME_WAIT, not listeners.
Per-phase limits: installation 900s each, doctor 60s, index 5400s,
ask/restart/MCP 1800s, checks 900s. The timeout of an isolated operation is not a
promise of a global product deadline. An interruption may leave staging or an uncertain
activation in the temporary directory: keep evidence/inspect, **do not**
reindex automatically nor declare success by inference.

## Evidence and continuity

The harness prints the **local** temporary location, not a personal path needed
to reproduce. The folder is kept with private permissions: `report.json`
(checkpoints/state), `probe.json` if the probe finishes, `ask-checkpoint.json`, logs
of install/CLI/API/MCP/checks and the freshly installed copy. The original index
is not the target of any operation; no data is deleted automatically. If there is an
interruption, read the progress and the artifacts of that run first.

Before publishing, only public fields are selected (commit, overlay/hash,
lock hashes, versions/digests, steps/times, answer/sources from the fictitious corpus,
MCP and protections). Do not publish environments, full logs or absolute paths.
The [observed public evidence](clean-install-evidence.json) (English corpus) contains the
complete run, answer/sources, search after restart and MCP SDK results. The earlier
[Spanish-corpus record](../evals/frozen/clean-install-evidence-es.json), which also keeps a failed
attempt without turning it into a PASS, is retained as historical evidence.

### Result observed on 16 November 2026 (English corpus)

Run **00:00:52–00:35:46 UTC**, base `d1a6a88` (the commit holding the English corpus) and overlay
`scripts/verify_clean.py` SHA256
`3067137a7673785766bd9b4e50845e063614257f842b12542b12296d1e0ac7a2`. A single run, no retries.

| Phase | Result | Seconds |
| --- | --- | ---: |
| Install locked backend | PASS | 0.569 |
| Install locked frontend | PASS | 4.131 |
| Doctor | PASS | 1.017 |
| Index | PASS, 10 documents / 84 chunks / measured dimension 768 / 0 errors | 1818.979 |
| Ask, HTTP restart and MCP | PASS | 146.380 |
| Checks in the fresh copy | PASS | 122.561 |

Freshly created environments, with package caches allowed. Python 3.12.3, uv 0.13.6,
Node 24.11.1/npm 11.6.2, Ollama 0.40.13; digests of both models unchanged. New generation
`gen_a6b135c098b1460f8e09462bfb427bd9`, the only one in that copy; lock SHA256s identical to the
repository's.

A single `/ask` POST: HTTP 200, `answered`, "Brisal 0.4 requires Python 3.12 and SQLite 3.35
or later.", `elapsed_ms=78673`; exact source `09-demo-questions.md`, "Answerable questions",
lines 8–12. It is the public reference table, not a blind test nor an installation citation.
After closing the first process, another API process recovered the same full document and
vector hits; an independent MCP client initialized, listed 3 tools/10 documents, read the
original text and searched. IDs/texts/lines validated against the 84 chunks regenerated
offline; all archived inputs/locks remained identical.

Checks: Ruff 52 files, **1171 pytest PASS** in 112.76s, **337 existing legacy Chroma config
warnings visible**, ESLint, **70 Node PASS/0 skips**, typecheck and Vite 8.3.5 build/178 modules.

The same limits apply as for the earlier run below: not an evaluation, not a holdout, no
GPU/UI/interactive-host/remote-CI certification.

### Earlier result, 15 November 2026 (Spanish corpus, historical)


Corrected run **19:08:28.098296–19:48:53.282171 UTC**, base `e9329da` and overlay
`scripts/verify_clean.py` SHA256
`870e6171baa5b85168d56f3a9e72b5a21bdb588c43ce7c4f2b7c8eba10c0d412`.
Cancelling the supervision session did not stop the runner: **the same run** was
inspected and resumed, without launching another or repeating `/ask`.

| Phase | Result | Seconds |
| --- | --- | ---: |
| Install locked backend | PASS | 0.165 |
| Install locked frontend | PASS | 2.773 |
| Doctor | PASS | 0.666 |
| Index | PASS, 10 documents / 87 chunks / measured dimension 768 / 0 errors | 2133.720 |
| Ask, HTTP restart and MCP | PASS | 158.170 |
| Checks in the fresh copy | PASS | 129.460 |

Freshly created environments, with package caches allowed. Python 3.12.3,
uv 0.13.6, Node 24.11.1/npm 11.6.2, Ollama 0.40.13; digests of both models unchanged.
New generation `gen_bd8408c7a17644b695a4c34b1d5fd095`, the only one in that copy.

A single `/ask` POST: HTTP 200, `answered`, "Brisal 0.4 necesita Python 3.12 y
SQLite >= 3.35" (the answer is in Spanish because the corpus and question were),
`elapsed_ms=89973`; exact source `09-demo-questions.md`,
"Preguntas respondibles" (answerable questions), lines 8–12. It is the public reference
table, not a blind test nor an invented installation citation. After closing the first
process, another API process recovered the same full document and 4 vector hits; an
independent MCP client initialized, listed 3 tools/10 documents, read the original text
and searched 4 real hits. IDs/texts/lines validated against the 87 chunks regenerated
offline; ACTIVE was kept and all archived inputs/locks remained identical.

Checks: Ruff 52 files, **1165 pytest PASS** in 119.02s, **337 existing legacy Chroma
config warnings visible**, ESLint, **70 Node PASS/0 skips**, typecheck and
Vite 8.3.5 build/178 modules. The **17 harness unit tests** and Ruff on its two
scripts also passed outside that copy; they are not presented as inference.

First attempt: it was stopped during indexing, before `/ask`, to fix confirmed
harness findings (TIME_WAIT port and checkpoint on errors).
The `failed` report/staging/logs were kept; there were partial embeddings, not a
discarded LLM answer. That copy was not reused nor was the active run's overlay
modified. The original index was not rebuilt: its ACTIVE and two
manifests keep the earlier hashes; that does not claim an audit of every byte
of all of Chroma's operational files.

This task does not rerun the reserved split, does not modify the metrics or
failures of [08.4](../evals/final-results.md), does not repair the optional capture helper
nor certify UI, GPU, interactive MCP host, remote CI, universal security or
exhaustive licenses. The already-known public question is not a holdout.
