"""Explicit construction of local adapters; it runs no inference or pull.

Do not modify llama_index.core.Settings: future services must receive these
objects explicitly, never letting LlamaIndex pick a default provider.
"""

import json
from collections.abc import Generator

import httpx
from llama_index.embeddings.ollama import OllamaEmbedding
from llama_index.llms.ollama import Ollama
from ollama import AsyncClient, Client

from docvernia.config import Settings
from docvernia.embeddings import EmbeddingError, _validated_vectors
from docvernia.manifest import canonical_model

# Retrieval prompts documented for EmbeddingGemma 2. Other models keep receiving plain text:
# changing what a model is sent requires reindexing, and the manifest records only its name/digest.
EMBED_INSTRUCTIONS = {
    "embeddinggemma-2": {
        "text_instruction": "title: none | text:",
        "query_instruction": "task: search result | query:",
    }
}


def _strip_credentials(request: httpx.Request) -> None:
    request.headers.pop("authorization", None)
    request.headers.pop("proxy-authorization", None)


class _NoExternalCredentials(httpx.Auth):
    """The Ollama SDK inherits OLLAMA_API_KEY; remove it before anything is sent.

    HTTPX adapts auth_flow to sync and async. os.environ and the SDK are not modified;
    trust_env=False also avoids proxies, netrc and ambient TLS configuration.
    """

    def auth_flow(self, request: httpx.Request) -> Generator[httpx.Request]:
        _strip_credentials(request)
        yield request


class _EmbeddingHTTPPolicy(httpx.Auth):
    """Sync/async policy: no credentials and the raw response validated before the SDK.

    Auth is the public point shared by both clients of this integration.
    requires_response_body avoids sync hooks that are incompatible with the async client.
    Do not change the LLM policy nor log bodies/headers.
    """

    requires_request_body = True
    requires_response_body = True

    def auth_flow(self, request: httpx.Request) -> Generator[httpx.Request, httpx.Response, None]:
        _strip_credentials(request)
        response = yield request
        if request.url.path == "/api/embed" and response.is_success:
            try:
                body = response.json()
                sent = json.loads(request.content)
            except ValueError:
                raise EmbeddingError("EMBED_INVALID_RESPONSE", "Invalid JSON.") from None
            if not isinstance(body, dict):
                raise EmbeddingError("EMBED_INVALID_RESPONSE", "Invalid response.")
            count = len(sent["input"]) if isinstance(sent["input"], list) else 1
            _validated_vectors(body.get("embeddings"), count)


class LocalOllamaEmbedding(OllamaEmbedding):
    """Minimal extension of the pinned adapter: do not truncate nor lose cardinality.

    Only here are the integration's private clients accessed, not the HTTPX SDK's.
    Ollama Client.close/AsyncClient.close are public methods in the pinned SDK.
    """

    def get_general_text_embeddings(self, texts: list[str]) -> list[list[float]]:
        response = self._client.embed(
            model=self.model_name,
            input=texts,
            truncate=False,
            options=self.ollama_additional_kwargs,
            keep_alive=self.keep_alive,
        )
        return [list(v) for v in _validated_vectors(response.embeddings, len(texts))]

    async def aget_general_text_embeddings(self, texts: list[str]) -> list[list[float]]:
        response = await self._async_client.embed(
            model=self.model_name,
            input=texts,
            truncate=False,
            options=self.ollama_additional_kwargs,
            keep_alive=self.keep_alive,
        )
        return [list(v) for v in _validated_vectors(response.embeddings, len(texts))]

    def get_general_text_embedding(self, texts: str) -> list[float]:
        return self.get_general_text_embeddings([texts])[0]

    async def aget_general_text_embedding(self, prompt: str) -> list[float]:
        return (await self.aget_general_text_embeddings([prompt]))[0]

    def close(self) -> None:
        """Close sync; the sync service never opens connections in the async client."""
        self._client.close()

    async def aclose(self) -> None:
        """Whoever uses async methods must await this cleanup, in the same event loop."""
        try:
            self.close()
        finally:
            await self._async_client.close()


class LLMResponseError(ValueError):
    """Invalid raw response, before SDK coercions; never includes the payload."""


class _LLMHTTPPolicy(_NoExternalCredentials):
    requires_request_body = True
    requires_response_body = True

    def __init__(self, model: str) -> None:
        self._model = canonical_model(model)

    def auth_flow(self, request: httpx.Request) -> Generator[httpx.Request, httpx.Response, None]:
        _strip_credentials(request)
        if request.url.path == "/api/chat":
            # SDK 0.6.3 does not expose these server 0.40.13 fields. Rebuild
            # with the public HTTPX API, without touching _client/_request nor private headers.
            body = json.loads(request.read())
            body.update(truncate=False, shift=False)
            headers = request.headers.copy()
            headers.pop("content-length", None)
            headers.pop("transfer-encoding", None)
            request = httpx.Request(
                request.method,
                request.url,
                headers=headers,
                content=json.dumps(body, ensure_ascii=True, separators=(",", ":")).encode(),
                extensions=request.extensions,
            )
        response = yield request
        if request.url.path == "/api/tags" and response.is_success:
            # The SDK also omits remote_host/remote_model from the tags.
            try:
                tags = response.json()
                models = tags["models"]
                if not isinstance(models, list):
                    raise ValueError
                for model in models:
                    name = model.get("model") or model.get("name")
                    if canonical_model(name) == self._model and (
                        model.get("remote_host") or model.get("remote_model")
                    ):
                        raise LLMResponseError("LLM_PROFILE")
            except (ValueError, KeyError, TypeError, AttributeError):
                raise LLMResponseError("LLM_PROFILE") from None
        if request.url.path == "/api/show" and response.is_success:
            # The SDK ShowResponse omits system/messages: check the raw response first.
            try:
                shown = response.json()
            except ValueError:
                raise LLMResponseError("LLM_PROFILE") from None
            if not isinstance(shown, dict) or shown.get("system") or shown.get("messages"):
                raise LLMResponseError("LLM_PROFILE")
        if request.url.path == "/api/chat" and response.is_success:
            try:
                body = response.json()
            except ValueError:
                raise LLMResponseError("LLM_INVALID_RESPONSE") from None
            if not isinstance(body, dict):
                raise LLMResponseError("LLM_INVALID_RESPONSE")
            message = body.get("message")
            if (
                body.get("done") is not True
                or not isinstance(body.get("model"), str)
                or not isinstance(body.get("done_reason"), str)
                or any(
                    type(body.get(k)) is not int or body[k] <= 0
                    for k in ("prompt_eval_count", "eval_count")
                )
                or not isinstance(message, dict)
                or message.get("role") != "assistant"
                or not isinstance(message.get("content"), str)
                or message.get("tool_calls")
                or message.get("thinking")
                or message.get("images")
            ):
                raise LLMResponseError("LLM_INVALID_RESPONSE")


class LocalOllama(Ollama):
    def close(self) -> None:
        self.client.close()

    async def aclose(self) -> None:
        try:
            self.close()
        finally:
            await self.async_client.close()


def create_llm(settings: Settings) -> LocalOllama:
    """Build without network, auto-detected context, fallback or global state.

    num_predict limits Ollama's output; the installed adapter's metadata.num_output
    is an SDK default, do not use it as a budget in the future 04.x.
    """
    kwargs = {
        "host": str(settings.ollama_base_url),
        "timeout": settings.ollama_timeout_seconds,
        "trust_env": False,
        "follow_redirects": False,
        "auth": _LLMHTTPPolicy(settings.llm_model),
    }
    client = Client(**kwargs)
    try:
        return LocalOllama(
            model=settings.llm_model,
            base_url=str(settings.ollama_base_url),
            context_window=settings.llm_context_size,
            request_timeout=settings.ollama_timeout_seconds,
            temperature=0.0,
            additional_kwargs={"num_predict": settings.llm_max_output_tokens},
            thinking=False,
            keep_alive=0,
            client=client,
            async_client=AsyncClient(**kwargs),
        )
    except BaseException:
        client.close()
        raise


def create_embed_model(settings: Settings) -> LocalOllamaEmbedding:
    """Build without network/fixed dimension; later calls use truncate=False."""
    family = settings.embed_model.rsplit("/", 1)[-1].split(":", 1)[0]
    return LocalOllamaEmbedding(
        model_name=settings.embed_model,
        **EMBED_INSTRUCTIONS.get(family, {}),
        base_url=str(settings.ollama_base_url),
        embed_batch_size=1,
        keep_alive=0,
        client_kwargs={
            "timeout": settings.ollama_timeout_seconds,
            "trust_env": False,
            "follow_redirects": False,
            "auth": _EmbeddingHTTPPolicy(),
        },
    )
