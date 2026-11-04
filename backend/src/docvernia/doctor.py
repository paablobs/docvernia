"""Diagnóstico de metadatos Ollama; nunca carga, genera ni descarga modelos."""

from dataclasses import dataclass
from typing import Annotated

import httpx
from pydantic import BaseModel, ConfigDict, StringConstraints, ValidationError, field_validator

from docvernia.config import Settings


class DoctorError(Exception):
    """Error esperado con código y mensaje seguros, sin payload del servidor."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class DoctorReport:
    version: str
    llm_model: str
    embed_model: str


class _Metadata(BaseModel):
    model_config = ConfigDict(strict=True, extra="ignore")


class _Version(_Metadata):
    version: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class _Model(_Metadata):
    name: Annotated[str, StringConstraints(min_length=1)]
    remote_host: str | None = None
    remote_model: str | None = None


class _Tags(_Metadata):
    models: list[_Model]


@dataclass(frozen=True)
class EmbeddingIdentity:
    model_name: str
    digest: str | None


class _EmbeddingModel(_Model):
    digest: str | None = None

    @field_validator("digest")
    @classmethod
    def valid_digest(cls, value: str | None) -> str | None:
        if value is not None:
            value = value.removeprefix("sha256:").lower()
            if len(value) != 64 or any(char not in "0123456789abcdef" for char in value):
                raise ValueError("Digest no válido")
        return value


class _EmbeddingTags(_Metadata):
    models: list[_EmbeddingModel]


def _canonical_name(name: str) -> str:
    """Solo un tag ausente equivale a :latest; preservar namespace y otros tags."""
    return name if ":" in name.rsplit("/", 1)[-1] else f"{name}:latest"


def _get_metadata(client: httpx.Client, path: str) -> object:
    try:
        response = client.get(path)
    except httpx.TimeoutException:
        raise DoctorError(
            "OLLAMA_TIMEOUT",
            "Ollama no respondió a tiempo; comprueba el servicio y OLLAMA_TIMEOUT_SECONDS.",
        ) from None
    except httpx.RequestError:
        raise DoctorError(
            "OLLAMA_UNREACHABLE",
            "No se pudo contactar Ollama; comprueba el servicio y OLLAMA_BASE_URL.",
        ) from None
    if response.status_code != 200:
        raise DoctorError(
            "OLLAMA_HTTP_ERROR",
            f"Ollama devolvió HTTP {response.status_code} en metadatos; "
            "comprueba servicio/puerto. No se siguen redirecciones.",
        )
    try:
        return response.json()
    except ValueError:
        raise DoctorError(
            "OLLAMA_INVALID_RESPONSE", "Ollama devolvió metadatos JSON inválidos."
        ) from None


def embedding_identity(settings: Settings) -> EmbeddingIdentity:
    """Solo GET tags: requiere únicamente embeddings, sin cargas/pull ni LLM."""
    with httpx.Client(
        base_url=str(settings.ollama_base_url),
        timeout=settings.ollama_timeout_seconds,
        trust_env=False,
        follow_redirects=False,
    ) as client:
        try:
            tags = _EmbeddingTags.model_validate(_get_metadata(client, "/api/tags"))
        except ValidationError:
            raise DoctorError("OLLAMA_INVALID_RESPONSE", "Identidad de modelo inválida.") from None
    name = _canonical_name(settings.embed_model)
    matching = [model for model in tags.models if _canonical_name(model.name) == name]
    if not matching:
        raise DoctorError("MODEL_MISSING", "Falta el modelo de embeddings; revisar ollama list.")
    if any(model.remote_host or model.remote_model for model in matching):
        raise DoctorError("MODEL_REMOTE", "Embeddings debe ser un modelo local, no remoto.")
    if len({model.digest for model in matching}) != 1:
        raise DoctorError("MODEL_AMBIGUOUS", "La etiqueta declara identidades contradictorias.")
    return EmbeddingIdentity(name, matching[0].digest)


def check_ollama(settings: Settings) -> DoctorReport:
    """Comprobar versión y ambos nombres locales con dos GET, sin efectos de modelo.

    Disponibilidad significa listado en disco, no residencia, inferencia, GPU o
    capacidades verificadas. El cliente es propio, sin SDK/credenciales heredadas.
    """
    with httpx.Client(
        base_url=str(settings.ollama_base_url),
        timeout=settings.ollama_timeout_seconds,
        trust_env=False,
        follow_redirects=False,
    ) as client:
        try:
            version = _Version.model_validate(_get_metadata(client, "/api/version"))
            tags = _Tags.model_validate(_get_metadata(client, "/api/tags"))
        except ValidationError:
            raise DoctorError(
                "OLLAMA_INVALID_RESPONSE", "La estructura de metadatos Ollama no es válida."
            ) from None

    requested = (_canonical_name(settings.llm_model), _canonical_name(settings.embed_model))
    missing = [
        name
        for name in dict.fromkeys(requested)
        if not any(_canonical_name(model.name) == name for model in tags.models)
    ]
    if missing:
        raise DoctorError(
            "MODEL_MISSING",
            "Modelos no disponibles: "
            + ", ".join(missing)
            + ". Revisa los nombres configurados y `ollama list`; doctor no descarga modelos.",
        )
    if any(
        _canonical_name(model.name) in requested and (model.remote_host or model.remote_model)
        for model in tags.models
    ):
        raise DoctorError(
            "MODEL_REMOTE",
            "Un modelo seleccionado declara un upstream remoto; usa modelos locales.",
        )
    return DoctorReport(version.version, *requested)
