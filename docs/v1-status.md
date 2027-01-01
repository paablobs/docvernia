# v1 closure: delivery, tests and limits (09.5)

Review date: **2026-11-15 UTC**. A functional/documentation delivery of a
**local prototype**, not a certification of reliable answers nor a production-ready
version. The [plan](../DOCVERNIA_CODEX_PLAN.md) remains the only TODO;
[PROGRESS](../PROGRESS.md) keeps intent, execution, tests and commits.
This summary does not create another task list nor authorize additional work.

## What works and what it does not mean

Docvernia indexes a folder of UTF-8 Markdown, retrieves fragments and generates an
answer with sources through local Ollama. CLI, API and UI share services;
MCP offers reading/search over the same index, **not LLM generation**.
Persistence is checked with a new API instance and an independent MCP client.
There is no training, cloud fallback, automatic model download, conversation
history or file upload from the browser.

An `answered` response means it passed structural validation; a citation
with a real ID/text/lines **does not guarantee factual support**. Infrastructure,
retrieval and generation quality are evaluated separately.

## Review of the v1 definition

This table checks criteria against evidence; it does not duplicate the plan's TODO.
The linked documents are dated records: their "next task" phrases
reflect that moment, not the current state.

| Criterion | Real evidence and scope |
| --- | --- |
| Documented installation from locks | [README](../README.md) and [fresh copy 09.4](clean-install.md): new `.venv`/`node_modules`, isolated HOME/configs. Requires toolchain, existing Ollama/models; allows caches. Not a pristine OS. |
| Markdown, chunks and persistent index | [Architecture](architecture.md) and [record 09.4](clean-install-evidence.json): 10 fictitious documents, 84 chunks (English corpus, re-run 2026-11-16; the Spanish run had 87), measured dimension 768, 0 errors, new generation. |
| Answer with sources and abstention | [Demo](demo/evidence.json) (English re-run of 09.3; the original is [frozen](../evals/frozen/demo-evidence-es.json)): two real POSTs, a Python/SQLite answer with an exact source and an undocumented price with insufficiency/zero sources. Known public cases, not a blind benchmark. |
| Reopening without reindexing | [09.4](clean-install-evidence.json): close the API, another PID, same full document and real search; stable ACTIVE and a single generation. |
| Connected UI, states and sources | [Progress 06.3](../PROGRESS.md): historical browser tests and visual review; current Node tests. The optional 09.3 capture failed before `/ask`; there is no video/capture certifying the demo. The [UI image](demo.md#ui-image) replays the recorded answer. |
| MCP with a real client | [Guide](mcp-connection.md), demo and 09.4: official stdio SDK, three tools, ten documents, original text and semantic search. Does not certify the interactive VS Code/Copilot host. |
| Reproducible evaluation and review | [08.4](../evals/final-results.md): ten frozen cases, complete metrics/failures; [global user confirmation](../evals/human-review.md), without inventing per-row human verdicts. |
| Re-run on the English corpus | [English results](../evals/english-results.md): 2026-11-15, one run per split after translation; hit@4 7/7 and abstention 3/3 in both splits, 2 false abstentions in development; 1 false abstention and 2 `LLM_INVALID_RESPONSE` errors in evaluation. Not comparable with 08.4. |
| Checks without GPU/models and local integration | [CI](ci.md), harness tests and 09.4: lint/tests/typecheck/build; real integration separate. No remote Actions run was observed. |
| Sensitive data out of Git | Review of the versioned tree in 09.5: no `.env`, weights, indexes, environments, logs or private reports. The chosen evidence contains the public fictitious corpus; this is not an exhaustive audit of secrets/history. |
| Continuity and explicit problems | Plan and PROGRESS reconciled with Git; limitations below and manual publication in [its guide](publishing.md). The closure commit is local; no push/tag/release in 09.5. |

## Real tests kept, without repeating them

### Fresh installation 09.4

Run on the English corpus, **2026-11-16T00:00:52–00:35:46 UTC**, base
`d1a6a882b827e534793a5ecaab1a45b52529719f` plus harness overlay identified by
SHA256. [Public evidence](clean-install-evidence.json) and [protocol](clean-install.md). The
original Spanish-corpus run (2026-11-15, base `e9329da`, 87 chunks, indexing 2133.720 s,
`elapsed_ms=89973`, 1165 pytest) is kept in
[the frozen record](../evals/frozen/clean-install-evidence-es.json).

- Locks installed, `doctor`, indexing **1818.979 s** (about 30m19s), 84 chunks.
- **One `/ask` POST**, HTTP 200, `answered`, `elapsed_ms=78673`; citation from the public
  table `09-demo-questions.md`, lines 8–12, Python 3.12/SQLite>=3.35. The engine
  keeps up to two chats per validation; one POST does not demonstrate a single chat.
- Another API recovered the same document and four hits; an independent MCP client listed
  three tools/ten documents, read the exact text and returned four real hits.
- Archived inputs, locks, ACTIVE and model digests stable. The main index
  was not rebuilt; its metadata was compared, not every byte of
  Chroma's operational files.
- **1171 pytest PASS**, **70 Node PASS/0 skips**, Ruff/ESLint/typecheck/build;
  **337 existing legacy Chroma config warnings**, visible. Another **17 harness unit
  tests** passed outside that copy.
- First attempt stopped during indexing to fix the harness: `failed` report
  kept, partial embeddings, no `/ask` nor discarded answer.
  The same corrected run was resumed after the supervision cancellation; it was not
  repeated to pick a better answer.

### Final evaluation 08.4: uncorrected results

Single ten-case run, **2026-11-15T16:04:22.915138–16:09:46.853246 UTC**.
Small/public dataset, families seen and demo answers indexed: **not a blind
holdout**. [Original report](../evals/final-evaluation.json), 76984 bytes, SHA256
`ccc9b1411092cf73572ef40859ce1ad521f98d6476128158eb2b5ca57c1c024e`.

| Measure | Retained result |
| --- | --- |
| Document Hit@4, positives | 7/7 |
| MRR@4, positives | 6/7 ≈0.8571 |
| Mechanically valid citations | 8/8 in six answers; no entailment |
| Correct abstention, negatives | **2/3 ≈66.7 %, misses the indicative 80 % target** |
| False abstention | 1/7 positives (`eval-04`) |
| Errors | 1/10, `LLM_INVALID_RESPONSE` (`eval-05`); not an abstention |
| Status match | 7/10; **not factual accuracy** |
| Latency, ten attempts | Mean 31979.193 ms, p50 31039.781 ms, p95 44193.317 ms; not an SLA |

`eval-06` contradicts its source by claiming that full payloads are stored;
`eval-10` invents a 99.99 % SLA. They remain intact. The canary/injection failures
and the invented 0 RPS limit from [04.4](evidence-04.4.md) have not been resolved either.
The reserved split was not rerun, no prompt/model/gold was tuned and no answers were
replaced to close v1. The offline verifier says `human_review: NOT_VERIFIED`:
it checks consistency, **does not authenticate people** nor invalidate the global
human confirmation recorded earlier.

## Pending problems and usage boundary

Record of known problems, **not a new executable list nor authorization to
fix them**. Any further work requires a new request.

| Problem / unverified | Consequence and current precaution |
| --- | --- |
| Hallucinations, contradictions, omissions, injection and insufficient abstention | Read the original sources; do not use for critical decisions without human review. Validating JSON/IDs does not solve the problem. |
| Public questions / small contaminated sample | The metrics are not extrapolated to private corpora nor predict general accuracy. |
| High latency and keep_alive=0/batch 1 | Observed indexing ~35m33s and ask 09.4 ~90s; do not promise a real-time demo, performance or SLA. A per-phase timeout is not a global deadline. |
| Context 4096 (8192 since 10.2)/output 512 and UTF-8 bytes proxy 350/400/50 (1000/1200/150 since 10.3) | May exclude useful evidence; the budget is not a universal tokenizer measurement. |
| Optional browser helper: `Page.navigate` timeout and cleanup after a signal | 09.3 capture not available; the helper was not repaired in these tasks. Do not invent a capture nor claim a new browser suite. Cleanup after a signal was fixed on 2026-12-31 (PROGRESS section 53); the `Page.navigate` timeout was not. |
| Interactive MCP host, effective GPU and remote CI not observed/certified | The real SDK does not prove the editor; metadata/doctor do not prove GPU; publishing the workflow does not prove execution. Separate future verification. |
| Chroma warnings and historical npm finding | 337 legacy config warnings in 09.4; earlier audit: 10 moderate development vulnerabilities/0 production, **no new audit nor current security status**. No autofix/dependency upgrade was done. |
| No authentication/multi-user/queue/HA | Only numeric loopback and one cooperating AI resource per index. Host/Origin/CORS are not authentication nor OS isolation. Do not expose the API/UI to LAN/Internet. |
| Logs/terminal/reports/external host | Privacy of our own runtime does not guarantee zero third-party logs. An MCP host may send text to an external provider; review its policy and do not publish private data. |
| Non-uniform licenses | Own MIT does not cover third parties nor weights; Gemma has specific terms/policy. The [direct inventory](../THIRD_PARTY_NOTICES.md) is not a universal legal/transitive audit. |

## Verification of this documentation closure

The following commands are local checks without inference nor a new
installation; they require dependencies already installed from the locks. They do not
rerun the `--run` harness, the demo or the real evaluation:

```bash
UV_OFFLINE=true ./scripts/check.sh
uv run --locked --offline --project backend ruff check scripts/verify_clean.py scripts/test_verify_clean.py
uv run --locked --offline --project backend ruff format --check scripts/verify_clean.py scripts/test_verify_clean.py
uv run --locked --offline --project backend python evals/verify_final.py
```

New results of **09.5, 2026-11-15T20:30:20–20:32:14 UTC**: Ruff (52 files),
**1165 pytest PASS** in 103.02s with 337 existing Chroma warnings, ESLint,
**70 Node PASS/0 skips**, typecheck/build and **17 harness tests PASS** (1.213s).
Ruff of both scripts and the offline 08.4 verifier PASS with the original SHA and
`human_review: NOT_VERIFIED`, with no new evaluation. Documentation guards:
**62 links/anchors**, **22 Bash blocks**, **10 scenarios with simulated Git**
(rejecting an existing origin/URL with credentials, dirty tree, detached HEAD and
failed fetch, among others); no real publication was run. **122 protected versioned
files byte-identical** to 207ee3e and three JSON evidence files intact.

PROGRESS details commands and scope. This is documentation/software verification,
separate from the earlier real tests: it is not a new certification of Ollama,
GPU, UI, host, secrets in the whole history nor Actions.

## Delivery and next step

Installation/use: [README](../README.md). Architecture: [guide](architecture.md).
Demo and licenses: [script](demo.md), [MIT](../LICENSE),
[third parties/models](../THIRD_PARTY_NOTICES.md). Publication exclusively by the
user: [instructions](publishing.md), with a route for an existing origin and a route
for a new empty repo. Do not create a repo, change visibility/remotes, publish,
tag or deploy automatically.

**There is no next ID in this plan after closing 09.5.** The problems described are not
resolved by marking the documentation closure; new authorization is awaited.
