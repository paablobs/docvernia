# Less restrictive prompt (2026-12-31)

**Decision:** not adopted. The product keeps "Use one short factual sentence and the smallest
supporting set of exact included chunk_ids."

The variant replaced that instruction with "Answer every part of the question completely but
concisely, using the smallest supporting set of exact included chunk_ids." One wording was tried,
once, on the same 14 development questions, models and index as [the chunk-size comparison](larger-chunks.md). The
reserved split was not run.

| Metric | Current prompt | Variant |
| --- | ---: | ---: |
| Correct and supported answers (read by an AI assistant) | 9/10 | 9/10 |
| Questions with an omitted fact | 0/10 | 1/10 |
| Answers with an unsupported claim | 1 | 1 |
| False abstentions | 0/10 | 0/10 |
| Correct abstentions | 4/4 | 4/4 |
| Errors | 0 | 0 |
| Mean answer length | 149 characters | 202 characters |
| Latency p50 / p95 | 9.2 s / 11.0 s | 8.7 s / 15.3 s |

The rule written before the run required more correct answers, or the same number with fewer
omissions. The variant gives neither, so the prompt was restored.

## The one difference that matters

Both fail qdev-06, whose second fact (415 `UNSUPPORTED_MEDIA_TYPE`) is not in the admitted text:

- The current prompt invents "400 BAD_REQUEST".
- The variant says that the documentation does not specify the code. That is false, but it
  tells the reader something is missing, so it is arguably less harmful.

The omissions that motivated this test, qdev-05 and qdev-08, had already been fixed by the larger
chunks. One case is not enough to change the prompt against the rule; the inventing of a missing
fact remains a known failure.
