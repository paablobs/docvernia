"""Contratos HTTP ligeros: importar no construye servicios, clientes ni índices.

DTOs de frontera independientes de módulos que importan Chroma/Ollama. Se validan
por atributos desde los dataclasses existentes, sin mover sus contratos internos.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class HTTPModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, from_attributes=True, frozen=True)


class HealthResponse(HTTPModel):
    status: Literal["ok"] = "ok"


class ErrorResponse(HTTPModel):
    code: str
    message: str
    details: dict[str, str] = Field(default_factory=dict)


class DocumentSummaryResponse(HTTPModel):
    id: str
    path: str
    title: str


class DocumentResponse(DocumentSummaryResponse):
    text: str


class DocumentListResponse(HTTPModel):
    documents: tuple[DocumentSummaryResponse, ...]


class SearchRequest(HTTPModel):
    query: str = Field(min_length=1, description="Límite de longitud según MAX_QUESTION_CHARS.")
    top_k: int | None = Field(default=None, ge=1, le=20)


class SearchHitResponse(HTTPModel):
    chunk_id: str
    document_id: str
    path: str
    heading: str
    start_line: int
    end_line: int
    text: str
    score: float = Field(allow_inf_nan=False)


class SearchResponse(HTTPModel):
    hits: tuple[SearchHitResponse, ...]


class AskRequest(SearchRequest):
    """Mismos límites de pregunta/top_k, sin aceptar prompts, rutas ni opciones de modelo."""


class ModelsUsedResponse(HTTPModel):
    llm: str | None
    embedding: str


class AnswerResponse(HTTPModel):
    status: Literal["answered", "insufficient_evidence"]
    answer: str = Field(min_length=1)
    sources: tuple[SearchHitResponse, ...]
    elapsed_ms: int = Field(ge=0)
    models_used: ModelsUsedResponse


class OllamaStatus(HTTPModel):
    state: Literal["reachable", "unavailable", "unknown"]
    version: str | None = None
    code: str | None = None


class ModelStatus(HTTPModel):
    name: str
    downloaded: Literal["present", "missing", "unknown"] = "unknown"
    locality: Literal["local", "remote", "unknown"] = "unknown"
    residency: Literal["unknown"] = "unknown"
    code: str | None = None


class ModelsStatus(HTTPModel):
    llm: ModelStatus
    embedding: ModelStatus


class IndexStatus(HTTPModel):
    state: Literal["catalog_validated", "missing", "busy", "unavailable"]
    documents: int | None = None
    semantic_compatibility: Literal["not_checked"] = "not_checked"
    code: str | None = None


class StatusResponse(HTTPModel):
    ollama: OllamaStatus
    models: ModelsStatus
    index: IndexStatus
