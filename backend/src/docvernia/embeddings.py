"""Embeddings explícitos, sin almacenamiento, probes ni dimensión prefijada."""

import math
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from threading import Lock
from typing import Protocol, Self

import httpx
from ollama import ResponseError


class EmbeddingError(Exception):
    """Código y mensaje controlados: nunca incluir texto, vectores o error remoto."""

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
    """Validar también JSON crudo antes de que el SDK convierta bool/str a float."""
    if not isinstance(value, (list, tuple)) or len(value) != count:
        raise EmbeddingError("EMBED_INVALID_RESPONSE", "Cantidad de vectores inesperada.")
    result: list[tuple[float, ...]] = []
    dimension = expected_dimension
    for vector in value:
        if not isinstance(vector, (list, tuple)) or not vector:
            raise EmbeddingError("EMBED_INVALID_RESPONSE", "Vector ausente o inválido.")
        numbers: list[float] = []
        for number in vector:
            if isinstance(number, bool) or not isinstance(number, (int, float)):
                raise EmbeddingError("EMBED_INVALID_RESPONSE", "Vector no numérico.")
            try:
                converted = float(number)
            except OverflowError:
                raise EmbeddingError("EMBED_INVALID_RESPONSE", "Vector no finito.") from None
            if not math.isfinite(converted):
                raise EmbeddingError("EMBED_INVALID_RESPONSE", "Vector no finito.")
            numbers.append(converted)
        if not any(numbers):
            raise EmbeddingError("EMBED_INVALID_RESPONSE", "Vector nulo.")
        if dimension is not None and len(numbers) != dimension:
            raise EmbeddingError("EMBED_DIMENSION_MISMATCH", "Dimensión de embedding incompatible.")
        dimension = len(numbers)
        result.append(tuple(numbers))
    return tuple(result)


class EmbeddingModel(Protocol):
    """El servicio recibe y posee un adaptador explícito, no un proveedor global."""

    model_name: str

    def get_text_embedding_batch(
        self, texts: list[str], show_progress: bool = False
    ) -> list[list[float]]: ...

    def get_query_embedding(self, query: str) -> list[float]: ...

    def close(self) -> None: ...


class EmbeddingService:
    """Servicio síncrono, secuencial y sin reintentos; usar como context manager.

    La dimensión observada se publica solo al terminar una operación completa.
    expected_dimension valida compatibilidad; no reduce ni configura la salida.
    La instancia posee el cliente sync; no usar/reconfigurar el modelo por fuera.
    """

    def __init__(self, model: EmbeddingModel, *, expected_dimension: int | None = None) -> None:
        if expected_dimension is not None and (
            type(expected_dimension) is not int or expected_dimension <= 0
        ):
            raise ValueError("expected_dimension debe ser un entero positivo o None")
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
            raise EmbeddingError("EMBED_BUSY", "No usar la instancia concurrentemente.")
        try:
            if self._closed:
                raise EmbeddingError("EMBED_CLOSED", "El servicio está cerrado.")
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
            raise EmbeddingError("EMBED_BUSY", "No cerrar durante otra operación.")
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
                raise EmbeddingError("EMBED_INPUT_INVALID", "Se requiere una secuencia no vacía.")
            inputs = tuple(texts)
            for text in inputs:
                if not isinstance(text, str) or not text.strip() or "\x00" in text:
                    raise EmbeddingError(
                        "EMBED_INPUT_INVALID", "Se requiere texto no vacío válido."
                    )
                try:
                    text.encode("utf-8", errors="strict")
                except UnicodeEncodeError:
                    raise EmbeddingError("EMBED_INPUT_INVALID", "Texto UTF-8 inválido.") from None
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
                    raise EmbeddingError("EMBED_TIMEOUT", "Revisar Ollama y el timeout.") from None
                except (httpx.RequestError, ConnectionError):
                    raise EmbeddingError("EMBED_UNAVAILABLE", "Ollama no está accesible.") from None
                except ResponseError as error:
                    code = "EMBED_MODEL_MISSING" if error.status_code == 404 else "EMBED_HTTP_ERROR"
                    raise EmbeddingError(
                        code, "Revisar modelo, servicio y límites de entrada."
                    ) from None
                except (ValueError, TypeError, KeyError, IndexError, OverflowError, AttributeError):
                    # SDK fijado: ResponseError intenta .get() sobre JSON de error
                    # incluso si es lista/null/escalar. No dejar escapar ese parseo.
                    raise EmbeddingError("EMBED_INVALID_RESPONSE", "Respuesta no válida.") from None
                dimension = len(checked[0])
                vectors.extend(checked)
            # inputs no vacío y todos los vectores verificados antes de publicar estado.
            assert dimension is not None
            self._dimension = dimension
            return EmbeddingBatch(self._model.model_name, dimension, tuple(vectors))
