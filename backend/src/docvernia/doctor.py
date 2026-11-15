"""Ollama metadata diagnostics; never loads, generates or downloads models."""

from dataclasses import dataclass
from typing import Annotated

import httpx
from pydantic import BaseModel, ConfigDict, StringConstraints, ValidationError, field_validator

from docvernia.config import Settings


class DoctorError(Exception):
    """Expected error with a safe code and message, without the server payload."""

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
                raise ValueError("Invalid digest")
        return value


class _EmbeddingTags(_Metadata):
    models: list[_EmbeddingModel]


def _canonical_name(name: str) -> str:
    """Only a missing tag is equivalent to :latest; preserve namespace and other tags."""
    return name if ":" in name.rsplit("/", 1)[-1] else f"{name}:latest"


def _get_metadata(client: httpx.Client, path: str) -> object:
    try:
        response = client.get(path)
    except httpx.TimeoutException:
        raise DoctorError(
            "OLLAMA_TIMEOUT",
            "Ollama did not respond in time; check the service and OLLAMA_TIMEOUT_SECONDS.",
        ) from None
    except httpx.RequestError:
        raise DoctorError(
            "OLLAMA_UNREACHABLE",
            "Could not reach Ollama; check the service and OLLAMA_BASE_URL.",
        ) from None
    if response.status_code != 200:
        raise DoctorError(
            "OLLAMA_HTTP_ERROR",
            f"Ollama returned HTTP {response.status_code} for metadata; "
            "check the service/port. Redirects are not followed.",
        )
    try:
        return response.json()
    except ValueError:
        raise DoctorError(
            "OLLAMA_INVALID_RESPONSE", "Ollama returned invalid JSON metadata."
        ) from None


def embedding_identity(settings: Settings) -> EmbeddingIdentity:
    """GET tags only: requires only embeddings, no loads/pull or LLM."""
    with httpx.Client(
        base_url=str(settings.ollama_base_url),
        timeout=settings.ollama_timeout_seconds,
        trust_env=False,
        follow_redirects=False,
    ) as client:
        try:
            tags = _EmbeddingTags.model_validate(_get_metadata(client, "/api/tags"))
        except ValidationError:
            raise DoctorError("OLLAMA_INVALID_RESPONSE", "Invalid model identity.") from None
    name = _canonical_name(settings.embed_model)
    matching = [model for model in tags.models if _canonical_name(model.name) == name]
    if not matching:
        raise DoctorError("MODEL_MISSING", "The embeddings model is missing; check ollama list.")
    if any(model.remote_host or model.remote_model for model in matching):
        raise DoctorError("MODEL_REMOTE", "Embeddings must be a local model, not a remote one.")
    if len({model.digest for model in matching}) != 1:
        raise DoctorError("MODEL_AMBIGUOUS", "The tag declares contradictory identities.")
    return EmbeddingIdentity(name, matching[0].digest)


def check_ollama(settings: Settings) -> DoctorReport:
    """Check the version and both local names with two GETs, without model side effects.

    Availability means listed on disk, not residency, inference, GPU or verified
    capabilities. The client is our own, with no inherited SDK/credentials.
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
                "OLLAMA_INVALID_RESPONSE", "The Ollama metadata structure is not valid."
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
            "Models not available: "
            + ", ".join(missing)
            + ". Check the configured names and `ollama list`; doctor does not download models.",
        )
    if any(
        _canonical_name(model.name) in requested and (model.remote_host or model.remote_model)
        for model in tags.models
    ):
        raise DoctorError(
            "MODEL_REMOTE",
            "A selected model declares a remote upstream; use local models.",
        )
    return DoctorReport(version.version, *requested)
