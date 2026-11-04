"""Catálogo sobre generaciones Chroma reales/sintéticas, sin Ollama ni red."""

import json
import os
import subprocess
import sys
from dataclasses import FrozenInstanceError, asdict

import pytest
from llama_index.core.schema import NodeRelationship, RelatedNodeInfo

from docvernia import catalog
from docvernia.catalog import CatalogError, DocumentCatalog
from docvernia.chunking import chunk_document
from docvernia.config import Settings
from docvernia.corpus import read_corpus
from docvernia.embeddings import EmbeddingBatch
from docvernia.generations import ActiveGeneration, index_lock, publish_active
from docvernia.manifest import (
    CatalogSpec,
    ChunkingSpec,
    IndexSpec,
    StorageError,
    corpus_fingerprint,
)
from docvernia.storage import IndexStore


@pytest.fixture
def indexed(tmp_path):
    settings = Settings(root_dir=tmp_path)
    settings.docs_dir.mkdir(parents=True)
    (settings.docs_dir / "ñested").mkdir()
    (settings.docs_dir / "a.md").write_bytes(
        ("\ufeff# Título 漢字\r\n# Repetido\r\n" + "línea ñ\r\n" * 80).encode()
    )
    (settings.docs_dir / "ñested" / "b.MD").write_text("Sin heading ni salto final.\u2028字")
    (settings.docs_dir / "c.md").write_text("\n\n# Otro\n```sh\nNO_EXECUTE\n```\n")
    (settings.docs_dir / "empty.md").write_text("\n")
    (settings.docs_dir / "ignore.txt").write_text("NO_INDEX")
    corpus = read_corpus(settings)
    spec = IndexSpec(
        embedding_model=settings.embed_model,
        embedding_digest="a" * 64,
        dimension=3,
        corpus_fingerprint=corpus_fingerprint(corpus.documents),
    )
    with index_lock(settings.index_dir, exclusive=True):
        container = settings.index_dir / "generations" / ("gen_" + "1" * 32)
        path = container / "index"
        with IndexStore.create(path, spec) as store:
            for source in corpus.documents:
                document = chunk_document(source)
                store.add(
                    document,
                    EmbeddingBatch(
                        settings.embed_model, 3, ((0.2, 0.4, 0.8),) * len(document.chunks)
                    ),
                )
            active = ActiveGeneration(
                generation=container.name,
                manifest_sha256=store.manifest.fingerprint,
                chunks=store.count,
            )
        publish_active(settings.index_dir, active)
    return settings, spec, corpus, path


def test_list_get_raw_text_title_id_order_and_immutability(indexed):
    settings, spec, corpus, path = indexed
    service = DocumentCatalog(settings)
    summaries = service.list_documents()
    assert [row.path for row in summaries] == [source.path for source in corpus.documents]
    assert [row.title for row in summaries] == ["Título 漢字", "Otro", "b"]
    for summary, source in zip(summaries, corpus.documents, strict=True):
        chunked = chunk_document(source)
        assert summary.id == chunked.document_id
        assert summary.path == source.path and not os.path.isabs(summary.path)
        assert set(asdict(summary)) == {"id", "path", "title"}
        document = service.get_document(summary.id)
        assert document.text == source.text
        assert document.text.encode() == (settings.docs_dir / source.path).read_bytes()
        assert document.id == summary.id and document.title == summary.title
        with pytest.raises(FrozenInstanceError):
            document.text = "changed"
    with pytest.raises(FrozenInstanceError):
        summaries[0].path = "/outside.md"
    # Toda apertura se cierra; no lock residual después de devolver DTOs.
    with index_lock(settings.index_dir, exclusive=True):
        pass
    assert service.list_documents() == summaries


@pytest.mark.parametrize(
    "value",
    [
        None,
        True,
        1,
        [],
        {},
        "",
        "a.md",
        "../secret.md",
        "/etc/passwd",
        "a/../../x.md",
        "%2e%2e%2fsecret.md",
        "C:\\secret.md",
        "doc_" + "a" * 63,
        "doc_" + "g" * 64,
        "doc_" + "A" * 64,
        "doc_" + "a" * 64 + "\n",
        "doc_" + "a" * 64 + "/../x",
        "\x00",
    ],
)
def test_invalid_ids_rejected_before_any_io(tmp_path, monkeypatch, value):
    def forbidden(*args, **kwargs):
        pytest.fail("ID inválido no debe abrir filesystem")

    monkeypatch.setattr(catalog, "read_corpus", forbidden)
    monkeypatch.setattr(catalog, "index_lock", forbidden)
    with pytest.raises(CatalogError) as error:
        DocumentCatalog(Settings(root_dir=tmp_path)).get_document(value)
    assert error.value.code == "CATALOG_ID"
    assert "secret" not in str(error.value) and "/etc" not in str(error.value)


def test_unknown_well_formed_id_is_not_a_path(indexed):
    settings, *_ = indexed
    with pytest.raises(CatalogError) as error:
        DocumentCatalog(settings).get_document("doc_" + "f" * 64)
    assert error.value.code == "CATALOG_NOT_FOUND"
    assert "f" * 64 not in str(error.value)


@pytest.mark.parametrize("operation", ["list", "get"])
@pytest.mark.parametrize(
    "change", ["edit", "remove", "add", "rename", "blank", "symlink", "hardlink"]
)
def test_changed_sources_fail_closed_and_request_reindex(indexed, operation, change):
    settings, spec, corpus, path = indexed
    service = DocumentCatalog(settings)
    known = service.list_documents()[0].id
    target = settings.docs_dir / "a.md"
    if change == "edit":
        target.write_bytes(target.read_bytes() + b"change\n")
    elif change == "remove":
        target.unlink()
    elif change == "add":
        (settings.docs_dir / "new.md").write_text("new content")
    elif change == "rename":
        target.rename(settings.docs_dir / "new.md")
    elif change == "blank":
        target.write_text("\n")
    elif change == "symlink":
        outside = settings.root_dir / "outside.md"
        outside.write_text("PRIVATE_OUTSIDE")
        target.unlink()
        target.symlink_to(outside)
    else:
        os.link(target, settings.root_dir / "outside.md")
    with pytest.raises(CatalogError, match="reindexar") as error:
        service.list_documents() if operation == "list" else service.get_document(known)
    assert error.value.code in {"INDEX_INCOMPATIBLE", "UNSAFE_PATH"}
    assert "PRIVATE" not in str(error.value) and str(settings.docs_dir) not in str(error.value)
    with index_lock(settings.index_dir, exclusive=True):
        pass


def test_unindexed_ignored_and_blank_sources_not_exposed(indexed):
    settings, *_ = indexed
    service = DocumentCatalog(settings)
    before = service.list_documents()
    (settings.docs_dir / "ignore.txt").write_text("CHANGED")
    (settings.docs_dir / "empty.md").write_text("  \r\n")
    outside = settings.root_dir / "outside.md"
    outside.write_text("PRIVATE_OUTSIDE")
    (settings.docs_dir / "link.md").symlink_to(outside)
    assert service.list_documents() == before
    assert all(doc.path not in {"ignore.txt", "empty.md", "link.md"} for doc in before)


@pytest.mark.parametrize("change", ["invalid_utf8", "nul", "oversize", "missing_root"])
def test_source_errors_are_safe(indexed, change):
    settings, *_ = indexed
    if change == "missing_root":
        settings = settings.model_copy(update={"docs_dir": settings.docs_dir / "missing"})
    else:
        value = {"invalid_utf8": b"\xff", "nul": b"x\x00", "oversize": b"x" * 100}[change]
        (settings.docs_dir / "a.md").write_bytes(value)
        if change == "oversize":
            settings = settings.model_copy(update={"max_file_bytes": 50})
    with pytest.raises(CatalogError, match="reindexar") as error:
        DocumentCatalog(settings).list_documents()
    assert error.value.code in {"INVALID_UTF8", "INVALID_CONTENT", "FILE_SIZE_LIMIT", "READ_ERROR"}
    assert str(settings.docs_dir) not in str(error.value)


@pytest.mark.parametrize("change", ["heading", "offset", "text", "source", "id", "escaped_path"])
def test_all_provenance_compared_against_current_source(indexed, monkeypatch, change):
    settings, *_ = indexed
    original = IndexStore.get_nodes

    def altered(self, ids):
        nodes = original(self, ids)
        if change == "heading":
            nodes[-1].metadata["heading"] = "wrong but well-typed"
        elif change == "offset":
            nodes[-1].metadata["start_line"] += 1
        elif change == "escaped_path":
            nodes[-1].metadata["path"] = "../../secret.md"
        elif change == "text":
            nodes[-1].text = "unrelated"
        elif change == "source":
            nodes[-1].relationships[NodeRelationship.SOURCE] = RelatedNodeInfo(node_id="wrong")
        else:
            nodes[-1].id_ = "wrong"
        return nodes

    monkeypatch.setattr(IndexStore, "get_nodes", altered)
    with pytest.raises(CatalogError) as error:
        DocumentCatalog(settings).list_documents()
    assert error.value.code == "INDEX_RECORD"


@pytest.mark.parametrize("change", ["missing", "extra"])
def test_no_partial_or_extra_index_records(indexed, change):
    settings, spec, corpus, path = indexed
    with IndexStore.open(path, spec) as store:
        if change == "missing":
            store._collection.delete(ids=[chunk_document(corpus.documents[0]).chunks[0].chunk_id])
        else:
            store._collection.add(
                ids=["unexpected"], embeddings=[[0.2, 0.4, 0.8]], documents=["bad"]
            )
    with pytest.raises(CatalogError) as error:
        DocumentCatalog(settings).list_documents()
    assert error.value.code == "INDEX_ACTIVE"


@pytest.mark.parametrize("change", ["heading", "line_numbers"])
def test_coherently_corrupt_persisted_provenance_rejected_not_just_count(indexed, change):
    settings, spec, corpus, path = indexed
    chunk_id = chunk_document(corpus.documents[0]).chunks[0].chunk_id
    with IndexStore.open(path, spec) as store:
        raw = store._collection.get(ids=[chunk_id], include=["metadatas"])["metadatas"][0]
        node = json.loads(raw["_node_content"])
        updates = (
            {"heading": "Forged but coherent"}
            if change == "heading"
            else {
                "start_line": node["metadata"]["start_line"] + 20,
                "end_line": node["metadata"]["end_line"] + 20,
            }
        )
        node["metadata"].update(updates)
        raw.update(updates)
        raw["_node_content"] = json.dumps(node)
        store._collection.update(ids=[chunk_id], metadatas=[raw])
        # La lectura estricta antigua permite estos metadatos bien tipados y
        # coherentes internamente, pero no coteja las coordenadas con la fuente.
        assert all(
            store.get_nodes([chunk_id])[0].metadata[key] == value for key, value in updates.items()
        )
    with pytest.raises(CatalogError) as error:
        DocumentCatalog(settings).list_documents()
    assert error.value.code == "INDEX_RECORD"


def test_equal_count_replaced_id_cannot_hide_missing_chunk(indexed):
    settings, spec, corpus, path = indexed
    with IndexStore.open(path, spec) as store:
        before = store.count
        store._collection.delete(ids=[chunk_document(corpus.documents[0]).chunks[0].chunk_id])
        store._collection.add(ids=["replacement"], embeddings=[[0.2, 0.4, 0.8]], documents=["bad"])
        assert store.count == before
    with pytest.raises(CatalogError) as error:
        DocumentCatalog(settings).list_documents()
    assert error.value.code == "INDEX_RECORD"


def test_same_count_wrong_active_total_rejected_after_regeneration(indexed, monkeypatch):
    settings, spec, corpus, path = indexed
    count = sum(len(chunk_document(source).chunks) for source in corpus.documents)
    raw = json.loads((settings.index_dir / "ACTIVE").read_text())
    raw["chunks"] = count + 1
    (settings.index_dir / "ACTIVE").write_text(json.dumps(raw))
    monkeypatch.setattr(IndexStore, "count", property(lambda _: count + 1))
    with pytest.raises(CatalogError) as error:
        DocumentCatalog(settings).list_documents()
    assert error.value.code == "INDEX_RECORD"


def test_model_name_changed_rejects_without_opening_backend(indexed, monkeypatch):
    settings, *_ = indexed
    settings = settings.model_copy(update={"embed_model": "another:tag"})

    def forbidden(*args, **kwargs):
        pytest.fail("Compatibilidad debe fallar antes de cliente Chroma")

    monkeypatch.setattr(IndexStore, "_open_validated", forbidden)
    with pytest.raises(CatalogError) as error:
        DocumentCatalog(settings).list_documents()
    assert error.value.code == "INDEX_INCOMPATIBLE"


def test_metadata_only_open_does_not_weaken_full_spec_or_allow_writes(indexed):
    settings, spec, corpus, path = indexed
    current = CatalogSpec(
        embedding_model=settings.embed_model, corpus_fingerprint=spec.corpus_fingerprint
    )
    with IndexStore.open_catalog(path, current) as store:
        assert store.count > 0
        with pytest.raises(StorageError) as error:
            store.add(chunk_document(corpus.documents[0]), EmbeddingBatch("embeddinggemma", 3, ()))
        assert error.value.code == "INDEX_READ_ONLY"
    for update in ({"dimension": 4}, {"embedding_digest": "b" * 64}, {"embedding_digest": None}):
        with pytest.raises(StorageError) as error:
            IndexStore.open(path, spec.model_copy(update=update))
        assert error.value.code == "INDEX_INCOMPATIBLE"
    for chunking in (ChunkingSpec(max_tokens=401), ChunkingSpec(algorithm="unknown")):
        with pytest.raises(StorageError) as error:
            IndexStore.open_catalog(path, current.model_copy(update={"chunking": chunking}))
        assert error.value.code == "INDEX_INCOMPATIBLE"


def test_no_cached_source_and_detect_change_during_validation(indexed, monkeypatch):
    settings, *_ = indexed
    service = DocumentCatalog(settings)
    original = IndexStore.get_nodes
    changed = []

    def edit_source(self, ids):
        nodes = original(self, ids)
        if not changed:
            changed.append(True)
            target = settings.docs_dir / "a.md"
            target.write_bytes(target.read_bytes() + b"new\n")
        return nodes

    monkeypatch.setattr(IndexStore, "get_nodes", edit_source)
    with pytest.raises(CatalogError) as error:
        service.list_documents()
    assert error.value.code == "CATALOG_CHANGED"
    monkeypatch.setattr(IndexStore, "get_nodes", original)
    with pytest.raises(CatalogError) as error:
        service.list_documents()
    assert error.value.code == "INDEX_INCOMPATIBLE"


def test_chunk_validation_uses_bounded_batches(indexed, monkeypatch):
    settings, *_ = indexed
    monkeypatch.setattr(catalog, "VERIFY_BATCH_SIZE", 2)
    original = IndexStore.get_nodes
    calls = []

    def counted(self, ids):
        calls.append(tuple(ids))
        assert 0 < len(ids) <= 2
        return original(self, ids)

    monkeypatch.setattr(IndexStore, "get_nodes", counted)
    DocumentCatalog(settings).list_documents()
    assert len(calls) > 3


@pytest.mark.parametrize("change", ["no_active", "bad_active", "binding", "generation_symlink"])
def test_generation_failures_safe_and_lock_released(indexed, change):
    settings, *_ = indexed
    active = settings.index_dir / "ACTIVE"
    if change == "no_active":
        active.unlink()
    elif change == "bad_active":
        active.write_text('{"generation":"../../outside"}')
    elif change == "binding":
        value = json.loads(active.read_text())
        value["manifest_sha256"] = "b" * 64
        active.write_text(json.dumps(value))
    else:
        generations = settings.index_dir / "generations"
        moved = settings.index_dir / "moved"
        generations.rename(moved)
        generations.symlink_to(moved)
    with pytest.raises(CatalogError):
        DocumentCatalog(settings).list_documents()
    with index_lock(settings.index_dir, exclusive=True):
        pass


def test_content_reads_follow_new_active_generation_without_cache(indexed):
    settings, spec, corpus, path = indexed
    service = DocumentCatalog(settings)
    before = service.list_documents()
    with index_lock(settings.index_dir, exclusive=True):
        container = settings.index_dir / "generations" / ("gen_" + "2" * 32)
        with IndexStore.create(container / "index", spec) as store:
            for source in corpus.documents:
                document = chunk_document(source)
                store.add(
                    document,
                    EmbeddingBatch("embeddinggemma", 3, ((0.4, 0.8, 0.2),) * len(document.chunks)),
                )
            active = ActiveGeneration(
                generation=container.name,
                manifest_sha256=store.manifest.fingerprint,
                chunks=store.count,
            )
        publish_active(settings.index_dir, active)
    assert service.list_documents() == before
    assert service.get_document(before[0].id).text == corpus.documents[0].text


def test_no_index_does_not_create_directories(tmp_path):
    settings = Settings(root_dir=tmp_path)
    with pytest.raises(CatalogError) as error:
        DocumentCatalog(settings).list_documents()
    assert error.value.code == "INDEX_MISSING"
    assert not settings.index_dir.exists() and not settings.docs_dir.exists()


def test_failure_closes_store_before_releasing_shared_lock(indexed, monkeypatch):
    settings, *_ = indexed
    closed = []
    original = IndexStore.close

    def close(self):
        with pytest.raises(StorageError, match="INDEX_BUSY"):
            with index_lock(settings.index_dir, exclusive=True):
                pytest.fail("El lock SH debe seguir tomado durante close")
        original(self)
        closed.append(1)

    def fail(self, ids):
        raise RuntimeError("PRIVATE_INTERNAL /secret path and body")

    monkeypatch.setattr(IndexStore, "close", close)
    monkeypatch.setattr(IndexStore, "get_nodes", fail)
    with pytest.raises(CatalogError) as error:
        DocumentCatalog(settings).list_documents()
    assert error.value.code == "CATALOG_READ"
    assert "PRIVATE" not in str(error.value) and "/secret" not in str(error.value)
    assert closed == [1]
    with index_lock(settings.index_dir, exclusive=True):
        pass


def test_separate_process_reader_busy_during_writer_and_reopens_from_tmp(indexed, tmp_path):
    settings, *_ = indexed
    code = """
import json, socket, sys
from pathlib import Path
from docvernia.config import Settings
from docvernia.catalog import DocumentCatalog, CatalogError
socket.socket.connect = lambda *a, **k: (_ for _ in ()).throw(AssertionError('network'))
try:
    docs = DocumentCatalog(Settings(root_dir=Path(sys.argv[1]))).list_documents()
    print(json.dumps([doc.path for doc in docs]))
except CatalogError as error:
    print(error.code)
    sys.exit(1)
"""
    with index_lock(settings.index_dir, exclusive=True):
        result = subprocess.run(
            [sys.executable, "-c", code, str(settings.root_dir)],
            cwd="/tmp",
            text=True,
            capture_output=True,
            timeout=45,
        )
    assert result.returncode == 1 and result.stdout.strip() == "INDEX_BUSY"
    assert result.stderr == ""
    result = subprocess.run(
        [sys.executable, "-c", code, str(settings.root_dir)],
        cwd="/tmp",
        text=True,
        capture_output=True,
        timeout=45,
    )
    assert result.returncode == 0 and result.stderr == ""
    assert json.loads(result.stdout) == ["a.md", "c.md", "ñested/b.MD"]
