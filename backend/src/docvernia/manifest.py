"""Persisted identity and compatibility; no I/O or model discovery."""

import hashlib
import json
from collections.abc import Sequence
from datetime import datetime, timedelta
from pathlib import PurePosixPath
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from docvernia.chunking import CHUNKING_VERSION, TOKEN_ESTIMATOR, ChunkingConfig
from docvernia.config import Settings
from docvernia.corpus import SourceDocument


class StorageError(Exception):
    """Controlled error, without document text or internal DB errors."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(f"{code}: {message}")


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def relative_path(value: str) -> str:
    if not isinstance(value, str) or not value or "\x00" in value:
        raise ValueError("Invalid document path")
    value.encode("utf-8", errors="strict")
    path = PurePosixPath(value)
    if path.is_absolute() or path.as_posix() != value or ".." in path.parts or value == ".":
        raise ValueError("A canonical relative path is required")
    return value


def canonical_model(value: str) -> str:
    value = Settings.model_identifier(value)
    return value if ":" in value.rsplit("/", 1)[-1] else value + ":latest"


def corpus_fingerprint(documents: Sequence[SourceDocument]) -> str:
    """Order-independent; includes paths and exact UTF-8 bytes, even empty ones."""
    entries: dict[str, str] = {}
    for document in documents:
        path = relative_path(document.path)
        raw = document.text.encode("utf-8", errors="strict")
        if path in entries or len(raw) != document.size_bytes:
            raise ValueError("Duplicate document or inconsistent size")
        entries[path] = sha256(raw)
    return sha256(
        json.dumps(
            ["corpus-v1", sorted(entries.items())], ensure_ascii=False, separators=(",", ":")
        ).encode("utf-8")
    )


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True, validate_default=True)


class ChunkingSpec(_Frozen):
    algorithm: str = CHUNKING_VERSION
    estimator: str = TOKEN_ESTIMATOR
    target_tokens: int = 1000
    max_tokens: int = 1200
    overlap_tokens: int = 150

    @model_validator(mode="after")
    def valid_budget(self) -> Self:
        _ = self.config
        return self

    @property
    def config(self) -> ChunkingConfig:
        return ChunkingConfig(self.target_tokens, self.max_tokens, self.overlap_tokens)

    @property
    def fingerprint(self) -> str:
        return self.config.fingerprint

    def require_supported(self) -> None:
        if self.algorithm != CHUNKING_VERSION or self.estimator != TOKEN_ESTIMATOR:
            raise StorageError("INDEX_INCOMPATIBLE", "Unsupported chunking; reindex.")


class IndexSpec(_Frozen):
    embedding_model: str
    embedding_digest: str | None = None
    dimension: int = Field(gt=0)
    chunking: ChunkingSpec = ChunkingSpec()
    corpus_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    distance_metric: Literal["cosine"] = "cosine"

    @field_validator("embedding_model")
    @classmethod
    def model_name(cls, value: str) -> str:
        return canonical_model(value)

    @field_validator("embedding_digest")
    @classmethod
    def digest(cls, value: str | None) -> str | None:
        if value is not None:
            value = value.removeprefix("sha256:").lower()
            if len(value) != 64 or any(char not in "0123456789abcdef" for char in value):
                raise ValueError("Digest must be SHA-256 or None if unavailable")
        return value


class CatalogSpec(_Frozen):
    """Compatibility of sources ONLY, not of current vectors/digest/dimension."""

    embedding_model: str
    chunking: ChunkingSpec = ChunkingSpec()
    corpus_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")

    @field_validator("embedding_model")
    @classmethod
    def model_name(cls, value: str) -> str:
        return canonical_model(value)


class IndexManifest(_Frozen):
    schema_version: Literal[1] = 1
    storage_format: Literal["chroma-v1"] = "chroma-v1"
    collection_name: Literal["docvernia_chunks_v1"] = "docvernia_chunks_v1"
    created_at: datetime
    spec: IndexSpec

    @field_validator("schema_version", mode="before")
    @classmethod
    def exact_version(cls, value: object) -> object:
        if type(value) is not int:
            raise ValueError("schema_version must be an integer")
        return value

    @field_validator("created_at")
    @classmethod
    def utc_date(cls, value: datetime) -> datetime:
        if value.utcoffset() != timedelta(0):
            raise ValueError("created_at must have a UTC timezone")
        return value

    def require_compatible(self, expected: IndexSpec) -> None:
        self.spec.chunking.require_supported()
        expected.chunking.require_supported()
        if self.spec != expected:
            raise StorageError("INDEX_INCOMPATIBLE", "Configuration or corpus changed; reindex.")

    def require_catalog_compatible(self, expected: CatalogSpec) -> None:
        """Does not vouch for current weights/dimension; never use for semantic search."""
        self.spec.chunking.require_supported()
        expected.chunking.require_supported()
        if (
            self.spec.embedding_model != expected.embedding_model
            or self.spec.chunking != expected.chunking
            or self.spec.corpus_fingerprint != expected.corpus_fingerprint
        ):
            raise StorageError("INDEX_INCOMPATIBLE", "Configuration or corpus changed; reindex.")

    def canonical_bytes(self) -> bytes:
        return json.dumps(
            self.model_dump(mode="json"),
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")

    @property
    def fingerprint(self) -> str:
        return sha256(self.canonical_bytes())
