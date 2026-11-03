"""Contratos del servicio y transporte real del adaptador, siempre sin red."""

import asyncio
import json
import os
from collections.abc import Iterator
from dataclasses import FrozenInstanceError, dataclass, field

import httpx
import pytest
from llama_index.core import Settings as LlamaSettings
from ollama import ResponseError

from docvernia.config import Settings
from docvernia.embeddings import EmbeddingError, EmbeddingService
from docvernia.local_models import create_embed_model


@dataclass
class HTTP:
    responses: list[object] = field(default_factory=list)
    requests: list[httpx.Request] = field(default_factory=list)
    options: list[dict] = field(default_factory=list)
    clients: list[httpx.Client] = field(default_factory=list)
    async_clients: list[httpx.AsyncClient] = field(default_factory=list)

    def respond(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        response = self.responses.pop(0) if self.responses else {"embeddings": [[1.0, 2, -3]]}
        if isinstance(response, Exception):
            raise response
        if isinstance(response, httpx.Response):
            return response
        return httpx.Response(200, json=response)


@pytest.fixture
def http(monkeypatch: pytest.MonkeyPatch) -> Iterator[HTTP]:
    fake = HTTP()
    sync_type, async_type = httpx.Client, httpx.AsyncClient
    transport = httpx.MockTransport(fake.respond)

    def sync(*args: object, **kwargs: object) -> httpx.Client:
        fake.options.append(dict(kwargs))
        client = sync_type(*args, **kwargs, transport=transport)
        fake.clients.append(client)
        return client

    def asynchronous(*args: object, **kwargs: object) -> httpx.AsyncClient:
        fake.options.append(dict(kwargs))
        client = async_type(*args, **kwargs, transport=transport)
        fake.async_clients.append(client)
        return client

    monkeypatch.setattr(httpx, "Client", sync)
    monkeypatch.setattr(httpx, "AsyncClient", asynchronous)
    yield fake
    for client in fake.clients:
        client.close()

    async def close() -> None:
        for client in fake.async_clients:
            await client.aclose()

    asyncio.run(close())


def test_explicit_factory_no_probe_and_measured_dimension(http: HTTP) -> None:
    before = dict(vars(LlamaSettings))
    model = create_embed_model(Settings())
    with EmbeddingService(model) as service:
        assert service.dimension is None and not http.requests
        result = service.embed_texts(["  Español 😀\r\n", "code: print('ok')"])
        assert result.model_name == "embeddinggemma"
        assert result.dimension == service.dimension == 3  # No dimensión del modelo hardcodeada.
        assert result.vectors == ((1.0, 2.0, -3.0), (1.0, 2.0, -3.0))
        with pytest.raises(FrozenInstanceError):
            result.dimension = 1
        with pytest.raises(TypeError):
            result.vectors[0][0] = 9
        assert len(http.requests) == 2  # Sin probe, GET/show/pull/generación ni retries.
        for request, text in zip(http.requests, ["Español 😀", "code: print('ok')"], strict=True):
            assert request.method == "POST"
            assert str(request.url) == "http://127.0.0.1:11434/api/embed"
            payload = json.loads(request.content)
            assert payload == {
                "model": "embeddinggemma",
                "input": [text],
                "truncate": False,
                "options": {},
                "keep_alive": 0,
            }
            assert "dimensions" not in payload
        assert model.embed_batch_size == 1
    assert http.clients[0].is_closed
    assert vars(LlamaSettings) == before


def test_genuine_query_and_text_instructions(http: HTTP) -> None:
    model = create_embed_model(Settings())
    model.query_instruction, model.text_instruction = "query:", "document:"
    with EmbeddingService(model) as service:
        query = service.embed_query("  pregunta  ")
        text = service.embed_texts(["  documento  "])
        assert query.dimension == text.dimension == 3
    assert [json.loads(r.content)["input"] for r in http.requests] == [
        ["query: pregunta"],
        ["document: documento"],
    ]


def test_timeout_and_privacy_reach_actual_embed_request(http: HTTP, monkeypatch) -> None:
    for name, value in {
        "OLLAMA_API_KEY": "sensitive-key-never-send",
        "OLLAMA_HOST": "https://outside.invalid",
        "HTTP_PROXY": "http://proxy.invalid",
        "HTTPS_PROXY": "http://proxy.invalid",
        "SSL_CERT_FILE": "/missing/sensitive-cert",
        "OPENAI_API_KEY": "sensitive-openai",
    }.items():
        monkeypatch.setenv(name, value)
    settings = Settings(ollama_base_url="http://[::1]:11500", ollama_timeout_seconds=31)
    model = create_embed_model(settings)
    with EmbeddingService(model) as service:
        service.embed_query("público")
    assert len(http.options) == 2
    assert all(
        o["timeout"] == 31 and not o["trust_env"] and not o["follow_redirects"]
        for o in http.options
    )
    request = http.requests[0]
    assert request.url.host == "::1" and request.url.port == 11500
    assert "authorization" not in request.headers and "proxy-authorization" not in request.headers
    assert "sensitive" not in str(request.headers)
    assert os.environ["OLLAMA_API_KEY"] == "sensitive-key-never-send"


@pytest.mark.parametrize(
    "value",
    [
        None,
        "documento",
        b"documento",
        [],
        [""],
        [" \r\n"],
        ["válido", ""],
        [None],
        [1],
        [True],
        ["x\x00y"],
        ["\ud800"],
    ],
)
def test_invalid_inputs_fail_before_network(http: HTTP, value: object) -> None:
    with EmbeddingService(create_embed_model(Settings())) as service:
        with pytest.raises(EmbeddingError, match="EMBED_INPUT_INVALID"):
            service.embed_texts(value)
        assert service.dimension is None and not http.requests


@pytest.mark.parametrize("value", [None, "", " \n", 1, True, "\x00", "\udfff"])
def test_invalid_query_before_network(http: HTTP, value: object) -> None:
    with EmbeddingService(create_embed_model(Settings())) as service:
        with pytest.raises(EmbeddingError, match="EMBED_INPUT_INVALID"):
            service.embed_query(value)
        assert not http.requests


@pytest.mark.parametrize("value", [0, -1, True, False, 1.0, "3"])
def test_expected_dimension_validation(http: HTTP, value: object) -> None:
    model = create_embed_model(Settings())
    try:
        with pytest.raises(ValueError, match="entero positivo"):
            EmbeddingService(model, expected_dimension=value)
        assert not http.requests
    finally:
        model.close()


@pytest.mark.parametrize("expected", [1, 2, 4, 769])
def test_expected_dimension_does_not_reduce_output(http: HTTP, expected: int) -> None:
    with EmbeddingService(create_embed_model(Settings()), expected_dimension=expected) as service:
        assert service.dimension is None
        with pytest.raises(EmbeddingError, match="EMBED_DIMENSION_MISMATCH"):
            service.embed_query("texto")
        assert service.dimension is None
        assert "dimensions" not in json.loads(http.requests[0].content)


def test_dimension_set_only_after_entire_operation(http: HTTP) -> None:
    http.responses = [{"embeddings": [[1, 2]]}, {"embeddings": [[1, 2, 3]]}]
    with EmbeddingService(create_embed_model(Settings())) as service:
        with pytest.raises(EmbeddingError, match="EMBED_DIMENSION_MISMATCH"):
            service.embed_texts(["uno", "dos"])
        assert service.dimension is None
        assert service.embed_query("recuperar").dimension == 3
        http.responses = [{"embeddings": [[1, 2]]}]
        with pytest.raises(EmbeddingError, match="EMBED_DIMENSION_MISMATCH"):
            service.embed_texts(["cambio posterior"])
        assert service.dimension == 3


def test_expected_dimension_success_still_measured(http: HTTP) -> None:
    with EmbeddingService(create_embed_model(Settings()), expected_dimension=3) as service:
        assert service.dimension is None
        assert service.embed_query("texto").dimension == service.dimension == 3


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"embeddings": None},
        {"embeddings": "secret"},
        {"embeddings": []},
        {"embeddings": [[1], [2]]},
        {"embeddings": [None]},
        {"embeddings": [[]]},
        {"embeddings": [[0, 0.0, -0.0]]},
        {"embeddings": [[True, 2]]},
        {"embeddings": [["1.5", 2]]},
        {"embeddings": [[None]]},
        {"embeddings": [{"a": 1}]},
        {"embeddings": [[{"a": 1}]]},
        [],
        None,
        {"error": "sensitive-server-error"},
    ],
)
@pytest.mark.parametrize("query", [False, True])
def test_bad_raw_responses_rejected_before_sdk_coercion(
    http: HTTP, body: object, query: bool
) -> None:
    http.responses = [body]
    with EmbeddingService(create_embed_model(Settings())) as service:
        with pytest.raises(EmbeddingError, match="EMBED_INVALID_RESPONSE") as error:
            if query:
                service.embed_query("sensitive-document")
            else:
                service.embed_texts(["sensitive-document"])
        assert "sensitive" not in str(error.value)
        assert service.dimension is None and len(http.requests) == 1
    assert http.clients[0].is_closed


@pytest.mark.parametrize(
    "raw",
    [
        b'{"embeddings":[[NaN]]}',
        b'{"embeddings":[[Infinity]]}',
        b'{"embeddings":[[-Infinity]]}',
        b'{"embeddings":[[1e9999]]}',
        b'{"embeddings":[[' + b"9" * 400 + b"]]}",
        b"not-json sensitive",
        b"\xff",
    ],
)
def test_nonfinite_overflow_and_invalid_json(http: HTTP, raw: bytes) -> None:
    http.responses = [httpx.Response(200, content=raw)]
    with EmbeddingService(create_embed_model(Settings())) as service:
        with pytest.raises(EmbeddingError, match="EMBED_INVALID_RESPONSE"):
            service.embed_query("texto")
        assert service.dimension is None


@pytest.mark.parametrize(
    ("failure", "code"),
    [
        (httpx.ReadTimeout("sensitive timeout"), "EMBED_TIMEOUT"),
        (httpx.ConnectTimeout("sensitive timeout"), "EMBED_TIMEOUT"),
        (httpx.ConnectError("sensitive host"), "EMBED_UNAVAILABLE"),
        (httpx.RemoteProtocolError("sensitive protocol"), "EMBED_UNAVAILABLE"),
        (httpx.Response(404, json={"error": "sensitive-model"}), "EMBED_MODEL_MISSING"),
        (httpx.Response(400, json={"error": "sensitive-context-overflow"}), "EMBED_HTTP_ERROR"),
        (httpx.Response(500, text="sensitive-server"), "EMBED_HTTP_ERROR"),
        (
            httpx.Response(307, headers={"Location": "https://sensitive.invalid"}),
            "EMBED_HTTP_ERROR",
        ),
        (httpx.Response(204), "EMBED_INVALID_RESPONSE"),
    ],
)
def test_transport_errors_no_fallback_retry_or_raw_details(http: HTTP, failure, code: str) -> None:
    http.responses = [failure]
    with EmbeddingService(create_embed_model(Settings())) as service:
        with pytest.raises(EmbeddingError) as error:
            service.embed_texts(["sensitive-document"])
        assert error.value.code == code
        assert "sensitive" not in str(error.value)
        assert error.value.__suppress_context__
        assert service.dimension is None and len(http.requests) == 1
        assert http.requests[0].url.host == "127.0.0.1"
    assert http.clients[0].is_closed


@pytest.mark.parametrize("body", [[], None, "sensitive-body", 0, True])
@pytest.mark.parametrize("status", [500, 404, 400, 307])
def test_nonobject_json_http_error_is_controlled(http: HTTP, status: int, body: object) -> None:
    http.responses = [
        httpx.Response(
            status, content=json.dumps(body), headers={"Content-Type": "application/json"}
        )
    ]
    with EmbeddingService(create_embed_model(Settings())) as service:
        with pytest.raises(EmbeddingError, match="EMBED_INVALID_RESPONSE") as error:
            service.embed_query("sensitive-input")
        assert "sensitive" not in str(error.value)
        assert error.value.__suppress_context__
        assert service.dimension is None and len(http.requests) == 1
    assert http.clients[0].is_closed


def test_later_http_failure_does_not_publish_dimension(http: HTTP) -> None:
    http.responses = [{"embeddings": [[1, 2]]}, httpx.ReadTimeout("private")]
    with EmbeddingService(create_embed_model(Settings())) as service:
        with pytest.raises(EmbeddingError, match="EMBED_TIMEOUT"):
            service.embed_texts(["primero", "segundo", "no se envía"])
        assert service.dimension is None and len(http.requests) == 2


def test_closed_and_idempotent_cleanup(http: HTTP) -> None:
    service = EmbeddingService(create_embed_model(Settings()))
    service.close()
    service.close()
    with pytest.raises(EmbeddingError, match="EMBED_CLOSED"):
        service.embed_query("texto")
    with pytest.raises(EmbeddingError, match="EMBED_CLOSED"):
        service.__enter__()
    assert not http.requests and http.clients[0].is_closed


def test_busy_guard_and_no_state_change(http: HTTP) -> None:
    service = EmbeddingService(create_embed_model(Settings()))
    assert service._lock.acquire(blocking=False)
    try:
        with pytest.raises(EmbeddingError, match="EMBED_BUSY"):
            service.embed_query("texto")
        with pytest.raises(EmbeddingError, match="EMBED_BUSY"):
            service.close()
        assert not http.requests and service.dimension is None
    finally:
        service._lock.release()
        service.close()


@pytest.mark.parametrize("query", [False, True])
@pytest.mark.parametrize(
    "body", [{"embeddings": [[1, 2]]}, {"embeddings": [["1", 2]]}, {"embeddings": [[1], [2]]}]
)
def test_async_adapter_uses_same_raw_policy_and_truncation(http: HTTP, query: bool, body) -> None:
    http.responses = [body]
    model = create_embed_model(Settings())

    async def run() -> None:
        try:
            if body == {"embeddings": [[1, 2]]}:
                result = (
                    await model.aget_query_embedding(" query ")
                    if query
                    else await model.aget_text_embedding(" text ")
                )
                assert result == [1.0, 2.0]
            else:
                with pytest.raises(EmbeddingError, match="EMBED_INVALID_RESPONSE"):
                    if query:
                        await model.aget_query_embedding("query")
                    else:
                        await model.aget_text_embedding("text")
        finally:
            await model.aclose()

    asyncio.run(run())
    assert len(http.requests) == 1
    assert json.loads(http.requests[0].content)["truncate"] is False
    assert http.clients[0].is_closed and http.async_clients[0].is_closed


def test_direct_multi_batch_cardinality_before_indexing(http: HTTP) -> None:
    model = create_embed_model(Settings())
    http.responses = [{"embeddings": [[1, 2], [3, 4]]}]
    assert model.get_general_text_embeddings(["a", "b"]) == [[1.0, 2.0], [3.0, 4.0]]
    http.responses = [{"embeddings": [[1, 2]]}]
    try:
        with pytest.raises(EmbeddingError, match="EMBED_INVALID_RESPONSE"):
            model.get_general_text_embeddings(["a", "b"])
    finally:
        model.close()


@dataclass
class BadBackend:
    """El servicio valida incluso un backend inyectado que incumple su protocolo."""

    value: object
    model_name: str = "explicit-test-backend"
    closed: bool = False

    def get_text_embedding_batch(self, *args, **kwargs):
        if isinstance(self.value, Exception):
            raise self.value
        return self.value

    def close(self) -> None:
        self.closed = True


@pytest.mark.parametrize(
    "value",
    [
        [[True]],
        [["1"]],
        [[float("nan")]],
        [[0]],
        [],
        [[1], [2]],
        [[1], []],
        ResponseError("private", 500),
    ],
)
def test_service_does_not_trust_injected_backend(value: object) -> None:
    backend = BadBackend(value)
    with EmbeddingService(backend) as service:
        with pytest.raises(EmbeddingError):
            service.embed_texts(["texto"])
        assert service.dimension is None
    assert backend.closed
