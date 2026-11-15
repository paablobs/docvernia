"""Verify recorded 08.4 evidence offline; never re-run held-out inference.

Run from the checkout: uv run --project backend --locked --offline python
    evals/verify_final.py
This checks structure, scoring and source provenance, NOT semantic entailment
or whether a human has reviewed the answers.
"""

import hashlib
import json
import math
import socket
from dataclasses import asdict
from pathlib import Path


def no_network(*args, **kwargs):
    raise AssertionError("Offline report verification must not use a socket")


def main():
    if not __debug__:
        raise RuntimeError(
            "Verification requires assertions; disable Python optimization"
        )
    socket.socket.connect = no_network
    socket.socket.connect_ex = no_network
    socket.create_connection = no_network
    # Imports stay inside main so sockets are blocked before SDK imports.
    from docvernia.answer import (
        FORMAT_RESERVE_TOKENS,
        GENERATION_INSTRUCTIONS,
        RETRY_INSTRUCTION,
    )
    from docvernia.chunking import chunk_document
    from docvernia.config import Settings
    from docvernia.context import build_context
    from docvernia.corpus import read_corpus
    from docvernia.evaluation import (
        _json,
        _runtime_complete,
        load_cases,
        metadata,
        score,
        summarize,
    )
    from docvernia.search import SearchHit

    root = Path(__file__).resolve().parents[1]
    path = root / "evals/final-evaluation.json"
    report = _json(path.read_text(encoding="utf-8"))
    settings = Settings(root_dir=root)
    cases, dataset = load_cases(root / "evals/questions.jsonl", settings)
    selected = [case for case in cases if case.split == "evaluation"]
    ids = [f"eval-{number:02}" for number in range(1, 11)]
    assert report["mode"] == "real" and report["split"] == "evaluation"
    assert report["state"] == "completed" and report["selected_ids"] == ids
    assert report["selected_count"] == report["completed_count"] == 10
    assert report["unattempted_ids"] == [] and report["limit"] is None
    assert report["dataset"] == dataset
    assert report["before"] == report["after"] and report["metadata_stable"] is True
    assert report["provenance_comparable"] is True and report["provenance_issues"] == []
    for snapshot in (report["before"], report["after"]):
        assert _runtime_complete(snapshot, settings, dataset["corpus_fingerprint"])
    expected = metadata(settings)
    for field in ("source_sha256", "prompt_sha256", "format_sha256"):
        assert report["metadata"][field] == expected[field], field
    # Absolute roots are recorded provenance, not a portable checkout location.
    for field, value in expected["params"].items():
        if field not in {"corpus_root", "index_root"}:
            assert report["metadata"]["params"][field] == value, field
    assert expected["params"]["top_k"] == 4
    assert expected["params"]["context"] == 4096 and expected["params"]["output"] == 512
    assert expected["params"]["timeout_per_phase"] == 120
    originals = {}
    for document in read_corpus(settings).documents:
        for chunk in chunk_document(document).chunks:
            originals[chunk.chunk_id] = chunk
    assert len(originals) == 87
    active = report["before"]["index"]["active"]
    rows = report["rows"]
    assert [row["id"] for row in rows] == ids
    for row, case in zip(rows, selected, strict=True):
        assert row["question"] == case.question
        assert row["expected_status"] == case.expected_status
        assert row["expected_document_ids"] == list(case.expected_document_ids)
        assert row["reference_answer"] == case.reference_answer
        assert math.isfinite(row["elapsed_ms"]) and row["elapsed_ms"] >= 0
        assert row["metrics"] == score(row)
        observation = row["observation"]
        if observation:
            assert observation["corpus_fingerprint"] == dataset["corpus_fingerprint"]
            assert observation["generation"] == active["generation"]
            assert observation["manifest_fingerprint"] == active["manifest_sha256"]
        for kind in ("hits", "fragments"):
            hits = observation.get(kind, [])
            assert len(hits) == len({hit["chunk_id"] for hit in hits})
            for hit in hits:
                chunk = originals[hit["chunk_id"]]
                for field in (
                    "chunk_id",
                    "document_id",
                    "path",
                    "heading",
                    "start_line",
                    "end_line",
                    "text",
                ):
                    assert hit[field] == getattr(chunk, field), (row["id"], kind, field)
                assert math.isfinite(hit["score"])
        fragments = {hit["chunk_id"]: hit for hit in observation.get("fragments", [])}
        candidates = {hit["chunk_id"]: hit for hit in observation.get("hits", [])}
        assert all(candidates[key] == value for key, value in fragments.items())
        # This frozen run reached context admission on all ten attempts,
        # including eval-05, which recorded context before returning an error.
        context = build_context(
            row["question"],
            tuple(SearchHit(**hit) for hit in observation["hits"]),
            settings,
            system_suffix=GENERATION_INSTRUCTIONS + RETRY_INSTRUCTION,
            reserved_extra_tokens=FORMAT_RESERVE_TOKENS,
        )
        assert [asdict(hit) for hit in context.fragments] == observation["fragments"]
        assert list(context.excluded_ids) == observation["excluded_ids"]
        budget = observation["estimated_total_tokens"]
        assert type(budget) is int
        assert budget == context.estimated_total_tokens and 0 < budget <= 4096
        prediction = row["prediction"]
        if prediction is not None:
            assert row["error"] is None
            citations = prediction["sources"]
            assert len(citations) == len({hit["chunk_id"] for hit in citations})
            assert all(fragments[hit["chunk_id"]] == hit for hit in citations)
            assert bool(citations) == (prediction["status"] == "answered")
        else:
            assert isinstance(row["error"], str) and row["error"]
    assert report["summary"] == summarize(rows)
    print(
        json.dumps(
            {
                "verification": "PASS",
                "rows": len(rows),
                "report_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "summary": report["summary"],
                "human_review": "NOT_VERIFIED",
            },
            ensure_ascii=False,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()
