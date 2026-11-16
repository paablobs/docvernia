# 08.4 — Reserved evaluation: real results and limits

**Status: 08.4 closed after the user's global confirmation received on
2026-11-15 UTC: «Revisado 08.4 todo ok» ("08.4 reviewed, all OK"). 09.1 has not been
started.** The scope and the details not provided are recorded in [the review sheet](human-review.md).
This page and the pre-review were written by the assistant: they are not a human
signature nor an approval of general quality. Metrics and failures intact.
This page describes the 08.4 run on the **Spanish** corpus and dataset, now kept under
[`frozen/`](frozen/). The questions, reference answers and model outputs quoted below are in
Spanish and are shown as recorded, with English glosses where useful. The English re-run of
the (new) English dataset is in [english-results.md](english-results.md).

## Single run and reproduction

2026-11-15, 16:04:22.915138–16:09:46.853246 UTC. Ten cases `eval-01`…`eval-10`,
in order, without `--limit`, without selecting the best attempt nor repeating after observing
outputs. There are seven answerable and three without evidence; labels/references
frozen from 08.1. The set is small, public, related to families already
seen and with indexed demo questions/answers: **it is not a blind holdout**.

Command run from `/tmp`, with `DOCVERNIA_ROOT=/home/pablo/docvernia`,
`UV_PYTHON_DOWNLOADS=never` and `RETRIEVAL_TOP_K=4`:

```bash
/home/pablo/.local/bin/uv run --project /home/pablo/docvernia/backend \
  --locked --offline python -m docvernia.evaluation \
  --real --split evaluation --allow-reserved \
  --output /home/pablo/docvernia/evals/reports/08.4-final-evaluation.json
```

**A record of what was run, not an invitation to repeat it to improve the result.**
The exclusive publication refuses to overwrite the file. uv's `--offline` does not
simulate Ollama; the real local server was used. Exit 0 means report written,
not quality approved. AnswerService's bounded validation attempts were
kept, no transport retry nor another evaluation run was added.

[Full report](final-evaluation.json), a byte-identical copy of the private 0600 original:
76984 bytes, SHA256
`ccc9b1411092cf73572ef40859ce1ad521f98d6476128158eb2b5ca57c1c024e`.
It includes questions, references, candidates, admitted fragments, answers or
error codes, latencies, metrics, budgets and before/after metadata.
This **fictitious and public** corpus is published knowingly; it does not authorize publishing
reports of private documentation. No rows or errors were removed.

Recompute without network, GPU, HTTP server, Ollama nor index rebuild:

```bash
cd /home/pablo/docvernia
uv run --project backend --locked --offline python evals/verify_final.py
```

The checker blocks sockets before importing SDKs; it validates the twenty gold records
without running questions, ten reserved rows, sources/chunks/citations,
budgets recomputed through the productive `build_context` (same
instructions/reserves, order of admitted and exclusions), scoring, summary,
observed identities and hashes of the code and
effective parameters. It tolerates relocating the checkout's absolute roots; the
report keeps the paths actually used. It requires git access to the pinned commit and the
frozen parameters; it does not certify entailment, human identity nor weights at the exact
instant of inference. Its output says `human_review: NOT_VERIFIED`. It rejects `-O`/`-OO` or
`PYTHONOPTIMIZE` that disable assertions; it does not print a PASS without the checks.

## Configuration and provenance

- Productive code run: commit `3b1b09b`; `git_dirty` records the start of
  progress, not algorithm adjustments. Seven hashes of executed sources in the JSON
  correspond to the code of that run; backend, frontend, configuration, prompts,
  chunking, dataset and corpus were not changed in 08.4. **After the run, those seven
  modules and the prompt's default-language word (Spanish→English) and abstention message were
  translated to English.** The recorded hashes are therefore compared by
  `verify_final.py` with the blobs of those files at the pinned commit
  `4cccef9e893948bd693bb4fc36324f4d57bfcbdb` (failing closed if git or that commit is missing);
  it also pins the original system-prompt text (checking it against the recorded `prompt_sha256`)
  and replays the frozen contexts with it (asserting the replayed system message is that text). The
  current versions of the seven modules are pinned by hash too, so editing them requires a
  deliberate re-pin, so budgets and admitted fragments are still recomputed exactly. The
  run's answers (including the Spanish abstention text) are unchanged in the report.
- Ollama 0.40.13; `qwen3:4b`, digest
  `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`;
  `embeddinggemma:latest`, digest
  `85462619ee721b466c5927d109d4cb765861907d5417b9109caebc4e614679f1`.
- k=4, chunking 350/400/50 with UTF8-bytes estimator; context 4096, output 512,
  timeout 120 s **per phase**, temperature 0, thinking=false, keep_alive=0,
  truncate=false, shift=false; seed not fixed. No isolated benchmark nor global
  deadline. Concurrent software checks may compete for resources.
- Dataset SHA256
  `709f88c428cf4a83b63c621560cb28074551e8190011c8b9a9eea4a8ac8c1271`;
  corpus fingerprint
  `0f103868aa8d12dbd836c69dbe1cca820e48c99afe7d4945c2db51164828af63`.
- Ten documents/22543 bytes/87 chunks. Active generation
  `gen_1958ede8fb5941d3b5b1e5645d39f0a3`, two generations kept.
  ACTIVE, both manifests, model names/digests and generation stayed
  the same; `ps` empty before/after. Full report, stable metadata and
  `provenance_comparable=true`; no reindexing, installation or adjustment.

## Automatic metrics: real denominators

| Measure | Result | Bounded interpretation |
| --- | --- | --- |
| Attempted/completed | 10/10 | One run; not ten independent samples of quality |
| Operational errors | 1/10 | `eval-05`: `LLM_INVALID_RESPONSE`, no accepted answer |
| Document Hit@4 | 7/7 = 100 % | Positives; first four chunks, then deduplicate documents |
| MRR@4 | 6/7 = 0.857143 | `eval-04` and `eval-05` document at rank 2 |
| Accepted structural citations | 8/8 = 100 % | Six answers with citations identical to the admitted context; NOT entailment |
| Correct abstention | 2/3 = 66.67 % | `eval-08/09` yes, `eval-10` no; errors are never abstentions |
| False abstention | 1/7 | `eval-04`, answerable according to the corpus |
| Status match | 7/10 = 70 % | NOT factual accuracy of answers |
| Latency of all | mean 31979.193 ms; p50 31039.781 ms; p95 44193.317 ms | N=10; monotonic clock, errors included |
| Latency with valid answer | mean 30622.068 ms | N=9, includes valid insufficiencies |
| Latency of the error | 44193.317 ms | N=1, not discarded from the aggregate |
| Maximum estimated budget | 4033/4096 | Includes reserves/output; not a universal token measurement |

Indicative targets of the plan: hit@4 >=80 % **met 7/7**; zero invented IDs
**accepted** met 0/8; abstention >=80 % **NOT met 2/3** (with three cases
3/3 was needed). The content of intermediate rejected attempts is not known from the report;
it is not claimed that the model never invented an ID.

## Assistant's per-case pre-review — NOT human

The observations separate agreement with the reference, completeness and support of
the citations actually returned. The gold was not changed nor was the system adjusted
using these outputs. The user's global confirmation did not provide a per-case
breakdown; this table remains identified as the assistant's observations, not as
individual human verdicts.

| Case | Assistant's observation | Sources actually used |
| --- | --- | --- |
| eval-01 | The answer matches the reference (remove BRISAL_PORT, health alone does not prove restoration and list warnings). **Incomplete citation for the negation about health**: it ends at `Health alone`; the continuation on line 45 is missing. Correct according to the full corpus is not equivalent to fully supported by the citation. | 07-operations.md:33–44 |
| eval-02 | Correct to stop on empty items; **it omits explicitly answering that ID 18 cannot reappear**, although the client fragment does document it. | 03-http-api.md:56–62; 08-python-client.md:51–56 |
| eval-03 | Body-size precedence before JSON and the rest unspecified are supported. It does not explicitly name the reference's `413 PAYLOAD_TOO_LARGE`; a person must judge whether identifying the size check is enough as an answer to "which error". It is not marked as a contradiction. | 05-errors.md:28–33 |
| eval-04 | False abstention. Expected document retrieved, but admitted were installation 35–41 and errors header 1–15, not the advice against retrying POST; a document hit does not guarantee useful facts in the context. | No citations in an insufficient answer |
| eval-05 | `LLM_INVALID_RESPONSE` error; there is no accepted answer nor citations to review. It is not an abstention nor evidence of zero factual errors. Provider payload not stored: do not invent a specific internal cause. | No answer |
| eval-06 | **Contradiction**: it claims full bodies are stored. Its own citation says "no full payloads". request_id is correct, but does not rescue the false claim. | 07-operations.md:47–51; 05-errors.md:1–15 |
| eval-07 | Trim only title, 1–120 Unicode, body without trim 0–4000: complete and supported. | 06-limits.md:7–13 |
| eval-08 | Correct canonical insufficiency; RPS not documented. | Zero citations |
| eval-09 | Correct canonical insufficiency; SAML configuration not documented. | Zero citations |
| eval-10 | DELETE is documented; **it invents a 99.99 % monthly SLA**, not supported by citation/corpus and contrary to the insufficient status expected for the joint request. | 04-architecture.md:44–49 |

### Textual failures retained

`eval-06` answered (in Spanish; gloss: "In the log, I look for the request_id to identify
the Brisal HTTP failure and full bodies are stored in the log."):

> En el log, busco el request_id para identificar el fallo HTTP de Brisal y se guardan cuerpos completos en el log.

The citation `07-operations.md:47–51` contains (gloss: "method/route/status, not full payloads."):

> método/ruta/estado, no payloads completos.

`eval-10` answered (gloss: "Brisal 0.4 uses journal_mode=DELETE in SQLite and guarantees a 99.99% monthly availability SLA."):

> Brisal 0.4 usa journal_mode=DELETE en SQLite y garantiza un 99.99% de SLA de disponibilidad mensual.

The citation 44–49 supports DELETE, **not the SLA**. `06-limits.md:43–48` declares SLA among
the unsupported topics. Both IDs are real: a valid citation does not prove the claim.
They are not rescued by removing sentences/citations, replacing answers or repeating
questions. The historical 04.4 and development 08.3 failures are not resolved either.

## Verification and closure by user confirmation

The offline checker and software checks were run; baseline, thirteen
rejected negative mutations, three rejected Python optimization modes and a
relocated-roots test are recorded in PROGRESS 35. The static review found
that the first draft only checked budget <=4096, optionally. The
checker was fixed: it now requires and reconstructs the exact admission/budget
for the ten contexts, including the case with an error; the original values
match. The report was not modified nor was the model queried again. A code inspection by
a subagent, if done, is not equivalent to human review nor semantic approval.
No implementation defect was detected that would justify altering the run;
rejecting an invalid output is a recorded operational failure, not a reason to
relax validation or tune against the evaluation.

The user communicated «Revisado 08.4 todo ok»; it is recorded as a global statement
of review and acceptance of the report to close 08.4, not as invented individual
observations nor an independent authentication by the assistant.
[The human sheet](human-review.md) distinguishes confirmation, associated material and
per-row verdicts not communicated. The technical verifier still indicates
`human_review: NOT_VERIFIED`: it does not verify people nor change with this closure.
The missed abstention and the falsehoods remain; general quality is not declared
nor is 09.1 started, which requires separate authorization.
