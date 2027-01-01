# English corpus and dataset — real run (2026-11-15)

The project's sample corpus (`examples/docs/`) and manual dataset (`evals/questions.jsonl`)
were rewritten in English; the Spanish originals are kept in [`frozen/`](frozen/) and still
back the [frozen evaluation](final-results.md). This page records the one real run of the new
English dataset. **It is a re-baseline, not a continuation of it**: different corpus text,
different questions, different language of prompt/abstention message, and a single attempt per
case. Nothing was tuned, retried or selected after seeing outputs.

## What was run

- 2026-11-15, 23:15–23:38 UTC, working tree on top of
  `f830f89` (uncommitted when run), Ollama 0.40.13, `qwen3:4b` + `embeddinggemma`, defaults
  (top-k 4, chunking 350/400/50, context 4096, temperature 0).
- Index rebuilt for the English corpus: generation `gen_cae595a1…`, 10 documents / 84 chunks /
  dimension 768 / 0 errors (the Spanish corpus had 87 chunks).
- Dataset: sha256 `f7d3a117…`, corpus fingerprint `e85f5975…`, 20 cases (14 answerable / 6
  unsupported), split `development` 7+3 and `evaluation` 7+3. The evaluation split was run once
  with `--allow-reserved`; it is **not blind**: the same author wrote the corpus and the
  questions, and the questions were written against the known behaviour of the Spanish set.
- Private reports (`evals/reports/en-development.json`, `en-evaluation.json`, git-ignored,
  contain absolute paths): sha256 `d434a409…` and `c042352a…`.

## Aggregate results

| Metric | development (10) | evaluation (10) |
| --- | ---: | ---: |
| Hit@4 (answerable) | 7/7 | 7/7 |
| MRR@4 (failures penalised) | 1.000 | 0.857 |
| Valid citations / returned | 5/5 | 6/6 |
| Correct abstentions (unsupported) | 3/3 | 3/3 |
| False abstentions (answerable → insufficient) | 2 | 1 |
| Operational errors | 0 | 2 (`LLM_INVALID_RESPONSE`) |
| Expected-status accuracy | 8/10 | 7/10 |
| Latency p50 / p95 | 56.0 s / 66.9 s | 65.7 s / 92.6 s |

Retrieval found a correct document for every answerable question, and every unsupported
question was abstained from. The weak spots are the same kind as in the frozen evaluation: false abstentions
on answerable questions (dev-06, dev-07, eval-03) and the model failing to produce the strict
JSON reply (eval-04, eval-05).

## Quick read of the answered cases (by an AI assistant, not a human review)

Correct and consistent with the reference: dev-01, dev-02, eval-01, eval-06, eval-07 (and
dev-03, except it prints the literal text "\u00e9" instead of the character; dev-04 is right that the
service, not the schema, enforces both limits, but omits the single-transaction/rollback point).

Wrong or partly wrong despite valid citations:

- **dev-05**: says Brisal *does* try another port and gives exit code 1; the corpus says it does
  not change port and exits with code 2 (the answer's last sentence contradicts its first, and
  contains a garbled token).
- **eval-02**: opens with "Yes, ID 18 can come back"; the corpus says only IDs greater than 18
  are returned (the stop-paginating advice is correct).

As in the frozen evaluation, a valid citation shows the cited fragment exists; it does not show the answer is
faithful to it.

## Limits

- Ten cases per split; one run; no confidence interval. The numbers are descriptive.
- These results describe the English prompt and abstention message, with the earlier context,
  top-k and chunk size, and are not comparable to the frozen evaluation (different questions and corpus), although the failure
  patterns are similar.
- The same corpus also fed the [demo](../docs/demo.md) record and the
  [clean-install verification](../docs/clean-install.md) (2026-11-16, committed state `d1a6a88`).
  The questions are public.
- The evaluation was run on an uncommitted working tree on top of `f830f89` (the reports record
  `git_dirty: true`); the English corpus and dataset were committed afterwards in `d1a6a88`. The
  dataset sha256 and corpus fingerprint above tie the numbers to that data.
- The dataset is English only. The frozen Spanish dataset had 11 Spanish questions; Spanish
  queries and Spanish abstention are now only replayed offline by `evals/verify_final.py` and are
  not exercised against the live product by any current run.
