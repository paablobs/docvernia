"""Explicit vector retrieval; no context, generation or abstention."""

from dataclasses import asdict, dataclass

from docvernia.chunking import chunk_document
from docvernia.config import Settings
from docvernia.corpus import CorpusError, read_corpus
from docvernia.doctor import DoctorError, embedding_identity
from docvernia.embeddings import EmbeddingError, EmbeddingService
from docvernia.generations import _directory, ai_lock, index_lock, read_active
from docvernia.local_models import create_embed_model
from docvernia.manifest import IndexSpec, StorageError, canonical_model, corpus_fingerprint
from docvernia.storage import IndexStore


@dataclass(frozen=True)
class SearchHit:
    chunk_id: str
    document_id: str
    path: str
    heading: str
    start_line: int
    end_line: int
    text: str
    score: float


class SearchError(Exception):
    """Stable code and fixed message: never include the query, text or remote payload."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(f"{code}: {message}")


class SearchService:
    """One operation without a cache, with a cooperating logical snapshot and the current spec.

    Keep sources stable: flock does not bind editors nor certify weights/texts.
    It validates the provenance of the hits; it does not audit records that were not retrieved.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _validate(self, query: str, top_k: int | None = None) -> int:
        limit = self._settings.retrieval_top_k if top_k is None else top_k
        if type(limit) is not int or not 1 <= limit <= 20:
            raise SearchError("SEARCH_INPUT", "top_k must be an integer between 1 and 20.")
        if (
            not isinstance(query, str)
            or not query.strip()
            or "\x00" in query
            or len(query) > self._settings.max_question_chars
        ):
            raise SearchError("SEARCH_INPUT", "Empty, invalid or too long query.")
        try:
            query.encode("utf-8", errors="strict")
        except UnicodeEncodeError:
            raise SearchError("SEARCH_INPUT", "Invalid UTF-8 query.") from None
        return limit

    def search(self, query: str, top_k: int | None = None) -> tuple[SearchHit, ...]:
        limit = self._validate(query, top_k)
        try:
            with index_lock(self._settings.index_dir):
                with ai_lock(self._settings.index_dir):
                    return self._search_locked(query, limit)
        except SearchError:
            raise
        except (StorageError, CorpusError, DoctorError, EmbeddingError) as error:
            raise SearchError(
                error.code, "Check the index, sources and Ollama; reindex if it changed."
            ) from None
        except KeyboardInterrupt:
            raise SearchError("SEARCH_CANCELLED", "Search cancelled.") from None
        except Exception:
            raise SearchError(
                "SEARCH_FAILED", "Could not validate the search; check the index."
            ) from None

    def _search_locked(self, query: str, limit: int) -> tuple[SearchHit, ...]:
        """Internal composition only: the caller holds index SH and AI EX until closing."""
        active = read_active(self._settings.index_dir)
        generations = self._settings.index_dir / "generations"
        _directory(generations)
        container = generations / active.generation
        _directory(container)
        corpus = read_corpus(self._settings)
        fingerprint = corpus_fingerprint(corpus.documents)
        chunks = {}
        for source in corpus.documents:
            document = chunk_document(source)
            for chunk in document.chunks:
                metadata = asdict(chunk)
                del metadata["text"]
                metadata["chunking_fingerprint"] = document.chunking_fingerprint
                chunks[chunk.chunk_id] = (chunk, metadata)
        if len(chunks) != active.chunks:
            raise SearchError("SEARCH_CHANGED", "Sources changed; reindex.")
        identity = embedding_identity(self._settings)
        with EmbeddingService(create_embed_model(self._settings)) as embeddings:
            batch = embeddings.embed_query(query)
        if (
            embedding_identity(self._settings) != identity
            or canonical_model(batch.model_name) != identity.model_name
        ):
            raise SearchError("SEARCH_MODEL_CHANGED", "Model changed; reindex.")
        expected = IndexSpec(
            embedding_model=identity.model_name,
            embedding_digest=identity.digest,
            dimension=batch.dimension,
            corpus_fingerprint=fingerprint,
        )
        hits = []
        with IndexStore.open(container / "index", expected) as store:
            if store.manifest.fingerprint != active.manifest_sha256 or store.count != active.chunks:
                raise StorageError("INDEX_ACTIVE", "Invalid generation; reindex.")
            for node, score in store.query(batch.vectors[0], limit):
                if node.node_id not in chunks:
                    raise StorageError("INDEX_RECORD", "Chunk foreign to the corpus; reindex.")
                chunk, metadata = chunks[node.node_id]
                if (
                    node.text != chunk.text
                    or node.metadata != metadata
                    or node.source_node is None
                    or node.source_node.node_id != chunk.document_id
                ):
                    raise StorageError("INDEX_RECORD", "Invalid provenance; reindex.")
                hits.append(
                    SearchHit(
                        chunk.chunk_id,
                        chunk.document_id,
                        chunk.path,
                        chunk.heading,
                        chunk.start_line,
                        chunk.end_line,
                        chunk.text,
                        score,
                    )
                )
        if corpus_fingerprint(read_corpus(self._settings).documents) != fingerprint:
            raise SearchError("SEARCH_CHANGED", "Sources changed; reindex.")
        return tuple(hits)
