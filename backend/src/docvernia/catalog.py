"""Catálogo offline del corpus activo; sin búsqueda, embeddings ni lectura por path."""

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
    """Código estable/mensaje fijo: sin textos, IDs o rutas del usuario."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        super().__init__(f"{code}: {message}")


class DocumentCatalog:
    """Cada operación valida una instantánea de lectura, sin caché persistente.

    LOCK_SH protege de escritores cooperantes, NO de editores de fuentes. Mantener
    corpus estable. Devuelve texto ya leído por read_corpus, nunca reabre un path
    recibido del usuario o de metadata. IDs deterministas no son autorización.
    Compatibilidad solo de fuentes; no acredita pesos/dimensión actuales del modelo.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def list_documents(self) -> tuple[DocumentSummary, ...]:
        return tuple(DocumentSummary(doc.id, doc.path, doc.title) for doc in self._snapshot())

    def get_document(self, document_id: str) -> DocumentContent:
        if not isinstance(document_id, str) or _DOCUMENT_ID.fullmatch(document_id) is None:
            raise CatalogError("CATALOG_ID", "Se requiere un ID documental, no una ruta.")
        for document in self._snapshot():
            if document.id == document_id:
                return document
        raise CatalogError("CATALOG_NOT_FOUND", "ID inexistente en el catálogo activo.")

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
                        raise StorageError("INDEX_ACTIVE", "Generación inconsistente; reindexar.")
                    for source in corpus.documents:
                        document = chunk_document(source, expected.chunking.config)
                        for offset in range(0, len(document.chunks), VERIFY_BATCH_SIZE):
                            chunks = document.chunks[offset : offset + VERIFY_BATCH_SIZE]
                            nodes = store.get_nodes([chunk.chunk_id for chunk in chunks])
                            for chunk, node in zip(chunks, nodes, strict=True):
                                metadata = asdict(chunk)
                                del metadata["text"]
                                metadata["chunking_fingerprint"] = document.chunking_fingerprint
                                # IndexStore valida formato/tipos; aquí cotejar TODA
                                # la procedencia contra la fuente original actual.
                                if (
                                    node.text != chunk.text
                                    or node.node_id != chunk.chunk_id
                                    or node.metadata != metadata
                                    or node.source_node is None
                                    or node.source_node.node_id != document.document_id
                                ):
                                    raise StorageError(
                                        "INDEX_RECORD", "Procedencia inconsistente; reindexar."
                                    )
                            count += len(chunks)
                        result.append(
                            DocumentContent(
                                document.document_id, source.path, document.title, source.text
                            )
                        )
                    if count != active.chunks:
                        raise StorageError("INDEX_RECORD", "Corpus incompleto; reindexar.")
                # La edición de fuentes no participa en flock. Detectar cambios
                # observables durante verificación/cierre, sin prometer snapshot FS.
                if corpus_fingerprint(read_corpus(self._settings).documents) != fingerprint:
                    raise CatalogError("CATALOG_CHANGED", "Fuentes cambiaron; reindexar.")
                return tuple(result)
        except CatalogError:
            raise
        except StorageError as error:
            raise CatalogError(error.code, "Índice no disponible/compatible; reindexar.") from None
        except CorpusError as error:
            raise CatalogError(
                error.code, "Fuente no legible/segura; revisar y reindexar."
            ) from None
        except Exception:
            raise CatalogError("CATALOG_READ", "No se pudo validar catálogo; reindexar.") from None
