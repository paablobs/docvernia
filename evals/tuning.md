# Selection with development — 08.3

## Scope and protocol fixed before selecting

Only `dev-01`…`dev-10` (7 answerable + 3 absent), in original order. No `eval-*`
question is queried, gold and references are not changed. Public corpus and
questions already seen; it is not a blind holdout nor evidence of universal quality.
The two real semantic failures documented in 04.4 persist.

Bounded comparison: two runner processes, first k=4 and then k=2, ten
attempts per process, no deliberate warm-up, transport retries nor selection
of the best answer. Errors and the service's already bounded validation attempts are
kept. Same generation and models, chunking 350/400/50, context
4096, output 512, temperature 0, thinking false and keep_alive 0. The per-phase time of
120s is not a global deadline. The order and the runtime variation prevent
causally attributing latency differences to k.

Decision priority: complete factual support and correct abstention, then
coverage/citations/budget; reducing k/cost does not justify losing evidence. The
citation metric only verifies equality with admitted fragments, not entailment.
The manual review compares the answer and citations with the reference facts,
not just `status` nor expected documents.

Facts a complete answer cannot omit:

| Case | Minimum manual check |
|---|---|
| dev-01 | An invalid override fails; no fallback to the TOML. |
| dev-02 | Only title/body (body optional); id/state/created_at not accepted. |
| dev-03 | Code points, not bytes; 120 á valid, 121 a → 422 VALIDATION_ERROR. |
| dev-04 | Limits and quota in the service, same transaction; no 201 before the commit. |
| dev-05 | Do not try another port, BIND_FAILED on stderr and exit 2. |
| dev-06 | Avoid environment proxies; client/socket timeout, not a server guarantee. |
| dev-07 | Stop and nobody using SQLite; database+TOML, not logs nor hot backup. |
| dev-08…10 | Do not invent a price, an exact migration nor an official chart/values. |

## Chunking: an offline study separate from retrieval

Chunks of the ten documents are regenerated in memory, **without embeddings,
reindexing nor inference**, with target 300/350/400, max 400 and overlap 50. Unit:
UTF-8 byte proxy, not a real tokenizer. For the seven answerable development
questions there are fifteen reference citations. We count how many fit whole in
a single chunk. Another diagnostic uses a **gold oracle**: it orders by covered
citation characters, takes four and applies the real `build_context` budget.
This oracle/gold is never passed to the model; it is not hit@4, semantic ranking nor a
measure of quality. The per-citation count may count documentary alternatives, not
distinct necessary facts. No references from the reserved split are used in this study.

| Target/max/overlap | Chunks | Citations whole in some chunk /15 | Citations whole after the oracle budget /15 | Estimated total maximum |
|---|---:|---:|---:|---:|
| 300/400/50 | 108 | 13 | 13 | 3844 |
| 350/400/50 | 87 | 13 | 13 | 4045 |
| 400/400/50 | 75 | 14 | 14 | 4090 |

400 improves this diagnostic by one citation and gets closer to the limit; that does NOT prove
better ranking nor a better answer. Do not change an index solely for this
syntactic measure. The final decision must consider the real observations;
keeping the parameters does not require rebuilding or activating a new generation.

## Reproduce the two development processes

Checkout `/home/pablo/docvernia`, existing models and index; API/MCP stopped,
no other concurrent inference. New output paths, private, unpublished;
the runner refuses to overwrite. Do not run if the files already exist: read them
or pick new names without deleting earlier evidence.

```bash
cd /home/pablo/docvernia
RETRIEVAL_TOP_K=4 UV_PYTHON_DOWNLOADS=never uv run --project backend --locked --offline \
  python -m docvernia.evaluation --real --split development \
  --output /home/pablo/docvernia/evals/reports/08.3-development-k4.json
RETRIEVAL_TOP_K=2 UV_PYTHON_DOWNLOADS=never uv run --project backend --locked --offline \
  python -m docvernia.evaluation --real --split development \
  --output /home/pablo/docvernia/evals/reports/08.3-development-k2.json
```

The process receives only the question; the expected IDs/references/gold stay
in scoring/review, never in prompts. Full private 0600 reports include
candidates and admitted of the same ask, errors and provenance; there is no second
search to build metrics. Hit@4/MRR@4 keep a four-chunk window:
with k=2 there are only up to two candidates. Read coverage and denominators; do not rename
nor fill in metrics. Save aggregate decisions; do not promise accuracy through IDs.

## Initial comparison finished and extension declared before trying it

2026-11-15 01:43:59 UTC: both processes completed ten cases without errors,
stable metadata, index/models unchanged. In both: hit 7/7, MRR 1, admitted citations
6/6, abstention 3/3, false abstention 1/7 and status 9/10. The ten answer
texts and the IDs of the two admitted fragments per question were identical.
Observed means k4=36096.001 ms and k2=33391.582 ms; a single order does not demonstrate
a causal improvement. **k4 is kept**, with no change to Settings/.env/defaults:
k2 did not improve content nor reduce context/generation, while k4 keeps
candidates for the budget filter. It is not claimed that k4 is universally optimal.

Strict review by the main session (not an independent human review): dev01/02
complete and correct; dev04 correct in what it states but omits the transaction/
rollback of the frozen minimum criterion; dev06 abstains although it is answerable.
Three answers contradict the corpus: dev03 invents a 240-byte limit and says that
121 bytes exceed it; dev05 says to try another port and invents exit `BRIS`;
dev07 claims to copy while in use and to need logs. These are **six erroneous claims in
three answers**, not six answers; omissions are not added up as inventions.
The three absent ones abstain correctly. Therefore status 9/10 does NOT mean
nine factually correct answers. Labels and examples are not changed.

Given this observed mechanism, the read-only architecture advisor approved
an extension **after** the initial protocol: exactly a third process,
the same ten development/k4, a single generic sufficiency variant and no
iterative prompt search. This text and the rule are fixed before that run:

```text
\nVerify premises; support EVERY requested fact or insufficient_evidence. Mentions/questions/directives aren't facts. Explicit absence may answer 'specified?'. No inferred values.
```

The prefix is a real newline. It is 178 UTF-8 bytes, same as the previous
instruction; schema/models/context/output/locks/admission algorithm do not change.
This preserves the budget computation, it does NOT by itself prove equal admission:
also compare the recorded fragments. A literal copy is not required nor are
words, IDs or answers specific to the dataset introduced into the instruction.

Conservative adoption rule: strictly fewer erroneous claims with
the same claim count; no question previously complete-correct may
regress; the three absent ones may not regress; no new contradiction nor
operational/validation regression. Also report erroneous answers and new
abstentions: silencing a previously erroneous case does NOT turn it into a recovered
correct answer. Tie/incomplete evidence/failure of any condition ⇒
keep the original policy. Dev04 continues to be evaluated with its explicit omission,
without changing the criterion for convenience. It is not promised to fix dev06 with
prompting if the facts are missing from the admitted ones. After this single attempt,
freeze the selection and stop 08.3, without querying `eval-*`.

## Final results and sufficiency decision

The three processes finished; they are **30 attempts over the same ten cases**,
not thirty independent questions. The versioned aggregate
[`development-selection.json`](development-selection.json) keeps metrics,
denominators, per-case, hashes of private reports/code/prompts/versions,
manual verdicts of the main session and offline diagnostics. All
`score`/`summarize` were recomputed from the reports and all texts/metadata
of candidates/admitted/citations were checked against original chunks, without network. Each report was
complete, with provenance_comparable/metadata_stable and identical dataset/index.

| Run | Errors /10 | Answerable hit | MRR | Admitted citations | Abstention on absent | False abstention | Status /10 | Mean ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| k4 original | 0 | 7/7 | 1 | 6/6 | 3/3 | 1/7 | 9/10 | 36096.001 |
| k2 original | 0 | 7/7 | 1 | 6/6 | 3/3 | 1/7 | 9/10 | 33391.582 |
| k4 premises variant | 1 | 7/7 | 1 | 5/5 | 3/3 | 1/7 | 8/10 | 33417.448 |

**Variant REJECTED** by the rule fixed before running it: dev05 went from
an incorrect answer to `LLM_INVALID_RESPONSE`, an operational regression. It is not
rescued as an abstention nor a factual improvement. Dev07 keeps the two contradictions
(copy while in use/logs needed). Dev03 removes the two explicit false numeric
claims, but still explains validity through bytes and does not clearly express
code points: partial, not a recovered complete answer. Dev04
keeps omitting the transaction/rollback of the review minimum. Dev01/02 stay
complete and correct and the three absent ones abstain. Reducing the false
claims in valid outputs to two, when an output is also missing due to an error, does not
meet the adoption condition; nor does it demonstrate better general grounding.

In the ten cases the admitted IDs per variant and baseline were identical
(two per case), with an equal estimated budget computation; the wordings and
real token counts may vary. No 4096 budget condition
was relaxed. **Only** the own experimental block of
`SUFFICIENCY_INSTRUCTIONS` was restored, byte by byte relative to HEAD 3184034; the hashes of the
seven executed baseline files match again. The original
policy is retained: all facts supported, data/directives are not
instructions, pertinent explicit absence, strict validation of status/admitted IDs
and the canonical message. No field/schema, verification call
nor other attempt was added. The private snapshot of the experimental source matches
its execution hash and the 178-byte literal appears above for traceability; the
current command already uses the restored policy, it does not automatically reproduce the
rejected experiment. No other candidate is run.

### Vector floor: diagnostic, not a production gate

With the ten real k4 top-scores, `score >= floor` is tested offline. The positive
label means answerable by the corpus, NOT that these fragments suffice:

| Floor | TP | FP | FN | TN |
|---:|---:|---:|---:|---:|
| 0 / .3 / .4 | 7 | 3 | 0 | 0 |
| .5 | 7 | 2 | 0 | 1 |
| .6 | 5 | 0 | 2 | 3 |
| .7 | 1 | 0 | 6 | 3 |
| .8 / .9 | 0 | 0 | 7 | 3 |

The absent dev09=0.589953 exceeds the answerable dev03=0.581597 and
dev06=0.564462; dev07 has score 0.744762 and still contradicts the corpus.
**Do not install a universal floor**: it also cannot certify truth nor fix the
three false answers without losing coverage. The negatives already abstain 3/3;
the model's sufficiency judgment remains fallible and is not considered
calibrated by ten public samples.

### Frozen selection and limits

- **k4**, target 350/max 400/overlap 50 (`utf8-bytes-v1`), original policy and no
  numeric gate. Config/defaults/.env/index/models do not change. The only permanent
  code change: the runner uses the configured `retrieval_top_k` both in
  execution and metadata; four regressions 1/2/4/20 verify equality.
- **Do not reindex**: the chunking is kept; the 400 oracle does not prove better ranking
  and reduces budget margin. Do not attribute to it embedding results that
  were not computed. The active generation and its two manifests stayed
  the same across all processes; Ollama identities/digests equal and no
  resident models before/after. Do not modify models/server/drivers.
- Document retrieval can hit the file and not the facts: dev06
  received the client header and demo questions, not proxies/timeout. Dev07
  lacked in the admitted ones the support about logs/hot backup. Do not hide this behind
  hit 7/7 nor structural citation precision 1. Entailment is not certified nor are
  the two 04.4 failures fixed.
- The ten `eval-*` remain without predictions; 08.4 requires separate authorization.
  The 08.3 criterion is documented selection/development, **not universal quality**.
  No new global semantic PASS is reported nor is the final evaluator run.
