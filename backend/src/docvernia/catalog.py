"""Offline catalog of the active corpus; no search, embeddings or path-based reading."""

import re
from dataclasses import asdict, dataclass

from docvernia.chunking import chunk_document
from docvernia.config import Settings
from docvernia.corpus import CorpusError, read_corpus
from docvernia.generations import _directory, index_lock, read_active
from docvernia.manifest import CatalogSpec, StorageError, corpus_fingerprint
from docvernia.storage import IndexStore

VERIFY_BATCH_SIZE = 128
_DOCUMENT_ID = re.compile(r"doc_[0-9a-f]{64}")


@dataclass(frozen=True)
class DocumentSummary:
    id: str
    path: str
    title: str


@dataclass(frozen=True)
class DocumentContent(DocumentSummary):
    text: str


class CatalogError(Exception):
    """Stable code/fixed message: no user text, IDs or paths."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(f"{code}: {message}")


class DocumentCatalog:
    """Each operation validates a read snapshot, with no persistent cache.

    LOCK_SH protects against cooperating writers, NOT source editors. Keep the
    corpus stable. Returns text already read by read_corpus, never reopens a path
    received from the user or from metadata. Deterministic IDs are not authorization.
    Source compatibility only; it does not vouch for current model weights/dimension.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def list_documents(self) -> tuple[DocumentSummary, ...]:
        return tuple(DocumentSummary(doc.id, doc.path, doc.title) for doc in self._snapshot())

    def get_document(self, document_id: str) -> DocumentContent:
        if not isinstance(document_id, str) or _DOCUMENT_ID.fullmatch(document_id) is None:
            raise CatalogError("CATALOG_ID", "A document ID is required, not a path.")
        for document in self._snapshot():
            if document.id == document_id:
                return document
        raise CatalogError("CATALOG_NOT_FOUND", "ID does not exist in the active catalog.")

    def _snapshot(self) -> tuple[DocumentContent, ...]:
        try:
            with index_lock(self._settings.index_dir):
                active = read_active(self._settings.index_dir)
                generations = self._settings.index_dir / "generations"
                _directory(generations)
                container = generations / active.generation
                _directory(container)
                corpus = read_corpus(self._settings)
                fingerprint = corpus_fingerprint(corpus.documents)
                expected = CatalogSpec(
                    embedding_model=self._settings.embed_model,
                    corpus_fingerprint=fingerprint,
                )
                result = []
                count = 0
                with IndexStore.open_catalog(container / "index", expected) as store:
                    if (
                        store.manifest.fingerprint != active.manifest_sha256
                        or store.count != active.chunks
                    ):
                        raise StorageError("INDEX_ACTIVE", "Inconsistent generation; reindex.")
                    for source in corpus.documents:
                        document = chunk_document(source, expected.chunking.config)
                        for offset in range(0, len(document.chunks), VERIFY_BATCH_SIZE):
                            chunks = document.chunks[offset : offset + VERIFY_BATCH_SIZE]
                            nodes = store.get_nodes([chunk.chunk_id for chunk in chunks])
                            for chunk, node in zip(chunks, nodes, strict=True):
                                metadata = asdict(chunk)
                                del metadata["text"]
                                metadata["chunking_fingerprint"] = document.chunking_fingerprint
                                # IndexStore validates format/types; here, check ALL
                                # provenance against the current original source.
                                if (
                                    node.text != chunk.text
                                    or node.node_id != chunk.chunk_id
                                    or node.metadata != metadata
                                    or node.source_node is None
                                    or node.source_node.node_id != document.document_id
                                ):
                                    raise StorageError(
                                        "INDEX_RECORD", "Inconsistent provenance; reindex."
                                    )
                            count += len(chunks)
                        result.append(
                            DocumentContent(
                                document.document_id, source.path, document.title, source.text
                            )
                        )
                    if count != active.chunks:
                        raise StorageError("INDEX_RECORD", "Incomplete corpus; reindex.")
                # Source editing does not take part in flock. Detect observable
                # changes during verification/closing, without promising an FS snapshot.
                if corpus_fingerprint(read_corpus(self._settings).documents) != fingerprint:
                    raise CatalogError("CATALOG_CHANGED", "Sources changed; reindex.")
                return tuple(result)
        except CatalogError:
            raise
        except StorageError as error:
            raise CatalogError(error.code, "Index unavailable/incompatible; reindex.") from None
        except CorpusError as error:
            raise CatalogError(
                error.code, "Source unreadable/unsafe; review and reindex."
            ) from None
        except Exception:
            raise CatalogError("CATALOG_READ", "Could not validate the catalog; reindex.") from None
