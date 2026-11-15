"""Explicit embeddings, without storage, probes or a preset dimension."""

import math
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from threading import Lock
from typing import Protocol, Self

import httpx
from ollama import ResponseError


class EmbeddingError(Exception):
    """Controlled code and message: never include text, vectors or remote errors."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(f"{code}: {message}")


@dataclass(frozen=True)
class EmbeddingBatch:
    model_name: str
    dimension: int
    vectors: tuple[tuple[float, ...], ...]


def _validated_vectors(
    value: object, count: int, expected_dimension: int | None = None
) -> tuple[tuple[float, ...], ...]:
    """Also validate raw JSON before the SDK converts bool/str to float."""
    if not isinstance(value, (list, tuple)) or len(value) != count:
        raise EmbeddingError("EMBED_INVALID_RESPONSE", "Unexpected number of vectors.")
    result: list[tuple[float, ...]] = []
    dimension = expected_dimension
    for vector in value:
        if not isinstance(vector, (list, tuple)) or not vector:
            raise EmbeddingError("EMBED_INVALID_RESPONSE", "Missing or invalid vector.")
        numbers: list[float] = []
        for number in vector:
            if isinstance(number, bool) or not isinstance(number, (int, float)):
                raise EmbeddingError("EMBED_INVALID_RESPONSE", "Non-numeric vector.")
            try:
                converted = float(number)
            except OverflowError:
                raise EmbeddingError("EMBED_INVALID_RESPONSE", "Non-finite vector.") from None
            if not math.isfinite(converted):
                raise EmbeddingError("EMBED_INVALID_RESPONSE", "Non-finite vector.")
            numbers.append(converted)
        if not any(numbers):
            raise EmbeddingError("EMBED_INVALID_RESPONSE", "Null vector.")
        if dimension is not None and len(numbers) != dimension:
            raise EmbeddingError("EMBED_DIMENSION_MISMATCH", "Incompatible embedding dimension.")
        dimension = len(numbers)
        result.append(tuple(numbers))
    return tuple(result)


class EmbeddingModel(Protocol):
    """The service receives and owns an explicit adapter, not a global provider."""

    model_name: str

    def get_text_embedding_batch(
        self, texts: list[str], show_progress: bool = False
    ) -> list[list[float]]: ...

    def get_query_embedding(self, query: str) -> list[float]: ...

    def close(self) -> None: ...


class EmbeddingService:
    """Synchronous, sequential service without retries; use as a context manager.

    The observed dimension is published only when a whole operation finishes.
    expected_dimension validates compatibility; it neither reduces nor configures the output.
    The instance owns the sync client; do not use/reconfigure the model from outside.
    """

    def __init__(self, model: EmbeddingModel, *, expected_dimension: int | None = None) -> None:
        if expected_dimension is not None and (
            type(expected_dimension) is not int or expected_dimension <= 0
        ):
            raise ValueError("expected_dimension must be a positive integer or None")
        self._model = model
        self._expected_dimension = expected_dimension
        self._dimension: int | None = None
        self._closed = False
        self._lock = Lock()

    @property
    def dimension(self) -> int | None:
        return self._dimension

    @contextmanager
    def _operation(self) -> Iterator[None]:
        if not self._lock.acquire(blocking=False):
            raise EmbeddingError("EMBED_BUSY", "Do not use the instance concurrently.")
        try:
            if self._closed:
                raise EmbeddingError("EMBED_CLOSED", "The service is closed.")
            yield
        finally:
            self._lock.release()

    def __enter__(self) -> Self:
        with self._operation():
            return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def close(self) -> None:
        if not self._lock.acquire(blocking=False):
            raise EmbeddingError("EMBED_BUSY", "Do not close during another operation.")
        try:
            if not self._closed:
                self._closed = True
                self._model.close()
        finally:
            self._lock.release()

    def embed_texts(self, texts: Sequence[str]) -> EmbeddingBatch:
        return self._embed(texts, query=False)

    def embed_query(self, query: str) -> EmbeddingBatch:
        return self._embed([query], query=True)

    def _embed(self, texts: Sequence[str], *, query: bool) -> EmbeddingBatch:
        with self._operation():
            if isinstance(texts, (str, bytes)) or not isinstance(texts, Sequence) or not texts:
                raise EmbeddingError("EMBED_INPUT_INVALID", "A non-empty sequence is required.")
            inputs = tuple(texts)
            for text in inputs:
                if not isinstance(text, str) or not text.strip() or "\x00" in text:
                    raise EmbeddingError("EMBED_INPUT_INVALID", "Valid non-empty text is required.")
                try:
                    text.encode("utf-8", errors="strict")
                except UnicodeEncodeError:
                    raise EmbeddingError("EMBED_INPUT_INVALID", "Invalid UTF-8 text.") from None
            vectors: list[tuple[float, ...]] = []
            dimension = self._dimension or self._expected_dimension
            for text in inputs:
                try:
                    raw = (
                        [self._model.get_query_embedding(text)]
                        if query
                        else self._model.get_text_embedding_batch([text], show_progress=False)
                    )
                    checked = _validated_vectors(raw, 1, dimension)
                except httpx.TimeoutException:
                    raise EmbeddingError("EMBED_TIMEOUT", "Check Ollama and the timeout.") from None
                except (httpx.RequestError, ConnectionError):
                    raise EmbeddingError("EMBED_UNAVAILABLE", "Ollama is not reachable.") from None
                except ResponseError as error:
                    code = "EMBED_MODEL_MISSING" if error.status_code == 404 else "EMBED_HTTP_ERROR"
                    raise EmbeddingError(
                        code, "Check the model, service and input limits."
                    ) from None
                except (ValueError, TypeError, KeyError, IndexError, OverflowError, AttributeError):
                    # Pinned SDK: ResponseError tries .get() on the error JSON
                    # even if it is a list/null/scalar. Do not let that parsing escape.
                    raise EmbeddingError("EMBED_INVALID_RESPONSE", "Invalid response.") from None
                dimension = len(checked[0])
                vectors.extend(checked)
            # inputs non-empty and all vectors verified before publishing state.
            assert dimension is not None
            self._dimension = dimension
            return EmbeddingBatch(self._model.model_name, dimension, tuple(vectors))
