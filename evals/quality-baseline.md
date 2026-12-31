# Task 10.1 — Evidence baseline (2026-12-31)

Did the text that supports each answer reach the model? The set is
[`quality-questions.jsonl`](quality-questions.jsonl): 28 questions, 14 per split (10 answerable
and 4 unsupported). Each answerable question lists its required facts and the exact passages that
support them; any one passage is enough for a fact. It is not a blind benchmark: questions and
gold were written knowing the corpus. They were reviewed and frozen before the run.

- **Retrieved:** the passage is covered by the four search results.
- **Admitted:** it is covered by the fragments that fit into the context.

Coverage is measured on source positions, so results remain comparable if chunk size changes.

## Run

One development run, no retries or tuning; the reserved split was not run. Ollama 0.40.13,
Qwen3.5-9B Q4_K_M (text only, local name `diario`) and `embeddinggemma-2:270m` with retrieval
prompts; top-k 4, chunks 350/400/50, context 4096, output 512, temperature 0. These models come
from the private `.env`; they are not the code defaults. The working tree was uncommitted.
Dataset SHA256 `4bfb9ff7…`; private report SHA256 `c0ab1a1b…`.

```bash
uv run --locked --offline --project backend python -m docvernia.evaluation \
  --real --dataset quality --split development
```

| Metric | Result |
| --- | ---: |
| Right document in the first four chunks | 10/10 |
| Facts retrieved | 11/21 |
| Facts admitted | 11/21 |
| Questions with all their facts admitted | 4/10 |
| Expected status | 10/14 |
| False abstentions | 3/10 |
| Correct abstentions | 3/4 |
| Errors | 1 (`LLM_INVALID_RESPONSE`, qdev-12) |
| Latency p50 / p95 | 7.8 s / 11.1 s |

## Reading of the answers (assistant's, not a human review)

| Case | Facts admitted | Answer |
| --- | ---: | --- |
| qdev-01 | 0/1 | **Wrong:** says the default port is 7311; it is 7310 |
| qdev-02 | 2/2 | Correct |
| qdev-03 | 2/2 | Correct |
| qdev-04 | 2/2 | Correct |
| qdev-05 | 1/2 | Incomplete: omits `var/brisal.log` |
| qdev-06 | 1/2 | False abstention |
| qdev-07 | 2/2 | Correct |
| qdev-08 | 1/3 | Incomplete, and wrongly says no exit code is documented |
| qdev-09 | 0/3 | False abstention |
| qdev-10 | 0/2 | False abstention |

The four questions with complete evidence were answered correctly; none of the other six was.
"Right document" was 10/10 throughout, so that metric hides the problem.

## Where the evidence is lost

Offline diagnostic with real retrieval and `build_context`, but no answers generated:

| Context | Results searched | Mean fragments admitted | Facts admitted | Complete questions |
| ---: | ---: | ---: | ---: | ---: |
| 4096 | 4 | 2.0 | 11/21 | 4/10 |
| 4096 | 8 | 2.0 | 11/21 | 4/10 |
| 8192 | 4 | 4.0 | 11/21 | 4/10 |
| 8192 | 6 | 6.0 | 17/21 | 7/10 |
| 8192 | 8 | 8.0 | 18/21 | 8/10 |

Only two fragments fit at 4096, but in this run the two that were dropped held no missing fact.
**Raising the context alone (10.2 as written) would add no evidence here; it has to be combined
with a higher top-k.** Neither has been measured on real answers, and more fragments could also
distract the model. Ten questions are a small sample.
