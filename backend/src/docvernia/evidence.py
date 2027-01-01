"""Evidence coverage: did the text that supports the answer reach the model?

Gold never enters the answering path: observations are scored after each case. Coverage is
measured on source positions, not chunk IDs, so it survives a change of chunk size.
"""

from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from docvernia.evaluation import EvaluationError, _json, digest, ratio

EVIDENCE_VERSION = "source-span-coverage-v1"
DATASET = "evals/quality-questions.jsonl"


class _Gold(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)


class Support(_Gold):
    path: str = Field(pattern=r"^[0-9]{2}-[a-z-]+\.md$")
    quote: str = Field(min_length=1)


class Fact(_Gold):
    """One required claim; ANY of its supports is enough on its own."""

    claim: str = Field(min_length=1)
    supports: tuple[Support, ...] = Field(min_length=1)


class QualityCase(_Gold):
    id: str = Field(pattern=r"^q(dev|res)-[0-9]{2}$")
    split: Literal["development", "evaluation"]
    question: str = Field(min_length=1, max_length=2000)
    expected_status: Literal["answered", "insufficient_evidence"]
    reference_answer: str | None
    facts: tuple[Fact, ...]
    corpus_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")

    @model_validator(mode="after")
    def correspondence(self):
        if self.id[:4] != ("qdev" if self.split == "development" else "qres"):
            raise ValueError("Invalid split")
        answered = self.expected_status == "answered"
        if bool(self.facts) is not answered or bool(self.reference_answer) is not answered:
            raise ValueError("Facts and reference answer belong to answerable cases only")
        return self


def load_quality_cases(path: Path, settings) -> tuple[list[QualityCase], dict, dict[str, str]]:
    from docvernia.corpus import read_corpus
    from docvernia.manifest import corpus_fingerprint

    if path.stat().st_size > 1048576:
        raise EvaluationError("EVAL_DATASET_SIZE")
    raw = path.read_bytes()
    cases = []
    for line in raw.decode("utf-8", errors="strict").splitlines():
        _json(line)
        cases.append(QualityCase.model_validate_json(line))
    if len({c.id for c in cases}) != len(cases) or len({c.question for c in cases}) != len(cases):
        raise EvaluationError("EVAL_DATASET_COUNTS")
    for split in ("development", "evaluation"):
        statuses = {c.expected_status for c in cases if c.split == split}
        if statuses != {"answered", "insufficient_evidence"}:
            raise EvaluationError("EVAL_SPLIT_COUNTS")
    documents = read_corpus(settings).documents
    fingerprint = corpus_fingerprint(documents)
    sources = {d.path: d.text for d in documents}
    for case in cases:
        if case.corpus_fingerprint != fingerprint:
            raise EvaluationError("EVAL_CORPUS_CHANGED")
        for support in (s for fact in case.facts for s in fact.supports):
            # Exactly once: a repeated quote would not identify a position.
            if sources.get(support.path, "").count(support.quote) != 1:
                raise EvaluationError("EVAL_EVIDENCE")
    identity = {
        "name": path.name,
        "sha256": digest(raw),
        "evidence_module_sha256": digest(Path(__file__).read_bytes()),
        "evidence_version": EVIDENCE_VERSION,
        "corpus_fingerprint": fingerprint,
    }
    return cases, identity, sources


def runner_input(case: QualityCase) -> dict:
    paths = dict.fromkeys(s.path for fact in case.facts for s in fact.supports)
    return {
        "id": case.id,
        "question": case.question,
        "expected_status": case.expected_status,
        "expected_document_ids": ["doc_" + digest(p.encode()) for p in paths],
        "reference_answer": case.reference_answer,
    }


def _covered(support: Support, chunks: Sequence[Mapping], sources: Mapping[str, str]) -> bool:
    """Whether the chunks jointly contain the quote; whitespace may fall between two of them."""
    source = sources[support.path]
    start = source.index(support.quote)
    missing = {i for i, c in enumerate(support.quote, start) if not c.isspace()}
    for chunk in chunks:
        if chunk["path"] != support.path:
            continue
        if source.count(chunk["text"]) != 1:
            raise EvaluationError("EVAL_CHUNK_POSITION")
        offset = source.index(chunk["text"])
        missing.difference_update(range(offset, offset + len(chunk["text"])))
    return not missing


def score_evidence(case: QualityCase, observation: Mapping, sources: Mapping[str, str]) -> dict:
    """None means the stage was not observed, never that the evidence was absent."""

    def stage(name: str) -> list[bool] | None:
        chunks = observation.get(name)
        if chunks is None:
            return None
        return [any(_covered(s, chunks, sources) for s in fact.supports) for fact in case.facts]

    return {"facts": len(case.facts), "retrieved": stage("hits"), "admitted": stage("fragments")}


def scoring_executor(
    execute: Callable[[str], dict], cases: Sequence[QualityCase], sources: Mapping[str, str]
) -> Callable[[str], dict]:
    by_question = {case.question: case for case in cases}

    def run(question: str) -> dict:
        result = execute(question)  # Only the question crosses into the product.
        case = by_question[question]
        return {**result, "evidence": score_evidence(case, result["observation"], sources)}

    return run


def summarize_evidence(rows: Sequence[Mapping]) -> dict:
    """Unobserved stages count as failures and are also reported separately."""
    rows = [r for r in rows if r["expected_status"] == "answered"]
    facts = sum(r["evidence"]["facts"] for r in rows)
    summary: dict = {
        "version": EVIDENCE_VERSION,
        "scope": "attempted_cases_only; incomplete reports are not comparable",
        "answerable": len(rows),
        "facts": facts,
    }
    for stage in ("retrieved", "admitted"):
        seen = [r["evidence"][stage] for r in rows if r["evidence"][stage] is not None]
        found, complete = sum(map(sum, seen)), sum(map(all, seen))
        summary[stage] = {
            "observed_cases": len(seen),
            "facts": found,
            "fact_ratio": ratio(found, facts),
            "complete_cases": complete,
            "complete_case_ratio": ratio(complete, len(rows)),
        }
    return summary
