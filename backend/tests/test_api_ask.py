"""POST /ask: HTTP adapter + real AnswerService/SDK, fake transports/no sockets."""

import json
import subprocess
import sys
import time
from dataclasses import asdict

import httpx
import pytest
from local_client import TestClient
from test_answer import assert_unlocked, valid_response
from test_answer import llm_http as llm_http
from test_search import indexed as indexed

from docvernia import answer
from docvernia.answer import INSUFFICIENT_MESSAGE, Answer, AnswerError, ModelsUsed
from docvernia.api import create_app
from docvernia.config import Settings
from docvernia.generations import ai_lock, index_lock
from docvernia.http_errors import error_response


def test_ask_real_service_exact_sources_models_timing_controls_and_cleanup(indexed, llm_http):
    settings, _, _, _, embeddings = indexed
    before = (settings.index_dir / "ACTIVE").read_bytes()
    with TestClient(create_app(settings)) as client:
        response = client.post("/ask", json={"query": "  query 漢字\r\n", "top_k": 4})
    assert response.status_code == 200
    result = response.json()
    assert set(result) == {"status", "answer", "sources", "elapsed_ms", "models_used"}
    assert result["status"] == "answered" and result["answer"] == "Cited answer 漢字."
    assert result["models_used"] == {"llm": "qwen3:4b", "embedding": "embeddinggemma:latest"}
    assert type(result["elapsed_ms"]) is int and result["elapsed_ms"] >= 0
    records = json.loads(llm_http["chats"][0]["messages"][1]["content"])["fragments"]
    assert len(result["sources"]) == 1 < len(records)
    assert result["sources"][0] == records[0] | {"score": 1.0}
    assert len(llm_http["chats"]) == 1
    assert llm_http["chats"][0]["options"] == {
        "temperature": 0.0,
        "num_ctx": 8192,
        "num_predict": 512,
    }
    assert llm_http["closed"] == llm_http["clients"] and embeddings[0].closed
    assert embeddings[0].inputs == ["  query 漢字\r\n"]
    assert (settings.index_dir / "ACTIVE").read_bytes() == before
    assert_unlocked(settings)


def test_elapsed_and_models_are_service_values_not_http_recomputed(tmp_path, monkeypatch):
    expected = Answer("insufficient_evidence", INSUFFICIENT_MESSAGE, (), 123, ModelsUsed(None, "e"))
    calls = []

    def fake(self, query, top_k):
        calls.append((query, top_k))
        return expected

    monkeypatch.setattr(answer.AnswerService, "ask", fake)
    with TestClient(create_app(Settings(root_dir=tmp_path))) as client:
        response = client.post("/ask", json={"query": " raw \n"})
    assert response.status_code == 200 and response.json() == json.loads(
        json.dumps(asdict(expected))
    )
    assert calls == [(" raw \n", None)]


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"query": ""},
        {"query": " "},
        {"query": "x\x00SECRET"},
        {"query": "\ud800"},
        {"query": 3},
        {"query": None},
        {"query": "SECRET", "top_k": True},
        {"query": "SECRET", "top_k": 1.0},
        {"query": "SECRET", "top_k": 0},
        {"query": "SECRET", "top_k": 21},
        {"query": "SECRET", "system_prompt": "override"},
        {"query": "SECRET", "docs_dir": "/private"},
        {"query": "SECRET", "model": "external"},
        {"query": "x" * 2001},
    ],
)
def test_input_rejected_without_model_or_index(tmp_path, monkeypatch, body):
    def blocked(*args, **kwargs):
        pytest.fail("Invalid input attempted resource access")

    monkeypatch.setattr(answer, "index_lock", blocked)
    monkeypatch.setattr(answer, "create_llm", blocked)
    with TestClient(create_app(Settings(root_dir=tmp_path))) as client:
        # ASCII-escaped surrogate reaches validation, never a client-side encoding failure.
        response = client.post(
            "/ask", content=json.dumps(body), headers={"Content-Type": "application/json"}
        )
    assert response.status_code == 422 and response.json()["details"] == {}
    assert "SECRET" not in response.text and "/private" not in response.text
    assert "input" not in response.json() and "loc" not in response.json()
    assert not (tmp_path / "data").exists()


@pytest.mark.parametrize("kind", ["index", "ai"])
def test_busy_maps_409_no_model_and_health_still_works(indexed, llm_http, kind):
    settings = indexed[0]
    with (
        TestClient(create_app(settings)) as client,
        index_lock(settings.index_dir, exclusive=kind == "index"),
    ):
        if kind == "ai":
            with ai_lock(settings.index_dir):
                response = client.post("/ask", json={"query": "q"})
        else:
            response = client.post("/ask", json={"query": "q"})
        assert client.get("/health").json() == {"status": "ok"}
    assert response.status_code == 409
    assert response.json()["code"] == ("INDEX_BUSY" if kind == "index" else "AI_BUSY")
    assert not llm_http["requests"] and not indexed[4]
    assert_unlocked(settings)


@pytest.mark.parametrize(
    "error,code",
    [
        (httpx.ReadTimeout("SECRET /private"), "LLM_TIMEOUT"),
        (httpx.ConnectError("SECRET /private"), "LLM_UNAVAILABLE"),
        (KeyboardInterrupt(), "ANSWER_CANCELLED"),
    ],
)
def test_transport_cancel_http_no_retry_cleanup(indexed, llm_http, error, code):
    def fail(sent, n):
        raise error

    llm_http["reply"] = fail
    with TestClient(create_app(indexed[0])) as client:
        response = client.post("/ask", json={"query": "q"})
    assert response.status_code == 503 and response.json() == json.loads(error_response(code).body)
    assert len(llm_http["chats"]) == 1 and llm_http["closed"] == llm_http["clients"]
    assert indexed[4][0].closed
    assert "SECRET" not in response.text and "/private" not in response.text
    assert_unlocked(indexed[0])


def test_invalid_citations_not_salvaged_two_calls_then_safe_503(indexed, llm_http):
    llm_http["reply"] = lambda sent, n: valid_response(
        sent,
        json.dumps({"status": "answered", "answer": "SECRET", "citations": ["chk_" + "f" * 64]}),
    )
    with TestClient(create_app(indexed[0])) as client:
        response = client.post("/ask", json={"query": "q"})
    assert response.status_code == 503 and response.json()["code"] == "LLM_INVALID_RESPONSE"
    assert "SECRET" not in response.text and len(llm_http["chats"]) == 2
    assert llm_http["closed"] == llm_http["clients"]
    assert_unlocked(indexed[0])


def test_valid_retry_insufficiency_is_http_200_empty_sources(indexed, llm_http):
    llm_http["reply"] = lambda sent, n: valid_response(
        sent,
        "bad"
        if n == 1
        else json.dumps(
            {"status": "insufficient_evidence", "answer": "arbitrary", "citations": []}
        ),
    )
    with TestClient(create_app(indexed[0])) as client:
        response = client.post("/ask", json={"query": "q"})
    assert response.status_code == 200 and response.json()["answer"] == INSUFFICIENT_MESSAGE
    assert response.json()["sources"] == [] and response.json()["models_used"]["llm"] == "qwen3:4b"
    assert len(llm_http["chats"]) == 2
    assert_unlocked(indexed[0])


@pytest.mark.parametrize(
    "code,status",
    [
        ("LLM_PROFILE", 503),
        ("LLM_MODEL_CHANGED", 503),
        ("LLM_BUDGET", 503),
        ("LLM_INCOMPLETE", 503),
        ("CONTEXT_BUDGET", 422),
        ("CONTEXT_INPUT", 500),
        ("UNEXPECTED_SECRET", 500),
    ],
)
def test_generation_error_allowlist_no_payload_echo(tmp_path, monkeypatch, code, status):
    def fail(*args, **kwargs):
        raise AnswerError(code, "SECRET /private")

    monkeypatch.setattr(answer.AnswerService, "ask", fail)
    with TestClient(create_app(Settings(root_dir=tmp_path))) as client:
        response = client.post("/ask", json={"query": "q"})
    assert response.status_code == status and response.json() == json.loads(
        error_response(code).body
    )
    assert "SECRET" not in response.text and "/private" not in response.text


def test_missing_index_is_error_not_abstention(tmp_path):
    with TestClient(create_app(Settings(root_dir=tmp_path))) as client:
        response = client.post("/ask", json={"query": "q"})
    assert response.status_code == 503 and response.json()["code"] == "INDEX_MISSING"
    assert "answer" not in response.json() and not (tmp_path / "data").exists()


def test_busy_across_processes_with_one_http_request_in_flight(indexed, tmp_path):
    settings = indexed[0]
    entered, release = tmp_path / "entered", tmp_path / "release"
    script = r"""
import json,socket,sys,time
from pathlib import Path
from types import SimpleNamespace
socket.socket.connect=lambda *a,**k: (_ for _ in ()).throw(AssertionError("network"))
socket.create_connection=socket.socket.connect
from fastapi.testclient import TestClient
from docvernia import answer,search
from docvernia.api import create_app
from docvernia.config import Settings
from docvernia.doctor import EmbeddingIdentity
settings=Settings(root_dir=Path(sys.argv[1]))
search.embedding_identity=lambda _:EmbeddingIdentity("embeddinggemma:latest","a"*64)
search.create_embed_model=lambda _:SimpleNamespace(model_name="embeddinggemma",
    get_query_embedding=lambda q:[1.,0.,0.],close=lambda:None)
def held(context,config):
    Path(sys.argv[2]).write_text("locked")
    deadline=time.monotonic()+20
    while not Path(sys.argv[3]).exists():
        assert time.monotonic()<deadline,"test release timeout"
        time.sleep(.02)
    reply=answer._Reply(status="answered",answer="test",citations=[context.citation_ids[0]])
    return reply,"qwen3:4b"
answer._generate=held
with TestClient(create_app(settings), base_url="http://127.0.0.1:8000") as client:
    response=client.post("/ask",json={"query":"q"})
    assert response.status_code==200,response.text
    print(json.dumps(response.json()))
"""
    process = subprocess.Popen(
        [sys.executable, "-c", script, str(settings.root_dir), str(entered), str(release)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 20
        while not entered.exists():
            assert process.poll() is None, "Child request exited before lock observation"
            assert time.monotonic() < deadline, "Child request startup timed out"
            time.sleep(0.02)
        with TestClient(create_app(settings)) as client:
            response = client.post("/ask", json={"query": "second"})
            assert response.status_code == 409 and response.json()["code"] == "AI_BUSY"
            assert client.get("/health").status_code == 200
        assert not indexed[4]  # The rejected second request never embeds or generates.
    finally:
        release.touch()
        try:
            stdout, stderr = process.communicate(timeout=25)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()
            raise
    assert process.returncode == 0, stderr
    assert json.loads(stdout)["status"] == "answered"
    assert_unlocked(settings)


def test_configured_question_limit_is_applied_before_resources(tmp_path, monkeypatch):
    def blocked(*args, **kwargs):
        pytest.fail("Oversized configured question attempted resource access")

    monkeypatch.setattr(answer, "index_lock", blocked)
    with TestClient(create_app(Settings(root_dir=tmp_path, max_question_chars=3))) as client:
        response = client.post("/ask", json={"query": "four"})
    assert response.status_code == 422 and response.json()["code"] == "SEARCH_INPUT"


def test_unexpected_service_error_is_safe_500(tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("SECRET /private")

    monkeypatch.setattr(answer.AnswerService, "ask", fail)
    with TestClient(
        create_app(Settings(root_dir=tmp_path)), raise_server_exceptions=False
    ) as client:
        response = client.post("/ask", json={"query": "q"})
    assert response.status_code == 500 and response.json() == json.loads(
        error_response("INTERNAL_ERROR").body
    )
    assert "SECRET" not in response.text and "/private" not in response.text


def test_budget_too_small_does_not_generate(indexed, llm_http):
    small = indexed[0].model_copy(update={"llm_context_size": 4096})
    with TestClient(create_app(small)) as client:
        response = client.post("/ask", json={"query": "x" * 2000})
    assert response.status_code == 422 and response.json()["code"] == "CONTEXT_BUDGET"
    assert not llm_http["requests"]
    assert_unlocked(indexed[0])
