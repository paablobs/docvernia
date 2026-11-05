"""Construcción explícita de adaptadores locales; no ejecuta inferencia ni pull.

No modificar llama_index.core.Settings: los futuros servicios deben recibir estos
objetos explícitamente, nunca dejar que LlamaIndex elija un proveedor por defecto.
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


def _strip_credentials(request: httpx.Request) -> None:
    request.headers.pop("authorization", None)
    request.headers.pop("proxy-authorization", None)


class _NoExternalCredentials(httpx.Auth):
    """Ollama SDK hereda OLLAMA_API_KEY; eliminarla antes de cualquier envío.

    HTTPX adapta auth_flow a sync y async. No se modifica os.environ ni el SDK;
    trust_env=False también evita proxies, netrc y configuración TLS ambiental.
    """

    def auth_flow(self, request: httpx.Request) -> Generator[httpx.Request]:
        _strip_credentials(request)
        yield request


class _EmbeddingHTTPPolicy(httpx.Auth):
    """Política sync/async: sin credenciales y respuesta cruda validada antes del SDK.

    Auth es el punto público compartido por ambos clientes de esta integración.
    requires_response_body evita hooks sync incompatibles con el cliente async.
    No cambiar la política del LLM ni registrar cuerpos/headers.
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
                raise EmbeddingError("EMBED_INVALID_RESPONSE", "JSON no válido.") from None
            if not isinstance(body, dict):
                raise EmbeddingError("EMBED_INVALID_RESPONSE", "Respuesta no válida.")
            count = len(sent["input"]) if isinstance(sent["input"], list) else 1
            _validated_vectors(body.get("embeddings"), count)


class LocalOllamaEmbedding(OllamaEmbedding):
    """Extensión mínima del adaptador fijado: no truncar ni perder cardinalidad.

    Solo aquí se accede a clientes privados de la integración, no del SDK HTTPX.
    Ollama Client.close/AsyncClient.close son métodos públicos en el SDK fijado.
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
        """Cerrar sync; el servicio sync nunca abre conexiones en el cliente async."""
        self._client.close()

    async def aclose(self) -> None:
        """Quien use métodos async debe esperar esta limpieza, en su mismo event loop."""
        try:
            self.close()
        finally:
            await self._async_client.close()


class LLMResponseError(ValueError):
    """Respuesta cruda inválida, antes de coerciones del SDK; nunca incluye payload."""


class _LLMHTTPPolicy(_NoExternalCredentials):
    requires_request_body = True
    requires_response_body = True

    def __init__(self, model: str) -> None:
        self._model = canonical_model(model)

    def auth_flow(self, request: httpx.Request) -> Generator[httpx.Request, httpx.Response, None]:
        _strip_credentials(request)
        if request.url.path == "/api/chat":
            # SDK 0.6.3 no expone estos campos del servidor 0.40.13. Reconstruir
            # con API pública HTTPX, sin tocar _client/_request ni headers privados.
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
            # El SDK también omite remote_host/remote_model de los tags.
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
            # ShowResponse del SDK omite system/messages: comprobar crudo antes.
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
    """Construir sin red, contexto auto-detectado, fallback ni estado global.

    num_predict limita la salida de Ollama; metadata.num_output del adaptador
    instalado es un default del SDK, no usarlo como presupuesto en la futura 04.x.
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
    """Construir sin red/dimensión fija; llamadas posteriores usan truncate=False."""
    return LocalOllamaEmbedding(
        model_name=settings.embed_model,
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
