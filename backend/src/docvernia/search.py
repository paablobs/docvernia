"""Recuperación vectorial explícita; sin contexto, generación ni abstención."""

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
    """Código estable y mensaje fijo: nunca incluir query, texto o payload remoto."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(f"{code}: {message}")


class SearchService:
    """Una operación sin caché, con snapshot lógico cooperante y spec actual.

    Mantener fuentes estables: flock no obliga a editores ni certifica pesos/textos.
    Valida procedencia de los hits, no audita registros que no fueron recuperados.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def search(self, query: str, top_k: int | None = None) -> tuple[SearchHit, ...]:
        limit = self._settings.retrieval_top_k if top_k is None else top_k
        if type(limit) is not int or not 1 <= limit <= 20:
            raise SearchError("SEARCH_INPUT", "top_k debe ser entero entre 1 y 20.")
        if (
            not isinstance(query, str)
            or not query.strip()
            or "\x00" in query
            or len(query) > self._settings.max_question_chars
        ):
            raise SearchError("SEARCH_INPUT", "Consulta vacía, inválida o demasiado larga.")
        try:
            query.encode("utf-8", errors="strict")
        except UnicodeEncodeError:
            raise SearchError("SEARCH_INPUT", "Consulta UTF-8 inválida.") from None
        try:
            with index_lock(self._settings.index_dir):
                active = read_active(self._settings.index_dir)
                generations = self._settings.index_dir / "generations"
                _directory(generations)
                container = generations / active.generation
                _directory(container)
                with ai_lock(self._settings.index_dir):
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
                        raise SearchError("SEARCH_CHANGED", "Fuentes cambiaron; reindexar.")
                    identity = embedding_identity(self._settings)
                    with EmbeddingService(create_embed_model(self._settings)) as embeddings:
                        batch = embeddings.embed_query(query)
                    if (
                        embedding_identity(self._settings) != identity
                        or canonical_model(batch.model_name) != identity.model_name
                    ):
                        raise SearchError("SEARCH_MODEL_CHANGED", "Modelo cambió; reindexar.")
                    expected = IndexSpec(
                        embedding_model=identity.model_name,
                        embedding_digest=identity.digest,
                        dimension=batch.dimension,
                        corpus_fingerprint=fingerprint,
                    )
                    hits = []
                    with IndexStore.open(container / "index", expected) as store:
                        if (
                            store.manifest.fingerprint != active.manifest_sha256
                            or store.count != active.chunks
                        ):
                            raise StorageError("INDEX_ACTIVE", "Generación inválida; reindexar.")
                        for node, score in store.query(batch.vectors[0], limit):
                            if node.node_id not in chunks:
                                raise StorageError(
                                    "INDEX_RECORD", "Chunk ajeno al corpus; reindexar."
                                )
                            chunk, metadata = chunks[node.node_id]
                            if (
                                node.text != chunk.text
                                or node.metadata != metadata
                                or node.source_node is None
                                or node.source_node.node_id != chunk.document_id
                            ):
                                raise StorageError(
                                    "INDEX_RECORD", "Procedencia inválida; reindexar."
                                )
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
                        raise SearchError("SEARCH_CHANGED", "Fuentes cambiaron; reindexar.")
                    return tuple(hits)
        except SearchError:
            raise
        except (StorageError, CorpusError, DoctorError, EmbeddingError) as error:
            raise SearchError(
                error.code, "Revisar índice, fuentes y Ollama; reindexar si cambió."
            ) from None
        except KeyboardInterrupt:
            raise SearchError("SEARCH_CANCELLED", "Búsqueda cancelada.") from None
        except Exception:
            raise SearchError(
                "SEARCH_FAILED", "No se pudo validar búsqueda; revisar índice."
            ) from None
