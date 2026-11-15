"""Full rebuild: isolated logical staging until ACTIVE is published, no RAG."""

import shutil
import uuid
from bisect import bisect_left
from dataclasses import dataclass
from pathlib import Path

from docvernia.chunking import ChunkedDocument, chunk_document
from docvernia.config import Settings
from docvernia.corpus import CorpusError, read_corpus
from docvernia.doctor import DoctorError, embedding_identity
from docvernia.embeddings import EmbeddingError, EmbeddingService
from docvernia.generations import ActiveGeneration, index_lock, publish_active
from docvernia.local_models import create_embed_model
from docvernia.manifest import IndexSpec, StorageError, corpus_fingerprint
from docvernia.storage import IndexStore

VERIFY_BATCH_SIZE = 128


@dataclass(frozen=True)
class IndexReport:
    generation: str
    files: int
    chunks: int
    skipped: int
    dimension: int
    errors: int = 0
    durability_warning: bool = False


class IndexingError(Exception):
    """Resumen seguro; files/chunks cuentan writes terminados, no progreso futuro."""

    def __init__(self, code: str, files: int, chunks: int, skipped: int) -> None:
        self.code = code
        self.files = files
        self.chunks = chunks
        self.skipped = skipped
        super().__init__(code)


def _embedding_texts(document: ChunkedDocument) -> list[str]:
    """Whitespace representation only: a useful neighbor from the same document.

    Ordinal proximity, ties go to the previous one. Do not modify stored text/IDs;
    do not invent semantics for whitespace or search neighbors at quadratic cost.
    """
    donors = [i for i, chunk in enumerate(document.chunks) if chunk.text.strip()]
    if not donors:
        raise StorageError("INDEX_EMPTY", "Document without useful content for embeddings.")
    texts = []
    for index, chunk in enumerate(document.chunks):
        if chunk.text.strip():
            texts.append(chunk.text)
            continue
        position = bisect_left(donors, index)
        nearby = donors[max(0, position - 1) : position + 1]
        donor = min(nearby, key=lambda candidate: (abs(candidate - index), candidate))
        texts.append(document.chunks[donor].text)
    return texts


def rebuild(settings: Settings) -> IndexReport:
    """LOCK_EX spans corpus/model/build/verification/publication/cleanup.

    Fixed physical path: unreferenced generations are staging and are never reused.
    Do not delete old generations. API/MCP must be stopped and future readers
    must use open_active; the direct IndexStore is low level, without a lock.
    """
    files = chunks = skipped = 0
    candidate: Path | None = None
    activation_attempted = False
    try:
        with index_lock(settings.index_dir, exclusive=True):
            try:
                # Do not migrate, replace or delete direct 03.1 indexes.
                if (settings.index_dir / "manifest.json").exists() or (
                    settings.index_dir / "chroma"
                ).exists():
                    raise StorageError("INDEX_LAYOUT", "Low-level index: choose a new INDEX_DIR.")
                generations = settings.index_dir / "generations"
                generations.mkdir(exist_ok=True)
                if generations.is_symlink() or not generations.is_dir():
                    raise StorageError("INDEX_LAYOUT", "generations must be a local directory.")
                corpus = read_corpus(settings)
                skipped = len(corpus.skipped)
                if not corpus.documents:
                    raise StorageError("INDEX_EMPTY", "No useful Markdown; keep ACTIVE.")
                fingerprint = corpus_fingerprint(corpus.documents)
                identity = embedding_identity(settings)
                first = chunk_document(corpus.documents[0])
                # Model/service owns the sync client; close BEFORE attempting publication.
                with EmbeddingService(create_embed_model(settings)) as embeddings:
                    initial = embeddings.embed_texts(_embedding_texts(first))
                    spec = IndexSpec(
                        embedding_model=identity.model_name,
                        embedding_digest=identity.digest,
                        dimension=initial.dimension,
                        corpus_fingerprint=fingerprint,
                    )
                    name = "gen_" + uuid.uuid4().hex
                    container = generations / name
                    container.mkdir(exist_ok=False)
                    # Only after a successful mkdir does this invocation own the candidate.
                    candidate = container
                    with IndexStore.create(container / "index", spec) as store:
                        for number, source in enumerate(corpus.documents):
                            document = first if number == 0 else chunk_document(source)
                            batch = (
                                initial
                                if number == 0
                                else embeddings.embed_texts(_embedding_texts(document))
                            )
                            ids = store.add(document, batch)
                            files += 1
                            chunks += len(ids)
                        manifest_sha = store.manifest.fingerprint
                # Reopen after closing writer and service. Verify ALL expected
                # IDs in bounded groups; one handle's count is not enough.
                with IndexStore.open(container / "index", spec) as verified:
                    if verified.count != chunks:
                        raise StorageError("INDEX_VERIFY", "Inconsistent written count.")
                    for source in corpus.documents:
                        document = chunk_document(source)
                        for offset in range(0, len(document.chunks), VERIFY_BATCH_SIZE):
                            batch_chunks = document.chunks[offset : offset + VERIFY_BATCH_SIZE]
                            nodes = verified.get_nodes([c.chunk_id for c in batch_chunks])
                            if any(
                                node.text != chunk.text
                                for node, chunk in zip(nodes, batch_chunks, strict=True)
                            ):
                                raise StorageError("INDEX_VERIFY", "Inconsistent written text.")
                if corpus_fingerprint(read_corpus(settings).documents) != fingerprint:
                    raise StorageError("INDEX_CHANGED", "Corpus changed; retry the rebuild.")
                if embedding_identity(settings) != identity:
                    raise StorageError("INDEX_CHANGED", "Model changed; retry the rebuild.")
                active = ActiveGeneration(
                    generation=name, manifest_sha256=manifest_sha, chunks=chunks
                )
                # From here a signal can arrive after os.replace but before
                # Python returns: do NOT delete the candidate or assume rollback.
                activation_attempted = True
                warning = publish_active(settings.index_dir, active)
                return IndexReport(name, files, chunks, skipped, spec.dimension, 0, warning)
            finally:
                if candidate is not None and not activation_attempted:
                    # Only proven ownership, with all its handles already closed.
                    # A cleanup failure leaves orphan staging, never activates it.
                    shutil.rmtree(candidate, ignore_errors=True)
    except (StorageError, CorpusError, DoctorError, EmbeddingError) as error:
        code = "INDEX_ACTIVATION_UNCERTAIN" if activation_attempted else error.code
        raise IndexingError(code, files, chunks, skipped) from None
    except KeyboardInterrupt:
        code = "INDEX_ACTIVATION_UNCERTAIN" if activation_attempted else "INDEX_CANCELLED"
        raise IndexingError(code, files, chunks, skipped) from None
    except Exception:
        code = "INDEX_ACTIVATION_UNCERTAIN" if activation_attempted else "INDEX_BUILD"
        raise IndexingError(code, files, chunks, skipped) from None
