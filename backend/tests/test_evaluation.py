"""Runner logic and same-call capture; sockets blocked by conftest, no real GPU."""

import copy
import json
from pathlib import Path

import httpx
import pytest
from test_answer import assert_unlocked
from test_answer import llm_http as llm_http
from test_search import indexed as indexed

from docvernia import answer, evaluation
from docvernia.config import Settings
from docvernia.evaluation import (
    EvaluationError,
    ReportFile,
    load_cases,
    run_cases,
    score,
    summarize,
)
from docvernia.evaluation_fixtures import cases

ROOT = Path(__file__).resolve().parents[2]


def fixture_rows():
    return [
        {**{k: v for k, v in case.items() if k != "result"}, **case["result"]} for case in cases()
    ]


def test_fixture_metrics_hand_calculated_and_errors_not_abstentions():
    rows = fixture_rows()
    result = summarize(rows)
    assert result["attempted"] == 5 and result["errors"] == 1
    assert result["answerable"] == 3 and result["unsupported"] == 2
    assert result["hits"] == 2 and result["hit_at_4_failure_penalized"] == pytest.approx(2 / 3)
    assert result["mrr_at_4_failure_penalized"] == 0.5
    assert result["citation_validity"] == 0.5  # One excluded/invalid used citation.
    assert result["correct_abstentions"] == 1 and result["abstention_accuracy"] == 0.5
    assert result["false_abstentions"] == 1
    assert result["latency_all"]["n"] == 5 and result["latency_error"]["n"] == 1
    assert result["expected_status_accuracy"] == 0.6


def test_empty_denominators_and_no_cites_are_null():
    result = summarize([])
    assert result["citation_validity"] is None
    assert result["hit_at_4_failure_penalized"] is None
    assert result["abstention_accuracy"] is None
    assert result["latency_all"]["p95_ms"] is None
    assert summarize([fixture_rows()[2]])["citation_validity"] is None


def test_document_dedup_or_alternatives_and_no_backfill_past_four_chunks():
    row = copy.deepcopy(fixture_rows()[0])
    a, b = row["observation"]["hits"][1], row["observation"]["hits"][0]
    row["observation"]["hits"] = [b, b, a, a]
    row["expected_document_ids"].append("doc_" + "c" * 64)
    assert score(row)["document_rank"] == 2
    row["observation"]["hits"] = [b] * 4 + [a]
    assert score(row)["hit_at_4"] == 0


def test_retrieval_error_penalized_but_raw_unavailable_and_citation_tamper():
    row = copy.deepcopy(fixture_rows()[0])
    row.update(error="LLM_TIMEOUT", prediction=None)
    assert score(row)["hit_at_4"] == 1  # Generation failed AFTER retrieval.
    row["observation"] = {}
    assert score(row)["hit_at_4"] is None
    result = summarize([row])
    assert result["hit_at_4_failure_penalized"] == 0
    assert result["retrieval_observed_answerable"] == 0
    row = copy.deepcopy(fixture_rows()[0])
    row["prediction"]["sources"][0] = {**row["prediction"]["sources"][0], "text": "TAMPER"}
    assert score(row)["valid_citations"] == 0


def test_duplicate_citations_not_validated_twice():
    row = copy.deepcopy(fixture_rows()[0])
    row["prediction"]["sources"] *= 2
    assert score(row)["valid_citations"] == 1
    assert score(row)["returned_citations"] == 2
    assert score(row)["answered_all_citations_valid"] is False


def test_observer_same_retrieval_and_actual_admitted_no_gold(indexed, llm_http, monkeypatch):
    settings = indexed[0]
    original = answer.SearchService._search_locked
    calls = []

    def search(self, query, top_k):
        calls.append((query, top_k))
        return original(self, query, top_k)

    monkeypatch.setattr(answer.SearchService, "_search_locked", search)
    events = []
    result = answer.AnswerService(settings)._ask("query without gold", 4, observer=events.append)
    assert calls == [("query without gold", 4)]
    assert len(events) == 2 and events[0].context is None and events[1].context is not None
    assert events[0].hits == events[1].hits
    assert result.sources[0] in events[1].context.fragments
    assert events[0].generation.startswith("gen_")
    prompt = json.loads(llm_http["chats"][0]["messages"][1]["content"])
    assert set(prompt) == {"question", "fragments"}
    assert prompt["question"] == "query without gold"
    assert_unlocked(settings)


@pytest.mark.parametrize("where", ["context", "generation", "observer"])
def test_failures_retain_prior_events_and_release_resources(where, indexed, llm_http, monkeypatch):
    settings = indexed[0]
    events = []

    def fail(*args, **kwargs):
        raise answer.ContextError("CONTEXT_BUDGET", "Synthetic budget failure")

    if where == "context":
        monkeypatch.setattr(answer, "build_context", fail)
    elif where == "generation":
        llm_http["reply"] = lambda *_: httpx.ReadTimeout("SECRET")

    def collect(event):
        events.append(event)
        if where == "observer":
            raise RuntimeError("SECRET")

    with pytest.raises(answer.AnswerError) as failure:
        answer.AnswerService(settings)._ask("query", observer=collect)
    assert (
        failure.value.code
        == {
            "context": "CONTEXT_BUDGET",
            "generation": "LLM_TIMEOUT",
            "observer": "EVAL_OBSERVER_FAILED",
        }[where]
    )
    assert len(events) == (2 if where == "generation" else 1)
    assert events[0].hits
    assert "SECRET" not in str(failure.value)
    assert_unlocked(settings)


def test_real_executor_retains_candidates_on_generation_timeout(indexed, llm_http):
    llm_http["reply"] = lambda *_: httpx.ReadTimeout("SECRET")
    result = evaluation.real_executor(indexed[0])("query")
    assert result["error"] == "LLM_TIMEOUT" and result["prediction"] is None
    assert result["observation"]["hits"] and result["observation"]["fragments"]
    assert result["elapsed_ms"] >= 0


@pytest.mark.parametrize("top_k", [1, 2, 4, 20])
def test_executor_and_metadata_use_same_configured_top_k(top_k, indexed, llm_http, monkeypatch):
    settings = indexed[0].model_copy(update={"retrieval_top_k": top_k})
    original = answer.SearchService._search_locked
    observed = []

    def search(self, query, limit):
        observed.append((query, limit))
        return original(self, query, limit)

    monkeypatch.setattr(answer.SearchService, "_search_locked", search)
    result = evaluation.real_executor(settings)("query without gold")
    assert observed == [("query without gold", top_k)]
    assert result["error"] is None
    assert 1 <= len(result["observation"]["hits"]) <= top_k
    assert evaluation.metadata(settings)["params"]["top_k"] == top_k
    assert_unlocked(settings)


def test_report_exclusive_atomic_mode_and_recomputable_checkpoints(tmp_path):
    settings = Settings(root_dir=ROOT)
    path = tmp_path / "report.json"
    report = {}
    fixture = cases()
    by_question = {c["question"]: c["result"] for c in fixture}
    run_cases(fixture, by_question.__getitem__, report, ReportFile(path, settings))
    stored = json.loads(path.read_text())
    assert stored["state"] == "completed" and stored["unattempted_ids"] == []
    assert stored["summary"] == summarize(stored["rows"])
    assert path.stat().st_mode & 0o777 == 0o600
    before = path.read_bytes()
    with pytest.raises(FileExistsError):
        ReportFile(path, settings).write({"overwrite": True})
    assert path.read_bytes() == before and not list(tmp_path.glob(".eval-*"))


def test_interrupt_preserves_partial_rows_and_does_not_run_remaining(tmp_path):
    fixture = cases()
    count = 0

    def execute(query):
        nonlocal count
        count += 1
        if count == 2:
            raise KeyboardInterrupt
        return fixture[0]["result"]

    path = tmp_path / "partial.json"
    result = run_cases(fixture, execute, {}, ReportFile(path, Settings(root_dir=ROOT)))
    assert result["state"] == "interrupted" and len(result["rows"]) == 1
    assert count == 2 and len(result["unattempted_ids"]) == 4
    assert json.loads(path.read_text()) == result


@pytest.mark.parametrize("name", ["docs_dir", "index_dir"])
def test_output_cannot_overwrite_corpus_or_index(name):
    settings = Settings(root_dir=ROOT)
    with pytest.raises(EvaluationError, match="EVAL_REPORT_LOCATION"):
        ReportFile(getattr(settings, name) / "report.json", settings)


def test_dataset_full_validation_without_predictions():
    selected, identity = load_cases(ROOT / "evals/questions.jsonl", Settings(root_dir=ROOT))
    assert (
        len(selected) == 20
        and identity["sha256"] == "f7d3a1176bd5946fa5dbd0730e837b4904bb20bf6a60b8a1b7e9c944c953a7c0"
    )
    assert sum(c.split == "development" for c in selected) == 10
    assert {c.language for c in selected} == {"en"}


def test_frozen_spanish_dataset_still_loads_against_the_frozen_corpus():
    frozen = Settings(root_dir=ROOT, docs_dir=ROOT / "evals/frozen/corpus-es")
    selected, identity = load_cases(ROOT / "evals/frozen/questions.jsonl", frozen)
    assert (
        len(selected) == 20
        and identity["sha256"] == "709f88c428cf4a83b63c621560cb28074551e8190011c8b9a9eea4a8ac8c1271"
    )


@pytest.mark.parametrize(
    "mutation", ["fingerprint", "quote", "path", "duplicate", "version", "tags"]
)
def test_dataset_rejects_invalid_gold(tmp_path, mutation):
    rows = [json.loads(line) for line in (ROOT / "evals/questions.jsonl").read_text().splitlines()]
    if mutation == "fingerprint":
        rows[0]["corpus_fingerprint"] = "0" * 64
    if mutation == "quote":
        rows[0]["evidence"][0]["quote"] = "ABSENT_SECRET"
    if mutation == "path":
        rows[0]["expected_paths"][0] = "../outside.md"
    if mutation == "duplicate":
        rows[1] = rows[0]
    if mutation == "version":
        rows[0]["schema_version"] = True
    if mutation == "tags":
        rows[0]["tags"] *= 2
    path = tmp_path / "questions.jsonl"
    path.write_text("\n".join(json.dumps(row) for row in rows))
    path.with_name("questions.schema.json").write_bytes(
        (ROOT / "evals/questions.schema.json").read_bytes()
    )
    with pytest.raises((ValueError, EvaluationError)):
        load_cases(path, Settings(root_dir=ROOT))


@pytest.mark.parametrize(
    "message,accepted",
    [
        (answer.INSUFFICIENT_MESSAGE, True),
        ("No encontré información suficiente en la documentación indexada", True),
        ("Probably not documented", False),
    ],
)
def test_negative_reference_must_be_a_canonical_abstention_message(tmp_path, message, accepted):
    rows = [json.loads(line) for line in (ROOT / "evals/questions.jsonl").read_text().splitlines()]
    negative = next(row for row in rows if row["expected_status"] == "insufficient_evidence")
    negative["reference_answer"] = message
    path = tmp_path / "questions.jsonl"
    path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows), encoding="utf-8"
    )
    path.with_name("questions.schema.json").write_bytes(
        (ROOT / "evals/questions.schema.json").read_bytes()
    )
    if accepted:
        assert len(load_cases(path, Settings(root_dir=ROOT))[0]) == 20
    else:
        with pytest.raises((ValueError, EvaluationError)):
            load_cases(path, Settings(root_dir=ROOT))


def test_fixture_command_never_invokes_real_adapters(tmp_path, monkeypatch, capsys):
    def forbidden(*_):
        pytest.fail("Fixture mode must not request Ollama/index/dataset")

    monkeypatch.setattr(evaluation, "runtime", forbidden)
    monkeypatch.setattr(evaluation, "real_executor", forbidden)
    monkeypatch.setattr(evaluation, "load_cases", forbidden)
    path = tmp_path / "fixtures.json"
    assert evaluation.main(["--fixtures", "--output", str(path)]) == 0
    report = json.loads(path.read_text())
    assert (
        report["mode"] == "synthetic_fixture"
        and report["latency_origin"] == "synthetic_not_benchmark"
    )
    assert report["summary"]["errors"] == 1
    assert all(row["id"].startswith("fixture-") for row in report["rows"])
    assert "Synthetic question" not in capsys.readouterr().out


@pytest.mark.parametrize("changed", [False, True])
def test_real_selects_only_one_development_question_and_flags_provenance(
    changed, tmp_path, monkeypatch
):
    settings = Settings(root_dir=ROOT)
    source_cases, dataset = load_cases(ROOT / "evals/questions.jsonl", settings)
    snapshot = {
        "index": {
            "active": {"generation": "fixture-generation", "manifest_sha256": "a" * 64},
            "manifest_hash_matches": True,
        },
        "ollama": {
            "version": "fixture",
            "models": [
                {"name": "qwen3:4b", "digest": "a" * 64},
                {"name": "embeddinggemma:latest", "digest": "b" * 64},
            ],
        },
        "corpus_fingerprint": dataset["corpus_fingerprint"],
    }
    count, asked = 0, []

    def runtime(_):
        nonlocal count
        count += 1
        result = copy.deepcopy(snapshot)
        if changed and count == 2:
            result["corpus_fingerprint"] = "0" * 64
        return result

    def execute(question):
        asked.append(question)
        return {"error": "LLM_TIMEOUT", "prediction": None, "observation": {}, "elapsed_ms": 3}

    # The checkout may have a private .env that selects other models.
    monkeypatch.setattr("docvernia.config.load_settings", lambda: settings)
    monkeypatch.setattr(evaluation, "runtime", runtime)
    monkeypatch.setattr(evaluation, "real_executor", lambda _: execute)
    path = tmp_path / "real-adapter-stub.json"
    assert (
        evaluation.main(["--real", "--split", "development", "--limit", "1", "--output", str(path)])
        == 0
    )
    report = json.loads(path.read_text())
    assert asked == [source_cases[0].question] and report["selected_ids"] == ["dev-01"]
    assert report["summary"]["errors"] == 1
    assert report["provenance_comparable"] is not changed
    assert all(row["id"].startswith("dev-") for row in report["rows"])


@pytest.mark.parametrize(
    "issue",
    ["missing_digest", "malformed_digest", "duplicate_model", "duplicate_alias", "wrong_model"],
)
def test_incomplete_model_identities_never_comparable(issue, tmp_path, monkeypatch):
    _, dataset = load_cases(ROOT / "evals/questions.jsonl", Settings(root_dir=ROOT))
    models = [
        {"name": "qwen3:4b", "digest": "a" * 64},
        {"name": "embeddinggemma:latest", "digest": "b" * 64},
    ]
    if issue == "missing_digest":
        models[0]["digest"] = None
    if issue == "malformed_digest":
        models[0]["digest"] = "bad"
    if issue == "duplicate_model":
        models[1] = dict(models[0])
    if issue == "duplicate_alias":
        models.append({"name": "embeddinggemma", "digest": "c" * 64})
    if issue == "wrong_model":
        models[0]["name"] = "other:latest"
    snapshot = {
        "index": {"active": {}, "manifest_hash_matches": True},
        "ollama": {"version": "fixture", "models": models},
        "corpus_fingerprint": dataset["corpus_fingerprint"],
    }
    monkeypatch.setattr(evaluation, "runtime", lambda _: copy.deepcopy(snapshot))
    monkeypatch.setattr(
        evaluation,
        "real_executor",
        lambda _: (
            lambda question: {
                "error": "LLM_TIMEOUT",
                "prediction": None,
                "observation": {},
                "elapsed_ms": 1,
            }
        ),
    )
    path = tmp_path / "unknown-models.json"
    assert evaluation.main(["--real", "--limit", "1", "--output", str(path)]) == 0
    report = json.loads(path.read_text())
    assert report["provenance_comparable"] is False
    assert "RUNTIME_METADATA_INCOMPLETE" in report["provenance_issues"]


def test_interrupt_during_post_metadata_preserves_noncomparable_checkpoint(tmp_path, monkeypatch):
    count = 0

    def runtime(_):
        nonlocal count
        count += 1
        if count == 2:
            checkpoint = json.loads(path.read_text())
            assert checkpoint["provenance_comparable"] is False
            assert checkpoint["provenance_issues"] == ["POST_METADATA_PENDING"]
            raise KeyboardInterrupt
        return {}

    monkeypatch.setattr(evaluation, "runtime", runtime)
    monkeypatch.setattr(
        evaluation,
        "real_executor",
        lambda _: (
            lambda question: {
                "error": "LLM_TIMEOUT",
                "prediction": None,
                "observation": {},
                "elapsed_ms": 1,
            }
        ),
    )
    path = tmp_path / "post-interrupted.json"
    assert evaluation.main(["--real", "--limit", "1", "--output", str(path)]) == 130
    report = json.loads(path.read_text())
    assert report["state"] == "interrupted" and report["after"] is None
    assert report["provenance_comparable"] is False
    assert len(report["rows"]) == 1 and count == 2


def test_cancelled_case_stops_and_skips_post_runtime(tmp_path, monkeypatch):
    calls = []

    def runtime(_):
        calls.append("runtime")
        return {}

    def execute(_):
        return {"error": "ANSWER_CANCELLED", "prediction": None, "observation": {}, "elapsed_ms": 0}

    monkeypatch.setattr(evaluation, "runtime", runtime)
    monkeypatch.setattr(evaluation, "real_executor", lambda _: execute)
    path = tmp_path / "cancel.json"
    assert evaluation.main(["--real", "--output", str(path)]) == 130
    report = json.loads(path.read_text())
    assert calls == ["runtime"] and report["state"] == "interrupted"
    assert len(report["rows"]) == 1 and len(report["unattempted_ids"]) == 9
    assert report["after"] is None and report["provenance_comparable"] is False


def test_reserved_split_requires_explicit_permission_before_any_runtime(monkeypatch, capsys):
    monkeypatch.setattr(evaluation, "runtime", lambda *_: pytest.fail("Must not run"))
    assert evaluation.main(["--real", "--split", "evaluation"]) == 2
    assert "EVAL_FAILED" in capsys.readouterr().err
