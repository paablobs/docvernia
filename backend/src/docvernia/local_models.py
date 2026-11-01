"""Construcción explícita de adaptadores locales; no ejecuta inferencia ni pull.

No modificar llama_index.core.Settings: los futuros servicios deben recibir estos
objetos explícitamente, nunca dejar que LlamaIndex elija un proveedor por defecto.
"""

from collections.abc import Generator

import httpx
from llama_index.embeddings.ollama import OllamaEmbedding
from llama_index.llms.ollama import Ollama
from ollama import AsyncClient, Client

from docvernia.config import Settings


class _NoExternalCredentials(httpx.Auth):
    """Ollama SDK hereda OLLAMA_API_KEY; eliminarla antes de cualquier envío.

    HTTPX adapta auth_flow a sync y async. No se modifica os.environ ni el SDK;
    trust_env=False también evita proxies, netrc y configuración TLS ambiental.
    """

    def auth_flow(self, request: httpx.Request) -> Generator[httpx.Request]:
        request.headers.pop("authorization", None)
        request.headers.pop("proxy-authorization", None)
        yield request


def create_llm(settings: Settings) -> Ollama:
    """Construir sin red, contexto auto-detectado, fallback ni estado global.

    num_predict limita la salida de Ollama; metadata.num_output del adaptador
    instalado es un default del SDK, no usarlo como presupuesto en la futura 04.x.
    """
    kwargs = {
        "host": str(settings.ollama_base_url),
        "timeout": settings.ollama_timeout_seconds,
        "trust_env": False,
        "follow_redirects": False,
        "auth": _NoExternalCredentials(),
    }
    return Ollama(
        model=settings.llm_model,
        base_url=str(settings.ollama_base_url),
        context_window=settings.llm_context_size,
        request_timeout=settings.ollama_timeout_seconds,
        temperature=0.0,
        additional_kwargs={"num_predict": settings.llm_max_output_tokens},
        thinking=False,
        keep_alive=0,
        client=Client(**kwargs),
        async_client=AsyncClient(**kwargs),
    )


def create_embed_model(settings: Settings) -> OllamaEmbedding:
    """Construir sin medir/fijar dimensión ni generar embeddings (tarea 02.3)."""
    return OllamaEmbedding(
        model_name=settings.embed_model,
        base_url=str(settings.ollama_base_url),
        embed_batch_size=1,
        keep_alive=0,
        client_kwargs={
            "timeout": settings.ollama_timeout_seconds,
            "trust_env": False,
            "follow_redirects": False,
            "auth": _NoExternalCredentials(),
        },
    )
