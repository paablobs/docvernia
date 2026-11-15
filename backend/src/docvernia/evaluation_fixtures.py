"""Synthetic scoring examples, never predictions for the twenty manual questions."""


def cases() -> list[dict]:
    def hit(letter):
        return {
            "chunk_id": "chk_" + letter * 64,
            "document_id": "doc_" + letter * 64,
            "path": f"00-{letter}.md",
            "heading": "Synthetic",
            "start_line": 1,
            "end_line": 1,
            "text": "Synthetic fixture, not source evidence.",
            "score": 0.5,
        }

    a, b, c, d = (hit(letter) for letter in "abcd")
    definitions = [
        ("fixture-1", "answered", [a], [b, a, a], [a], "answered", [a], None, 12),
        ("fixture-2", "answered", [c], [d], [d], "insufficient_evidence", [], None, 20),
        ("fixture-3", "insufficient_evidence", [], [b], [b], "insufficient_evidence", [], None, 10),
        ("fixture-4", "insufficient_evidence", [], None, [], None, [], "LLM_TIMEOUT", 5),
        # Deliberate invalid used citation: existent fixture B was NOT admitted A.
        ("fixture-5", "answered", [a], [a], [a], "answered", [b], None, 15),
    ]
    result = []
    for identity, expected, gold, hits, admitted, status, sources, error, elapsed in definitions:
        result.append(
            {
                "id": identity,
                "question": f"Synthetic question {identity}",
                "expected_status": expected,
                "expected_document_ids": [h["document_id"] for h in gold],
                "result": {
                    "prediction": None
                    if error
                    else {
                        "status": status,
                        "answer": "Synthetic output, not a factual model answer.",
                        "sources": sources,
                        "elapsed_ms": elapsed,
                        "models_used": {"llm": "fixture", "embedding": "fixture"},
                    },
                    "error": error,
                    "elapsed_ms": elapsed,
                    "observation": {"hits": hits, "fragments": admitted},
                },
            }
        )
    return result
