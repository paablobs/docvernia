"""HTTP read/search endpoints with real temporary Chroma/blocked sockets and simulated metadata."""

import json
import subprocess
import sys
from dataclasses import asdict

import httpx
import pytest
from local_client import TestClient
from test_search import FakeModel
from test_search import indexed as indexed

from docvernia import catalog, search, status
from docvernia.api import create_app
from docvernia.catalog import DocumentCatalog
from docvernia.config import Settings
from docvernia.doctor import DoctorError
from docvernia.embeddings import EmbeddingError
from docvernia.generations import ai_lock, index_lock
from docvernia.http_errors import error_response
from docvernia.search import SearchError, SearchService


@pytest.fixture
def metadata(monkeypatch):
    original = httpx.Client
    data = {
        "/api/version": {"version": "0.40.13"},
        "/api/tags": {
            "models": [
                {"name": "qwen3:4b", "digest": "b" * 64},
                {"name": "embeddinggemma:latest", "digest": "a" * 64},
            ]
        },
    }
    state = {"data": data, "requests": [], "clients": [], "options": []}

    def handler(request):
        state["requests"].append(request)
        assert request.method == "GET" and request.url.path in data and not request.content
        assert (
            "authorization" not in request.headers and "proxy-authorization" not in request.headers
        )
        value = data[request.url.path]
        if isinstance(value, Exception):
            raise value
        if isinstance(value, httpx.Response):
            return value
        return httpx.Response(200, json=value)

    def factory(**kwargs):
        state["options"].append(kwargs)
        client = original(**kwargs, transport=httpx.MockTransport(handler))
        state["clients"].append(client)
        return client

    monkeypatch.setattr(status.httpx, "Client", factory)
    return state


def test_health_factory_no_clients_index_services_or_network_in_fresh_process(tmp_path):
    script = r"""
import builtins,os,socket,sys
from pathlib import Path
import httpx
from fastapi.testclient import TestClient
from docvernia.config import Settings
from docvernia.api import create_app
settings=Settings(root_dir=Path(sys.argv[1]))
os.environ["FASTAPI_OTEL_AUTO_CONFIGURE"]="true"
original=builtins.__import__
def guarded(name,*args,**kwargs):
    assert name not in {
        "docvernia.catalog","docvernia.search","docvernia.status","docvernia.local_models",
        "docvernia.answer"
    }
    return original(name,*args,**kwargs)
def blocked(*args,**kwargs): raise AssertionError("Health attempted resource access")
with TestClient(create_app(settings), base_url="http://127.0.0.1:8000") as client:
    builtins.__import__=guarded
    httpx.Client.__init__=blocked
    socket.socket.connect=blocked
    socket.socket.connect_ex=blocked
    socket.create_connection=blocked
    Path.open=blocked
    Path.read_bytes=blocked
    Path.iterdir=blocked
    Path.mkdir=blocked
    response=client.get("/health")
    assert response.status_code==200 and response.json()=={"status":"ok"}
    assert not any(name in sys.modules for name in (
        "docvernia.catalog","docvernia.search","docvernia.local_models","docvernia.answer",
        "chromadb","ollama"
    ))
print("PASS health no services/client/network/index")
"""
    result = subprocess.run(
        [sys.executable, "-c", script, str(tmp_path)], capture_output=True, text=True, timeout=30
    )
    assert result.returncode == 0, result.stderr
    assert "PASS health" in result.stdout
    assert not (tmp_path / "data").exists()


def test_exact_catalog_and_search_http_contracts_reuse_services(indexed):
    settings, _, corpus, _, models = indexed
    expected = DocumentCatalog(settings).list_documents()
    with TestClient(create_app(settings)) as client:
        response = client.get("/documents")
        assert response.status_code == 200
        assert response.json() == {"documents": [asdict(doc) for doc in expected]}
        for source, summary in zip(corpus.documents, expected, strict=True):
            response = client.get("/documents/" + summary.id)
            assert response.status_code == 200
            assert response.json() == asdict(summary) | {"text": source.text}
        # All hits avoid assuming a tie-break between identical HNSW candidates.
        hits = SearchService(settings).search(" original αβ ", 20)
        response = client.post("/search", json={"query": " original αβ ", "top_k": 20})
        assert response.status_code == 200 and response.json() == {
            "hits": [asdict(h) for h in hits]
        }
        assert models[-1].inputs == [" original αβ "] and models[-1].closed
        response = client.post("/search", json={"query": "original", "top_k": 2})
        assert response.status_code == 200 and len(response.json()["hits"]) == 2
        assert all(hit in [asdict(h) for h in hits] for hit in response.json()["hits"])
        response = client.post("/search", json={"query": "original"})
        assert (
            response.status_code == 200 and len(response.json()["hits"]) == settings.retrieval_top_k
        )
    with index_lock(settings.index_dir, exclusive=True), ai_lock(settings.index_dir):
        pass


def test_status_only_version_tags_unknown_residency_not_semantic_readiness(indexed, metadata):
    settings = indexed[0]
    with TestClient(create_app(settings)) as client:
        response = client.get("/status")
    assert response.status_code == 200
    assert response.json() == {
        "ollama": {"state": "reachable", "version": "0.40.13", "code": None},
        "models": {
            role: {
                "name": name,
                "downloaded": "present",
                "locality": "local",
                "residency": "unknown",
                "code": None,
            }
            for role, name in (("llm", "qwen3:4b"), ("embedding", "embeddinggemma:latest"))
        },
        "index": {
            "state": "catalog_validated",
            "documents": 2,
            "semantic_compatibility": "not_checked",
            "code": None,
        },
    }
    assert [r.url.path for r in metadata["requests"]] == ["/api/version", "/api/tags"]
    assert all(client.is_closed for client in metadata["clients"])
    assert all(
        o["trust_env"] is False and o["follow_redirects"] is False for o in metadata["options"]
    )
    assert metadata["options"][0]["timeout"] == settings.ollama_timeout_seconds
    assert not indexed[-1]  # No embeddings/model factories.


@pytest.mark.parametrize(
    "failure,code",
    [
        (httpx.ConnectError("SECRET /private"), "OLLAMA_UNREACHABLE"),
        (httpx.ReadTimeout("SECRET /private"), "OLLAMA_TIMEOUT"),
    ],
)
def test_status_unavailable_ollama_catalog_independent(indexed, metadata, failure, code):
    metadata["data"].update({path: failure for path in metadata["data"]})
    with TestClient(create_app(indexed[0])) as client:
        response = client.get("/status")
        assert client.get("/documents").status_code == 200
    data = response.json()
    assert response.status_code == 200 and data["ollama"] == {
        "state": "unavailable",
        "version": None,
        "code": code,
    }
    assert data["index"]["state"] == "catalog_validated"
    assert data["models"]["embedding"]["downloaded"] == "unknown"
    assert "SECRET" not in response.text and "/private" not in response.text
    assert all(client.is_closed for client in metadata["clients"])


@pytest.mark.parametrize(
    "role,model", [("llm", "qwen3:4b"), ("embedding", "embeddinggemma:latest")]
)
def test_status_one_model_missing_and_remote_duplicates(indexed, metadata, role, model):
    metadata["data"]["/api/tags"]["models"] = [
        m for m in metadata["data"]["/api/tags"]["models"] if m["name"] != model
    ]
    with TestClient(create_app(indexed[0])) as client:
        data = client.get("/status").json()
        assert data["models"][role]["downloaded"] == "missing"
        assert data["models"][role]["code"] == "MODEL_MISSING"
        assert data["ollama"]["state"] == "reachable"
        assert data["index"]["state"] == "catalog_validated"
        metadata["data"]["/api/tags"]["models"].extend(
            [{"name": model}, {"name": model, "remote_host": "https://SECRET.invalid"}]
        )
        response = client.get("/status")
        assert response.json()["models"][role]["locality"] == "remote"
        assert response.json()["models"][role]["code"] == "MODEL_REMOTE"
        assert "SECRET" not in response.text


@pytest.mark.parametrize(
    "path,payload",
    [
        ("/api/version", {}),
        ("/api/tags", []),
        ("/api/tags", {"models": [{"name": "embeddinggemma", "digest": "bad"}]}),
    ],
)
def test_status_partial_invalid_metadata_preserved(indexed, metadata, path, payload):
    metadata["data"][path] = payload
    with TestClient(create_app(indexed[0])) as client:
        data = client.get("/status").json()
    assert data["ollama"]["state"] == "reachable"
    assert data["ollama"]["code"] == "OLLAMA_INVALID_RESPONSE"
    assert data["index"]["state"] == "catalog_validated"
    if path == "/api/version":
        assert data["models"]["embedding"]["downloaded"] == "present"
    else:
        assert data["ollama"]["version"] == "0.40.13"
        assert data["models"]["llm"]["downloaded"] == "unknown"


def test_missing_index_status_200_documents_search_503_no_model_probe(
    tmp_path, metadata, monkeypatch
):
    settings = Settings(root_dir=tmp_path)
    monkeypatch.setattr(search, "create_embed_model", lambda _: pytest.fail("Model load"))
    with TestClient(create_app(settings)) as client:
        assert client.get("/health").json() == {"status": "ok"}
        data = client.get("/status").json()
        assert data["index"]["state"] == "missing" and data["index"]["code"] == "INDEX_MISSING"
        for response in (client.get("/documents"), client.post("/search", json={"query": "text"})):
            assert response.status_code == 503 and response.json()["code"] == "INDEX_MISSING"
    assert not settings.index_dir.exists()


def test_http_writer_busy_and_ai_busy_without_reacquiring_service_locks(indexed, metadata):
    settings = indexed[0]
    with TestClient(create_app(settings)) as client:
        with index_lock(settings.index_dir, exclusive=True):
            assert client.get("/status").json()["index"]["state"] == "busy"
            for response in (client.get("/documents"), client.post("/search", json={"query": "x"})):
                assert response.status_code == 409 and response.json()["code"] == "INDEX_BUSY"
        with index_lock(settings.index_dir), ai_lock(settings.index_dir):
            response = client.post("/search", json={"query": "x"})
            assert response.status_code == 409 and response.json()["code"] == "AI_BUSY"
            assert client.get("/documents").status_code == 200
            assert client.get("/status").json()["index"]["state"] == "catalog_validated"


@pytest.mark.parametrize(
    "body",
    [
        None,
        [],
        {},
        {"query": 1},
        {"query": True},
        {"query": ""},
        {"query": " "},
        {"query": "x\x00y"},
        {"query": "\ud800"},
        {"query": "x" * 2001},
        {"query": "x", "top_k": 0},
        {"query": "x", "top_k": 21},
        {"query": "x", "top_k": True},
        {"query": "x", "top_k": 1.0},
        {"query": "x", "top_k": "2"},
        {"query": "x", "SECRET/private": "secret"},
    ],
)
def test_invalid_search_body_safe_422_before_services(tmp_path, monkeypatch, body):
    service_inputs = (
        {"query": " "},
        {"query": "x\x00y"},
        {"query": "\ud800"},
        {"query": "x" * 2001},
    )
    if body not in service_inputs:
        monkeypatch.setattr(
            search, "SearchService", lambda _: pytest.fail("Invalid HTTP input reached service")
        )
    with TestClient(create_app(Settings(root_dir=tmp_path))) as client:
        response = client.post(
            "/search", content=json.dumps(body), headers={"content-type": "application/json"}
        )
    assert response.status_code == 422
    assert (
        set(response.json()) == {"code", "message", "details"} and response.json()["details"] == {}
    )
    assert (
        "SECRET" not in response.text
        and "private" not in response.text
        and "secret" not in response.text
    )
    assert not (tmp_path / "data").exists()


@pytest.mark.parametrize("raw", [b'{"SECRET/private":', b"\xff"])
def test_malformed_json_encoding_safe_input_response(tmp_path, raw):
    with TestClient(create_app(Settings(root_dir=tmp_path))) as client:
        response = client.post("/search", content=raw, headers={"content-type": "application/json"})
    assert response.status_code == 422 and response.json()["details"] == {}
    assert "SECRET" not in response.text and "private" not in response.text


@pytest.mark.parametrize(
    "url",
    [
        "/documents/not-an-id",
        "/documents/%2e%2e%2fprivate",
        "/documents/C%3A%5Cprivate",
        "/documents/doc_" + "f" * 64 + "%0A",
    ],
)
def test_document_paths_rejected_without_catalog(tmp_path, monkeypatch, url):
    monkeypatch.setattr(
        catalog, "DocumentCatalog", lambda _: pytest.fail("Invalid ID reached corpus")
    )
    with TestClient(create_app(Settings(root_dir=tmp_path))) as client:
        response = client.get(url)
    assert response.status_code in (404, 422) and response.json()["details"] == {}
    assert "private" not in response.text


def test_unknown_document_404_and_current_source_change_503(indexed):
    settings = indexed[0]
    with TestClient(create_app(settings)) as client:
        response = client.get("/documents/doc_" + "f" * 64)
        assert response.status_code == 404 and response.json()["code"] == "CATALOG_NOT_FOUND"
        (settings.docs_dir / "b.md").write_text("changed source")
        response = client.get("/documents")
        assert response.status_code == 503 and response.json()["code"] == "INDEX_INCOMPATIBLE"
        assert str(settings.docs_dir) not in response.text


@pytest.mark.parametrize(
    "code,expected",
    [
        ("EMBED_TIMEOUT", 503),
        ("MODEL_MISSING", 503),
        ("INDEX_INCOMPATIBLE", 503),
        ("EMBED_INPUT_INVALID", 500),
        ("INDEX_INPUT", 500),
        ("SEARCH_FAILED", 500),
        ("SECRET /private", 500),
    ],
)
def test_service_error_allowlist_never_echoes_exception(tmp_path, monkeypatch, code, expected):
    def fail(*args):
        raise SearchError(code, "SECRET /private provider query stack trace")

    monkeypatch.setattr(SearchService, "search", fail)
    with TestClient(create_app(Settings(root_dir=tmp_path))) as client:
        response = client.post("/search", json={"query": "private question"})
    assert response.status_code == expected
    assert response.json()["code"] == ("INTERNAL_ERROR" if code == "SECRET /private" else code)
    assert (
        "SECRET" not in response.text
        and "private" not in response.text
        and "stack" not in response.text
    )


@pytest.mark.parametrize("endpoint", ["/documents", "/status", "/search"])
def test_unexpected_errors_safe_500(tmp_path, monkeypatch, endpoint):
    def fail(*args):
        raise RuntimeError("SECRET /private provider query traceback")

    if endpoint == "/status":
        monkeypatch.setattr(status, "inspect_status", fail)
    elif endpoint == "/documents":
        monkeypatch.setattr(DocumentCatalog, "list_documents", fail)
    else:
        monkeypatch.setattr(SearchService, "search", fail)
    with TestClient(
        create_app(Settings(root_dir=tmp_path)), raise_server_exceptions=False
    ) as client:
        response = (
            client.post(endpoint, json={"query": "private"})
            if endpoint == "/search"
            else client.get(endpoint)
        )
    assert response.status_code == 500 and response.json() == json.loads(
        error_response("INTERNAL_ERROR").body
    )
    assert "SECRET" not in response.text and "private" not in response.text


def test_openapi_disabled_ui_and_ask_contract(tmp_path):
    with TestClient(create_app(Settings(root_dir=tmp_path))) as client:
        schema = client.get("/openapi.json").json()
        assert set(schema["paths"]) == {
            "/health",
            "/status",
            "/documents",
            "/documents/{document_id}",
            "/search",
            "/ask",
        }
        assert schema["components"]["schemas"]["SearchRequest"]["additionalProperties"] is False
        assert schema["components"]["schemas"]["AskRequest"]["additionalProperties"] is False
        for path in ("/docs", "/redoc"):
            response = client.get(path)
            assert response.status_code == 404 and response.json()["details"] == {}
        response = client.get("/search")
        assert response.status_code == 405 and response.headers["allow"] == "POST"


@pytest.mark.parametrize(
    "failure", [DoctorError("MODEL_MISSING", "SECRET"), EmbeddingError("EMBED_TIMEOUT", "SECRET")]
)
def test_real_search_composition_maps_dependency_failure_and_closes(indexed, monkeypatch, failure):
    settings = indexed[0]
    if isinstance(failure, DoctorError):

        def fail_identity(settings):
            raise failure

        monkeypatch.setattr(search, "embedding_identity", fail_identity)
    else:

        def fail_embedding(self, query):
            raise failure

        monkeypatch.setattr(FakeModel, "get_query_embedding", fail_embedding)
    with TestClient(create_app(settings)) as client:
        response = client.post("/search", json={"query": "original"})
    assert response.status_code == 503 and response.json()["code"] == failure.code
    assert "SECRET" not in response.text
    assert all(model.closed for model in indexed[-1])
    with index_lock(settings.index_dir, exclusive=True), ai_lock(settings.index_dir):
        pass


@pytest.mark.parametrize("endpoint", ["/documents", "/search", "/status"])
def test_invalid_utf8_sources_are_expected_unavailability(indexed, metadata, endpoint):
    settings = indexed[0]
    (settings.docs_dir / "b.md").write_bytes(b"\xff SECRET /private")
    with TestClient(create_app(settings), raise_server_exceptions=False) as client:
        response = (
            client.post(endpoint, json={"query": "original"})
            if endpoint == "/search"
            else client.get(endpoint)
        )
    if endpoint == "/status":
        assert response.status_code == 200
        assert response.json()["index"]["state"] == "unavailable"
        assert response.json()["index"]["code"] == "INVALID_UTF8"
    else:
        assert response.status_code == 503 and response.json()["code"] == "INVALID_UTF8"
    assert "SECRET" not in response.text and "/private" not in response.text
    assert str(settings.docs_dir) not in response.text


def test_query_dimension_incompatibility_http_503(indexed, monkeypatch):
    def wrong_dimension(settings):
        model = FakeModel()
        model.vector = [1.0, 0.0, 0.0, 0.0]
        return model

    monkeypatch.setattr(search, "create_embed_model", wrong_dimension)
    with TestClient(create_app(indexed[0])) as client:
        response = client.post("/search", json={"query": "original"})
    assert response.status_code == 503 and response.json()["code"] == "INDEX_INCOMPATIBLE"


def test_status_invalid_metadata_unknown_and_changed_corpus(indexed, metadata):
    metadata["data"]["/api/version"] = []
    metadata["data"]["/api/tags"] = httpx.Response(200, content=b"not-json SECRET")
    (indexed[0].docs_dir / "b.md").write_text("modified")
    with TestClient(create_app(indexed[0])) as client:
        response = client.get("/status")
    data = response.json()
    assert response.status_code == 200 and data["ollama"]["state"] == "unknown"
    assert data["models"]["embedding"]["downloaded"] == "unknown"
    assert data["index"]["state"] == "unavailable"
    assert data["index"]["code"] == "INDEX_INCOMPATIBLE"
    assert "SECRET" not in response.text


def test_configured_question_limit_is_not_fixed_http_2000(tmp_path):
    with TestClient(create_app(Settings(root_dir=tmp_path, max_question_chars=4))) as client:
        response = client.post("/search", json={"query": "abcde"})
    assert response.status_code == 422 and response.json()["code"] == "SEARCH_INPUT"
    assert not (tmp_path / "data").exists()


def test_status_metadata_credentials_proxies_and_redirects_not_inherited(
    indexed, metadata, monkeypatch
):
    for name in ("OLLAMA_API_KEY", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"):
        monkeypatch.setenv(name, "SECRET")
    metadata["data"]["/api/tags"] = httpx.Response(
        307, headers={"location": "https://SECRET.invalid"}
    )
    with TestClient(create_app(indexed[0])) as client:
        response = client.get("/status")
    assert response.status_code == 200 and response.json()["ollama"]["code"] == "OLLAMA_HTTP_ERROR"
    assert len(metadata["requests"]) == 2 and "SECRET" not in response.text
    assert response.json()["index"]["state"] == "catalog_validated"
