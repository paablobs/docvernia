"""Local configuration; loading creates no directories nor contacts services."""

import os
import re
from ipaddress import ip_address
from pathlib import Path
from typing import Self

from pydantic import AnyHttpUrl, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _absolute_root(path: Path) -> Path:
    if not path.is_absolute():
        raise ValueError("DOCVERNIA_ROOT must be an absolute path")
    path = path.resolve()
    if not path.is_dir():
        raise ValueError("DOCVERNIA_ROOT must be an existing directory")
    return path


def project_root() -> Path:
    """Locate the checkout from the module, never from the cwd."""
    for parent in Path(__file__).resolve().parents:
        if (parent / "DOCVERNIA_CODEX_PLAN.md").is_file() and (
            parent / "backend/pyproject.toml"
        ).is_file():
            return parent
    raise ValueError("Outside the checkout, define DOCVERNIA_ROOT with an absolute path")


class Settings(BaseSettings):
    """Use load_settings() to also read the selected root's .env."""

    model_config = SettingsConfigDict(
        env_file=None,
        extra="forbid",
        frozen=True,
        populate_by_name=True,
        validate_default=True,
        allow_inf_nan=False,
    )

    root_dir: Path = Field(default_factory=project_root, validation_alias="DOCVERNIA_ROOT")
    ollama_base_url: AnyHttpUrl = AnyHttpUrl("http://127.0.0.1:11434")
    llm_model: str = "qwen3:4b"
    embed_model: str = "embeddinggemma"
    llm_context_size: int = Field(default=8192, ge=512, le=262144)
    llm_max_output_tokens: int = Field(default=512, gt=0)
    retrieval_top_k: int = Field(default=8, ge=1, le=20)
    docs_dir: Path = Path("examples/docs")
    index_dir: Path = Path("data/index")
    ollama_timeout_seconds: float = Field(default=120.0, gt=0, le=600)
    max_files: int = Field(default=200, gt=0)
    max_file_bytes: int = Field(default=1048576, gt=0)
    max_total_bytes: int = Field(default=20971520, gt=0)
    max_question_chars: int = Field(default=2000, gt=0)

    @field_validator("root_dir")
    @classmethod
    def validate_root(cls, value: Path) -> Path:
        return _absolute_root(value)

    @field_validator("ollama_base_url")
    @classmethod
    def local_endpoint(cls, value: AnyHttpUrl) -> AnyHttpUrl:
        if (
            value.username is not None
            or value.password is not None
            or value.query is not None
            or value.fragment is not None
            or value.path not in (None, "/")
        ):
            raise ValueError("OLLAMA_BASE_URL does not allow credentials, query, fragment or path")
        if value.port == 0:
            raise ValueError("OLLAMA_BASE_URL must use a port between 1 and 65535")
        host = (value.host or "").strip("[]")
        if host == "localhost":
            # Avoid DNS resolution or localhost aliases altered on the machine.
            return AnyHttpUrl.build(scheme=value.scheme, host="127.0.0.1", port=value.port)
        try:
            loopback = ip_address(host).is_loopback
        except ValueError:
            loopback = False
        if not loopback:
            raise ValueError("OLLAMA_BASE_URL must use a loopback IP or localhost")
        return value

    @field_validator("llm_model", "embed_model")
    @classmethod
    def model_identifier(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]*", value):
            raise ValueError("Use a local Ollama model identifier, without spaces or URL")
        if "://" in value or "cloud" in re.split(r"[.:/-]", value.lower()):
            raise ValueError("URLs and cloud model identifiers are not allowed")
        return value

    @field_validator("docs_dir", "index_dir", mode="before")
    @classmethod
    def nonempty_path(cls, value: object) -> object:
        if isinstance(value, str) and (not value.strip() or "\x00" in value):
            raise ValueError("The path cannot be empty nor contain NUL")
        return value

    @model_validator(mode="after")
    def resolve_and_validate(self) -> Self:
        if self.llm_max_output_tokens >= self.llm_context_size:
            raise ValueError("LLM_MAX_OUTPUT_TOKENS must be smaller than LLM_CONTEXT_SIZE")
        if self.max_file_bytes > self.max_total_bytes:
            raise ValueError("MAX_FILE_BYTES cannot exceed MAX_TOTAL_BYTES")
        for name in ("docs_dir", "index_dir"):
            path = getattr(self, name).expanduser()
            path = (path if path.is_absolute() else self.root_dir / path).resolve()
            if path.exists() and not path.is_dir():
                raise ValueError(f"{name.upper()} must point to a directory, not a file")
            object.__setattr__(self, name, path)
        if self.docs_dir.is_relative_to(self.index_dir) or self.index_dir.is_relative_to(
            self.docs_dir
        ):
            raise ValueError("DOCS_DIR and INDEX_DIR cannot coincide nor contain each other")
        return self


def load_settings(root_dir: Path | None = None) -> Settings:
    """Precedence: explicit root > DOCVERNIA_ROOT > checkout; env > .env > defaults.

    DOCVERNIA_ROOT is selected before reading dotenv. No .env from the cwd or from
    ancestor directories is discovered implicitly. No global cache is kept.
    """
    if root_dir is None:
        configured_root = os.environ.get("DOCVERNIA_ROOT")
        root_dir = Path(configured_root) if configured_root is not None else project_root()
    root_dir = _absolute_root(root_dir)
    return Settings(
        DOCVERNIA_ROOT=root_dir, _env_file=root_dir / ".env", _env_file_encoding="utf-8"
    )
