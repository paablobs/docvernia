import json
import os
import subprocess
import sys

import pytest

from docvernia import evaluation, evidence
from docvernia.chunking import chunk_document
from docvernia.config import Settings, project_root
from docvernia.corpus import read_corpus
from docvernia.evaluation import EvaluationError
from docvernia.evidence import (
    DATASET,
    Fact,
    QualityCase,
    Support,
    load_quality_cases,
    score_evidence,
    scoring_executor,
    summarize_evidence,
)

ROOT = project_root()
SOURCES = {"00-a.md": "alpha beta\ngamma delta epsilon", "01-b.md": "alpha is here"}


def case(*facts, status="answered"):
    return QualityCase(
        id="qdev-01",
        split="development",
        question="q",
        expected_status=status,
        reference_answer="r" if facts else None,
        facts=tuple(
            Fact(claim="c", supports=tuple(Support(path=p, quote=q) for p, q in supports))
            for supports in facts
        ),
        corpus_fingerprint="a" * 64,
    )


def chunk(path, text):
    return {"path": path, "text": text}


def test_retrieved_and_admitted_are_scored_separately():
    gold = case([("00-a.md", "beta\ngamma")], [("00-a.md", "epsilon")])
    whole = chunk("00-a.md", "alpha beta\ngamma")
    observation = {"hits": [whole, chunk("00-a.md", "delta epsilon")], "fragments": [whole]}
    assert score_evidence(gold, observation, SOURCES) == {
        "facts": 2,
        "retrieved": [True, True],
        "admitted": [True, False],
    }


def test_quote_split_between_chunks_counts_only_when_both_are_present():
    gold = case([("00-a.md", "beta\ngamma")])
    first, second = chunk("00-a.md", "alpha beta"), chunk("00-a.md", "gamma delta")
    assert score_evidence(gold, {"hits": [first, second]}, SOURCES)["retrieved"] == [True]
    assert score_evidence(gold, {"hits": [first]}, SOURCES)["retrieved"] == [False]


def test_right_document_wrong_passage_is_not_evidence_and_any_support_is_enough():
    gold = case([("00-a.md", "alpha"), ("01-b.md", "alpha")])
    elsewhere = {"hits": [chunk("00-a.md", "gamma delta epsilon")]}
    assert score_evidence(gold, elsewhere, SOURCES)["retrieved"] == [False]
    other = {"hits": [chunk("01-b.md", "alpha is here")]}
    assert score_evidence(gold, other, SOURCES)["retrieved"] == [True]


def test_text_that_is_not_an_exact_unique_source_span_is_rejected():
    gold = case([("00-a.md", "alpha")])
    for text in ("altered", "a"):
        with pytest.raises(EvaluationError, match="EVAL_CHUNK_POSITION"):
            score_evidence(gold, {"hits": [chunk("00-a.md", text)]}, SOURCES)


def test_unobserved_stage_is_none_and_penalized_in_the_summary():
    gold = case([("00-a.md", "alpha")], [("00-a.md", "gamma")])
    hits = {"hits": [chunk("00-a.md", "alpha beta\ngamma")]}
    rows = [
        {"expected_status": "answered", "evidence": score_evidence(gold, observed, SOURCES)}
        for observed in (hits, {**hits, "fragments": [chunk("00-a.md", "alpha beta")]}, {})
    ]
    rows.append({"expected_status": "insufficient_evidence", "evidence": {"facts": 0}})
    assert rows[0]["evidence"]["admitted"] is None and rows[2]["evidence"]["retrieved"] is None
    summary = summarize_evidence(rows)
    assert (summary["answerable"], summary["facts"]) == (3, 6)
    assert summary["retrieved"] == {
        "observed_cases": 2,
        "facts": 4,
        "fact_ratio": 4 / 6,
        "complete_cases": 2,
        "complete_case_ratio": 2 / 3,
    }
    assert summary["admitted"]["facts"] == 1 and summary["admitted"]["complete_cases"] == 0


def test_executor_receives_only_the_question():
    received = []

    def execute(*args):
        received.append(args)
        return {"prediction": None, "error": "X", "observation": {}, "elapsed_ms": 1}

    gold = case([("00-a.md", "alpha")])
    result = scoring_executor(execute, [gold], SOURCES)("q")
    assert received == [("q",)]
    assert result["error"] == "X" and result["evidence"]["retrieved"] is None


def test_dataset_is_valid_and_does_not_repeat_the_previous_questions():
    settings = Settings(root_dir=ROOT)
    cases, identity, _ = load_quality_cases(ROOT / DATASET, settings)
    previous, _ = evaluation.load_cases(ROOT / "evals/questions.jsonl", settings)
    assert not {c.question for c in cases} & {c.question for c in previous}
    for split in ("development", "evaluation"):
        chosen = [c for c in cases if c.split == split]
        assert len(chosen) == 14 and sum(bool(c.facts) for c in chosen) == 10
    assert identity["name"] == "quality-questions.jsonl"


@pytest.mark.parametrize("mutation", ["quote", "fingerprint", "duplicate", "negative_facts"])
def test_invalid_gold_is_rejected(tmp_path, mutation):
    rows = [json.loads(line) for line in (ROOT / DATASET).read_text().splitlines()]
    if mutation == "quote":
        rows[0]["facts"][0]["supports"][0]["quote"] = "not in the corpus"
    elif mutation == "fingerprint":
        rows[0]["corpus_fingerprint"] = "0" * 64
    elif mutation == "duplicate":
        rows[1]["question"] = rows[0]["question"]
    else:
        rows[0]["expected_status"] = "insufficient_evidence"
    path = tmp_path / "quality.jsonl"
    path.write_text("\n".join(map(json.dumps, rows)))
    with pytest.raises((EvaluationError, ValueError)):
        load_quality_cases(path, Settings(root_dir=ROOT))


def test_quality_command_reports_coverage_for_development_only(tmp_path, monkeypatch):
    settings = Settings(root_dir=ROOT)
    text = (settings.docs_dir / "02-configuration.md").read_text()
    hit = {"path": "02-configuration.md", "text": text, "document_id": "d", "chunk_id": "c"}
    asked = []

    def execute(question):
        asked.append(question)
        return {
            "prediction": None,
            "error": "LLM_TIMEOUT",
            "observation": {"hits": [hit]},
            "elapsed_ms": 1,
        }

    monkeypatch.setattr("docvernia.config.load_settings", lambda: settings)
    monkeypatch.setattr(evaluation, "runtime", lambda _: {})
    monkeypatch.setattr(evaluation, "real_executor", lambda _: execute)
    path = tmp_path / "quality.json"
    assert evaluation.main(["--real", "--dataset", "quality", "--output", str(path)]) == 0
    report = json.loads(path.read_text())
    assert len(asked) == 14 and all(i.startswith("qdev-") for i in report["selected_ids"])
    assert report["rows"][0]["evidence"] == {"facts": 1, "retrieved": [True], "admitted": None}
    assert report["evidence_summary"]["admitted"]["observed_cases"] == 0
    assert report["evidence_summary"] == summarize_evidence(report["rows"])


def test_quality_set_requires_real_and_reserved_opt_in(monkeypatch):
    monkeypatch.setattr(evaluation, "real_executor", lambda _: pytest.fail("must not run"))
    assert evaluation.main(["--dataset", "quality"]) == 2
    assert evaluation.main(["--real", "--dataset", "quality", "--split", "evaluation"]) == 2


def test_version_is_recorded():
    assert summarize_evidence([])["version"] == evidence.EVIDENCE_VERSION


def test_every_corpus_chunk_has_one_source_position():
    for document in read_corpus(Settings(root_dir=ROOT)).documents:
        for piece in chunk_document(document).chunks:
            assert document.text.count(piece.text) == 1


def test_command_line_reports_dataset_errors_without_traceback():
    environment = {**os.environ, "DOCS_DIR": "evals/frozen/corpus-es"}
    result = subprocess.run(
        [sys.executable, "-m", "docvernia.evaluation", "--real", "--dataset", "quality"],
        env=environment,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 2
    assert "EVAL_FAILED" in result.stderr and "Traceback" not in result.stderr
