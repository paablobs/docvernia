"""Inspección metadata-only; no readiness semántico ni observación de residencia."""

import httpx
from pydantic import BaseModel

from docvernia.config import Settings
from docvernia.doctor import (
    DoctorError,
    _canonical_name,
    _EmbeddingTags,
    _get_metadata,
    _Version,
)
from docvernia.http_contracts import (
    IndexStatus,
    ModelsStatus,
    ModelStatus,
    OllamaStatus,
    StatusResponse,
)
from docvernia.http_errors import public_code


def _read[T: BaseModel](
    client: httpx.Client, path: str, schema: type[T]
) -> tuple[T | None, str | None]:
    try:
        return schema.model_validate(_get_metadata(client, path)), None
    except DoctorError as error:
        return None, public_code(error.code)
    except ValueError:
        return None, "OLLAMA_INVALID_RESPONSE"


def _model(name: str, tags: _EmbeddingTags | None, code: str | None) -> ModelStatus:
    name = _canonical_name(name)
    if tags is None:
        return ModelStatus(name=name, code=code)
    matching = [model for model in tags.models if _canonical_name(model.name) == name]
    if not matching:
        return ModelStatus(name=name, downloaded="missing", code="MODEL_MISSING")
    remote = any(model.remote_host or model.remote_model for model in matching)
    return ModelStatus(
        name=name,
        downloaded="present",
        locality="remote" if remote else "local",
        code="MODEL_REMOTE" if remote else None,
    )


def inspect_status(settings: Settings) -> StatusResponse:
    # Importación tardía: health/factory no importan/construyen Chroma ni SDKs.
    from docvernia.catalog import CatalogError, DocumentCatalog

    with httpx.Client(
        base_url=str(settings.ollama_base_url),
        timeout=settings.ollama_timeout_seconds,
        trust_env=False,
        follow_redirects=False,
    ) as client:
        version, version_code = _read(client, "/api/version", _Version)
        tags, tags_code = _read(client, "/api/tags", _EmbeddingTags)
    state = "reachable"
    if version is None and tags is None:
        transport = {"OLLAMA_TIMEOUT", "OLLAMA_UNREACHABLE"}
        state = "unavailable" if version_code in transport and tags_code in transport else "unknown"
    ollama = OllamaStatus(
        state=state,
        version=version.version if version is not None else None,
        code=version_code or tags_code,
    )
    # Independiente de Ollama. No volver a abrir ACTIVE para mezclar dos instantáneas.
    try:
        documents = DocumentCatalog(settings).list_documents()
        index = IndexStatus(state="catalog_validated", documents=len(documents))
    except CatalogError as error:
        code = public_code(error.code)
        if code == "INTERNAL_ERROR":
            raise
        state = {"INDEX_MISSING": "missing", "INDEX_BUSY": "busy"}.get(code, "unavailable")
        index = IndexStatus(state=state, code=code)
    return StatusResponse(
        ollama=ollama,
        models=ModelsStatus(
            llm=_model(settings.llm_model, tags, tags_code),
            embedding=_model(settings.embed_model, tags, tags_code),
        ),
        index=index,
    )
