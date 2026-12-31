# Task 10.3 — Larger chunks (2026-12-31)

**Decision:** the default chunk sizes change from 350/400/50 to **1000/1200/150** (target, maximum
and overlap, in UTF-8 bytes). **Existing indexes must be rebuilt** with `docvernia index`; until
then they fail with `INDEX_INCOMPATIBLE`.

One run on the same 14 development questions and models as [10.2](context-8192.md), with context
8192 and top-k 8. Only the chunk size changed. The reserved split was not run.

| Metric | 350/400/50 (10.2) | 1000/1200/150 |
| --- | ---: | ---: |
| Chunks in the index | 84 | 41 |
| Facts admitted | 18/21 | 20/21 |
| Questions with complete evidence | 8/10 | 9/10 |
| Correct and supported answers (assistant's reading) | 8/10 | 9/10 |
| Answers with an unsupported claim | 1 | 1 |
| Correct abstentions | 4/4 | 4/4 |
| Errors | 0 | 0 |
| Latency p50 / p95 | 7.9 s / 10.6 s | 9.2 s / 11.0 s |

The rule written before the run asked for more correct and supported answers without more
unsupported claims, errors or wrong statuses. It is met by one question.

## What changed

- **Fixed:** qdev-05 now names `var/brisal.log`, and qdev-08 gives the exit code and the recovery.
- **Regression:** qdev-06 was correct and now says that a missing `application/json` returns
  "400 BAD_REQUEST". The right code is 415. Neither "400 BAD_REQUEST" nor 415 is in the admitted
  text: the model invented it instead of abstaining.

Between five and eight of the eight results fit in the context; larger chunks leave some out.
A net gain of one question in ten is weak evidence, and one run cannot separate it from chance.

## Reproduce

```bash
uv run --locked --offline --project backend docvernia index
uv run --locked --offline --project backend python -m docvernia.evaluation \
  --real --dataset quality --split development
```

`evals/verify_final.py` now fixes the historical 350/400/50 explicitly.
