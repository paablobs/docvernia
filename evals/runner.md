# Reproducible runner — 08.2

From Ubuntu/WSL, checkout `/home/pablo/docvernia` with the dependencies already
synced. It does not install Ollama, models, drivers or additional dependencies.
It does not start the API/MCP nor rebuild the index.

## Commands

Without GPU, Ollama or real queries (this is also the default mode):

```bash
cd /home/pablo/docvernia
uv run --project backend --locked --offline python -m docvernia.evaluation --fixtures
```

Five **synthetic** scenarios, NOT predictions for the twenty questions. They include
a deliberate timeout and a citation of an existing document that was not admitted:
`errors: 1` is expected, not an Ollama measurement. The latencies are fixture
values, **not benchmarks**. The command prints only path/status/error count.
Validation with blocked sockets and capture/metrics tests:

```bash
uv run --project backend --locked --offline pytest -q backend/tests/test_evaluation.py
```

Real opt-in: uses the existing index and local models, only **one DEVELOPMENT
case**, in dataset order, without warm-up nor favorable sampling/selection:

```bash
uv run --project backend --locked --offline python -m docvernia.evaluation \
  --real --split development --limit 1
```

`--offline` prevents resolving/downloading packages with uv; it does not turn inference
into a simulated offline one: this mode contacts the configured loopback Ollama. `--limit`
accepts 1…10; omitted, it processes the ten of the split. There are no HTTP retries, no
parameter changes and no loop to obtain a good answer. The two validation attempts
already defined in AnswerService are kept; they are not a new retry.
The 120 s per-phase timeout is the one configured in Settings, **not a global
deadline**. Cancelling does not prove that an inference already sent to the server finishes.

### Development top-k (08.3)

The runner now respects Settings' `RETRIEVAL_TOP_K` both in the real call
and in `metadata.params.top_k` (default 8 since 10.2, range 1…20). Before, it was fixed at 4
in both places. For a deliberate comparison, without changing `.env` nor the
service values:

```bash
RETRIEVAL_TOP_K=2 uv run --project backend --locked --offline \
  python -m docvernia.evaluation --real --split development
```

The scoring keeps its name/window **first four chunks** and document deduplication:
with k=2 it only has up to two, does not retrieve others to fill in
nor call them hit@2. Compare counts and budget/coverage as well as the aggregate.
Each process/file identifies its configuration; do not mix rows from runs nor
retry to select a favorable result. Decisions in `tuning.md`.

The `evaluation` selector additionally requires the deliberate flag `--allow-reserved`;
without it, it is rejected before contacting Ollama. During 08.2/08.3 it was not authorized.
In 08.4 it was run only once with frozen parameters: [results](final-results.md)
and the [global review confirmation communicated by the user](human-review.md),
received 2026-11-15 UTC to close 08.4; per-row human judgments are not invented.
Do not repeat to improve metrics
nor use its ten cases to tune. Validating the structure/sources
of the twenty records does not run their questions. References, expected status, gold IDs,
evidence or abstention reasons never pass to the answering path: only
`question` and the configured top-k. `questions.jsonl` and its partition are not changed. (By default the runner loads `evals/questions.jsonl` against the configured corpus; the frozen Spanish pair in `evals/frozen/` is replayed only by `evals/verify_final.py`.)

## What is observed and scored

An **internal, per-call, in-memory** hook in AnswerService keeps the
candidates of the same retrieval and the fragments actually admitted by
build_context, plus fingerprint/generation/manifest. The public `ask(query, top_k)`,
Answer, HTTP and MCP do not change. There is no second search, global monkeypatch nor
callback with access to the gold. A context failure keeps candidates; a generation
failure keeps candidates and context. An observer failure has code
`EVAL_OBSERVER_FAILED`, it is not disguised as a model timeout/abstention.

- **Document hit@4 and MRR@4:** answerable only. Take the first
  FOUR CHUNKS returned, then deduplicate document_id keeping order;
  do not search further to complete four documents. `[A,A,B,C]` gives B rank 2.
  Any document in `expected_document_ids` is a valid OR alternative;
  hit=1 if there is any and reciprocal rank=1/first rank. Never search for paths inside
  the prose nor confuse used citations with retrieval candidates.
- If retrieval fails, the raw values per case are `null` and coverage is reported.
  `*_failure_penalized` aggregates contribute zero for that failure, with the denominator of
  ALL the answerable attempted. If only generation fails, the retrieved hit/MRR
  is still measurable. In a complete run, attempted equals
  selected. An interrupted report declares selected/completed/unattempted and its
  partial summary is not comparable with a complete evaluation.
- **Citation validity:** valid/total of RETURNED citations and the number of answered with
  all their citations valid. The complete SearchHit (ID, document, path,
  section, lines, text and score) is compared against the admitted context of that call;
  duplicates earn no credit. An existing but excluded citation, or altered
  metadata/text, is invalid. Zero citations gives a `null` ratio, not 100%.
  Production already rejects foreign IDs: this metric describes an enforced
  structural property, **not entailment/completeness/truthfulness**, and does not count
  invalid intermediate attempts as accepted citations. Validation errors
  are still recorded as errors, not as proof of zero hallucinations.
- **Abstention:** valid predicted insufficiencies / all negatives attempted.
  Errors are not predictions nor correct abstentions. False abstentions on
  positives and a separate `expected_status_accuracy` are also reported; matching
  on status does not verify factual content.
- **Latency:** monotonic clock around the attempted pipeline, also on
  error; `Answer.elapsed_ms` is kept separate. N/mean/p50/p95 separately for
  all, successes and errors. p50=median; p95=nearest rank `ceil(.95*n)`. Empty
  denominators are `null`, never NaN. The fixtures identify synthetic latency.

There is no new score threshold, calibration, prompt search nor chunking
adjustments in the runner. The original 08.2 measurement and the final 08.4 one use k=4;
since 08.3 the real parameter and its metadata respect Settings, as explained above. The condition of the
inspected model/template and the 04.3 context reserves remain in force. Sufficient
answers or existing citations do not prove quality: the two real semantic FAILs of
04.4 remain declared and the human review of claims corresponds to 08.4.

## Report, provenance and privacy

By default it writes a new file `evals/reports/run-<uuid>.json`. You can
indicate `--output /path/new-report.json`. It **refuses to overwrite** any existing
file, and refuses destinations inside the corpus or index. The output directory
must be trusted; it is not a sandbox against a hostile owner who
replaces files concurrently.

Each finished case is published with tempfile+fsync+atomic replace and mode 0600;
the initial publication is exclusive. An initial checkpoint and `running/completed/interrupted`
states, selected/unattempted IDs and counts are kept.
An interruption stops the traversal without fabricating the remaining answers; it does not make
an additional post-metadata query. The summary is recomputable with
`docvernia.evaluation.summarize(report['rows'])`. Recovery after an electrical
filesystem failure is not promised, nor determinism of the model's times/outputs.

The JSON includes per question the status/document gold and reference FOR REVIEW,
candidates, admitted context/exclusions/budget, answer or error code,
latency and metrics. The gold is in the scoring/report, **not in the prompt**.
It includes report/scoring version, dataset/schema/corpus hashes, split/limit and
IDs actually selected, Git revision/dirty/diff and source hashes
(even modules not yet tracked), Python/dependencies, generation options,
prompt/schema identities and effective parameters. A seed is not invented:
the factory sets none and `null` is recorded.

In real mode metadata is observed BEFORE/AFTER: Ollama version, current selected
digests, ACTIVE/manifest and its persisted embedding identity/dimension,
chunking and source fingerprint. These are observations, not an attestation of the
exact instant of inference. Changes/incompleteness or a different fingerprint/generation
produce `provenance_comparable: false` and reasons; data and errors are retained,
but do not use their metrics as a comparable evaluation. A metadata error is not
turned into an invented model/dimension.

**The report may contain private questions and full private documentation**. The default
path is ignored by Git and the file is 0600; do not upload it automatically.
Keep it locally if you want to reproduce/review a run. Errors
are stored by safe code, not provider messages/traces. Exit code 0
means report written, **not quality targets approved**; 2 is a
configuration/data/destination error and 130 a cancellation with a checkpoint once it has started.

The small public corpus/demo and the question families already seen are NOT a blind
holdout. Do not relabel after observing results, filter failures nor present
a repetition as the first reserved evaluation. The 08.2 check uses
only `dev-01`, does not authorize running the final evaluation, 08.3 tuning nor publishing
metrics as general quality.

## Infrastructure observation 2026-11-14

Earlier real command, from `/tmp` with the absolute project: only `dev-01`,
Ollama 0.40.13/existing models, answered/0 errors, four chunks retrieved and
two admitted. Expected document at rank 1, hit 1/RR 1; one returned citation identical
to the admitted fragment (1/1 structural validity). Pipeline latency 33482.651 ms,
estimated budget 3878/4096. There were no negatives, so abstention_accuracy=null,
**not 100%**. The rest was not run to improve this result in 08.2.

The full JSON stays local/ignored at
`evals/reports/08.2-real-development-smoke.json`; it includes hashes of the sources
actually executed. Afterwards the cancellation guards (including
finalization) and the identity of complete/unambiguous models were reinforced; they do not change
the question, the answering path nor the parameters, and have offline regressions.
The checkpoint stays non-comparable while the post observation is missing.
ACTIVE/two manifests/model names-digests were
kept, empty ps before/after; no reindexing nor reserved query. This is not
a quality evaluation nor does it resolve the 04.4 FAILs.

Final confirmation after those guards, **same dev-01**, without selecting a more favorable
question nor modifying generation: 17:51:00–17:51:33 UTC, 0 errors/answered,
4 candidates/2 admitted, rank 1/hit 1/RR 1/valid citation 1/1, budget 3878, latency
31269.989 ms; negatives 0/abstention null. Ignored report
`evals/reports/08.2-real-development-smoke-final.json`, stable metadata and
`provenance_comparable: true`. Both runs and their hashes/revisions are kept,
the best is not picked nor are they used as a performance comparison. Index/models
unchanged and empty ps before/after, no evaluation question run.
