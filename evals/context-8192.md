# Context 8192 and top-k 8 (2026-12-31)

**Decision:** the defaults change from context 4096 / top-k 4 to **8192 / 8**. Top-k was included
because [the baseline](quality-baseline.md) showed that context alone would admit no additional fact.
No reindexing is needed.

One run per option on the same 14 development questions, models and index as the baseline, without
retries. The reserved split was not run.

| Metric | 4096 / 4 (baseline) | 8192 / 6 | 8192 / 8 |
| --- | ---: | ---: | ---: |
| Facts admitted | 11/21 | 17/21 | 18/21 |
| Questions with complete evidence | 4/10 | 7/10 | 8/10 |
| Correct answers (read by an AI assistant) | 4/10 | 8/10 | 8/10 |
| Correct and supported by admitted text | 4/10 | 7/10 | 8/10 |
| False abstentions | 3/10 | 0/10 | 0/10 |
| Correct abstentions | 3/4 | 3/4 | 4/4 |
| Errors (`LLM_INVALID_RESPONSE`) | 1 | 1 | 0 |
| Latency p50 | 7.8 s | 7.8 s | 7.9 s |
| Latency p95 | 11.1 s | 10.1 s | 10.6 s |

## Choice

The rule was written before the runs: more correct answers without more unsupported claims and,
on a tie, top-k 6. Both options answer the same eight questions correctly, and 6 was selected at
first. Checking the fragments then showed that it was not a tie: with top-k 6, qdev-09 answers
"201" although none of its admitted fragments contains that status. It is right but unsupported.
With top-k 8 the supporting passage is admitted. Top-k 8 also avoids the format error in qdev-12.

The cost is less room: top-k 8 uses up to 7591 of the 8192 budgeted units, against 6508 with 6,
so longer questions leave out the last fragments sooner.

## Remaining failures, the same in both options

- **qdev-05:** explains how the log path is resolved but omits `var/brisal.log`, which is not
  retrieved.
- **qdev-08:** says no exit code is documented; it is 2. Two of its three facts are not retrieved.
  This is an unsupported claim, not only an omission.

## GPU

Observed during the runs, not part of the reports: `ollama ps` reported 100% GPU at context 8192 for both models: 5.5 GB for Qwen3.5-9B and 3.9 GB
for the default `qwen3:4b`. Total GPU memory peaked at 6.4 GB of 8 GB, other programs included.

`qwen3:4b` was only checked for memory and on three questions: two were correct, but it answered
7311 for the default port although the evidence was admitted. The improvement above was measured
with Qwen3.5-9B and must not be assumed for the default model.

## Reproduce

```bash
LLM_CONTEXT_SIZE=8192 RETRIEVAL_TOP_K=8 uv run --locked --offline --project backend \
  python -m docvernia.evaluation --real --dataset quality --split development
```

Limits: ten answerable questions, one run each, questions written knowing the corpus, and answers
read by an AI assistant rather than a person.
