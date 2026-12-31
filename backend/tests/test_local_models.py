"""Verify construction and HTTP policy with a simulated transport, without inference."""

import asyncio
import os
from collections.abc import Iterator
from dataclasses import dataclass, field

import httpx
import pytest
from llama_index.core import Settings as LlamaSettings
from llama_index.embeddings.ollama import OllamaEmbedding
from llama_index.llms.ollama import Ollama
from ollama import ResponseError

from docvernia.config import Settings
from docvernia.local_models import create_embed_model, create_llm


@dataclass
class FakeHTTP:
    requests: list[httpx.Request] = field(default_factory=list)
    options: list[dict] = field(default_factory=list)
    clients: list[httpx.Client] = field(default_factory=list)
    async_clients: list[httpx.AsyncClient] = field(default_factory=list)
    redirect: bool = False

    def respond(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if self.redirect:
            return httpx.Response(307, headers={"Location": "https://outside.invalid/api/tags"})
        return httpx.Response(200, json={"models": []})


@pytest.fixture
def fake_http(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeHTTP]:
    """Intercept public constructors used by Ollama, keeping real HTTPX."""
    fake = FakeHTTP()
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

    async def close_async() -> None:
        for client in fake.async_clients:
            await client.aclose()

    asyncio.run(close_async())


def test_local_objects_explicit_and_no_global_settings(fake_http: FakeHTTP) -> None:
    # Reading internal storage avoids triggering LlamaIndex lazy getters.
    global_before = dict(vars(LlamaSettings))
    settings = Settings()
    llm = create_llm(settings)
    embed = create_embed_model(settings)
    assert isinstance(llm, Ollama)
    assert isinstance(embed, OllamaEmbedding)
    assert llm.model == "qwen3:4b"
    assert embed.model_name == "embeddinggemma"
    assert llm.base_url == embed.base_url == str(settings.ollama_base_url)
    assert llm.context_window == 8192
    assert llm.request_timeout == 120
    assert llm.temperature == 0
    assert llm.thinking is False
    assert llm.keep_alive == embed.keep_alive == 0
    assert llm._model_kwargs == {"temperature": 0.0, "num_ctx": 8192, "num_predict": 512}
    assert llm.metadata.context_window == 8192  # no implicit show()
    assert embed.embed_batch_size == 1
    assert not fake_http.requests
    assert vars(LlamaSettings) == global_before
    assert len(fake_http.options) == 4
    for options in fake_http.options:
        assert options["trust_env"] is False
        assert options["follow_redirects"] is False
        assert options["timeout"] == 120


def test_custom_config_reaches_adapters(fake_http: FakeHTTP) -> None:
    settings = Settings(
        ollama_base_url="http://[::1]:11500",
        llm_model="qwen3:8b",
        embed_model="embeddinggemma:latest",
        llm_context_size=2048,
        llm_max_output_tokens=256,
        ollama_timeout_seconds=45,
    )
    llm = create_llm(settings)
    embed = create_embed_model(settings)
    assert llm.model == "qwen3:8b"
    assert embed.model_name == "embeddinggemma:latest"
    assert llm._model_kwargs["num_ctx"] == 2048
    assert llm._model_kwargs["num_predict"] == 256
    assert llm.base_url == embed.base_url == "http://[::1]:11500/"
    assert all(option["timeout"] == 45 for option in fake_http.options)
    assert not fake_http.requests


def test_no_external_credentials_or_proxy_transmitted(
    fake_http: FakeHTTP, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("OLLAMA_API_KEY", "secret-never-send")
    monkeypatch.setenv("OPENAI_API_KEY", "external-secret")
    monkeypatch.setenv("OLLAMA_HOST", "https://outside.invalid")
    monkeypatch.setenv("HTTP_PROXY", "http://proxy.invalid:9999")
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.invalid:9999")
    monkeypatch.setenv("SSL_CERT_FILE", "/does/not/exist/cert.pem")
    llm = create_llm(Settings())
    embed = create_embed_model(Settings())
    assert not fake_http.requests
    llm.client.list()
    # The embeddings adapter does not expose its clients publicly; checking the
    # sync/async transport in these pinned SDKs does not generate embeddings.
    embed._client.list()

    async def send_async() -> None:
        await llm.async_client.list()
        await embed._async_client.list()

    asyncio.run(send_async())
    assert len(fake_http.requests) == 4
    for request in fake_http.requests:
        assert str(request.url) == "http://127.0.0.1:11434/api/tags"
        assert "authorization" not in request.headers
        assert "proxy-authorization" not in request.headers
        assert "secret" not in str(request.headers)
    assert os.environ["OLLAMA_API_KEY"] == "secret-never-send"
    assert os.environ["OLLAMA_HOST"] == "https://outside.invalid"


@pytest.mark.parametrize("kind", ["llm", "embed"])
def test_redirect_not_followed_sync_or_async(fake_http: FakeHTTP, kind: str) -> None:
    fake_http.redirect = True
    if kind == "llm":
        model = create_llm(Settings())
        sync, asynchronous = model.client, model.async_client
    else:
        model = create_embed_model(Settings())
        sync, asynchronous = model._client, model._async_client
    with pytest.raises(ResponseError):
        sync.list()

    async def send_async() -> None:
        with pytest.raises(ResponseError):
            await asynchronous.list()

    asyncio.run(send_async())
    assert len(fake_http.requests) == 2
    assert all(request.url.host == "127.0.0.1" for request in fake_http.requests)


@pytest.mark.parametrize(
    "name,text,query",
    [
        ("embeddinggemma", "body", "why"),
        ("embeddinggemma:latest", "body", "why"),
        (
            "embeddinggemma-2:270m",
            "title: none | text: body",
            "task: search result | query: why",
        ),
    ],
)
def test_retrieval_prompts_only_for_documented_model(
    fake_http: FakeHTTP, monkeypatch: pytest.MonkeyPatch, name: str, text: str, query: str
) -> None:
    embed = create_embed_model(Settings(embed_model=name))
    sent: list[str] = []

    def record(self, texts: list[str]) -> list[list[float]]:
        sent.extend(texts)
        return [[1.0] for _ in texts]

    monkeypatch.setattr(type(embed), "get_general_text_embeddings", record)
    embed.get_text_embedding_batch(["body"])
    embed.get_query_embedding("why")
    assert sent == [text, query]
