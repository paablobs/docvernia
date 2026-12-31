# Task 10.5 — Phase 10 result (2026-12-31)

The 14 reserved questions of [`quality-questions.jsonl`](quality-questions.jsonl) were run
**once**, with the configuration chosen on the development questions. Nothing was changed after
seeing the result.

Configuration: context 8192, top-k 8, chunks 1000/1200/150, original prompt, Ollama 0.40.13,
Qwen3.5-9B Q4_K_M and `embeddinggemma-2:270m`, temperature 0. Dataset SHA256 `4bfb9ff7…`;
private report SHA256 `006f0d72…`.

| Metric | Development, start (10.1) | Development, final (10.3) | **Reserved (10.5)** |
| --- | ---: | ---: | ---: |
| Correct and supported answers (assistant's reading) | 4/10 | 9/10 | **7/10** |
| Facts retrieved | 11/21 | 20/21 | **18/19** |
| Facts admitted into the context | 11/21 | 20/21 | **15/19** |
| False abstentions | 3/10 | 0/10 | **2/10** |
| Correct abstentions | 3/4 | 4/4 | **4/4** |
| Errors | 1 | 0 | **0** |
| Latency p50 / p95 | 7.8 s / 11.1 s | 9.2 s / 11.0 s | **7.8 s / 9.2 s** |

The reserved result is the one to quote: the development figures were used to choose the
configuration, so they are optimistic. The initial configuration was not run on the reserved
questions, so this table does not measure the improvement on them.

## Reserved answers (assistant's reading)

| Case | Facts admitted | Answer |
| --- | ---: | --- |
| qres-01 | 1/2 | **Fails:** right levels, says the default is not stated |
| qres-02 | 2/2 | Correct: host only 127.0.0.1, port 1024–65535 |
| qres-03 | 0/2 | **Fails:** false abstention |
| qres-04 | 2/2 | Correct: increasing ID, `next_after` null |
| qres-05 | 2/2 | Correct: 200 unchanged, cannot be reopened |
| qres-06 | 2/2 | Correct: one transaction, rolls back |
| qres-07 | 2/2 | Correct: new empty directory, `storage.database` |
| qres-08 | 2/2 | Correct: `CONFIG_INVALID` on stderr, exit code 2 |
| qres-09 | 0/1 | **Fails:** false abstention |
| qres-10 | 2/2 | Correct: match the code, `request_id` links the log |
| qres-11 to qres-14 | — | Correct abstentions |

## Remaining failures

- **qres-01:** gives the accepted log levels but says the default is "not explicitly stated". It
  is `INFO`. The passage was retrieved but did not fit in the context.
- **qres-03:** abstains on repeated creation requests. Its passage was also retrieved and left out.
- **qres-09:** abstains on the meaning of 503. The row of the error table was not retrieved.
- From development: **qdev-06** invents "400 BAD_REQUEST" when the evidence for 415 is missing.

Every question whose evidence was fully admitted was answered correctly, in both splits (9 of 9
and 7 of 7). The four failures above abstain or state something false although the
documentation has the answer; a valid citation does not prove an answer.

## Limits

- Ten answerable questions and one run: 7/10 is compatible with a wide range of true rates.
- Questions and gold were written by the assistant, knowing the corpus. It is not a blind
  benchmark, and the answers were read by the assistant, not by a person.
- The corpus has ten short documents. Larger ones may behave differently.
- `qwen3:4b`, the code default, was not evaluated in this phase beyond three questions.
- Both splits have now been seen. Further tuning needs new reserved questions.

Any later work would start with the text that is retrieved but does not fit (qres-01 and
qres-03). It is not part of this phase and needs authorization.

Steps: [10.1](quality-baseline.md), [10.2](context-8192.md), [10.3](larger-chunks.md),
[10.4](complete-answers.md).
