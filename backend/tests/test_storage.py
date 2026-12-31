"""Real local Chroma persistence with synthetic vectors; no network or models."""

import json
import math
import os
import subprocess
import sys
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from docvernia import storage
from docvernia.chunking import ChunkedDocument, chunk_document
from docvernia.corpus import SourceDocument
from docvernia.embeddings import EmbeddingBatch
from docvernia.manifest import (
    ChunkingSpec,
    IndexManifest,
    IndexSpec,
    StorageError,
    corpus_fingerprint,
)
from docvernia.storage import IndexStore


@pytest.fixture
def source() -> SourceDocument:
    text = (
        "\ufeff# Repeated\r\n"
        + "Unicode: ñ, 漢字, 🙂.\r\n" * 90
        + "# Repeated\r\n```py\r\nx = 1\r\n```\r\n"
    )
    return SourceDocument("guides/note.md", text, len(text.encode("utf-8")))


@pytest.fixture
def document(source: SourceDocument) -> ChunkedDocument:
    return chunk_document(source)


@pytest.fixture
def spec(source: SourceDocument) -> IndexSpec:
    return IndexSpec(
        embedding_model="embeddinggemma",
        embedding_digest="a" * 64,
        dimension=3,
        corpus_fingerprint=corpus_fingerprint([source]),
    )


def batch(document: ChunkedDocument) -> EmbeddingBatch:
    return EmbeddingBatch("embeddinggemma", 3, ((0.1, 0.4, 0.9),) * len(document.chunks))


@pytest.fixture
def store(tmp_path: Path, spec: IndexSpec):
    with IndexStore.create(tmp_path / "index", spec) as value:
        yield value


def test_roundtrip_close_reopen(tmp_path, document, spec):
    path = tmp_path / "index"
    with IndexStore.create(path, spec) as first:
        assert first.count == 0
        ids = first.add(document, batch(document))
        assert first.count == len(document.chunks) > 1
        assert any(chunk.overlap_tokens for chunk in document.chunks)
        manifest = first.manifest
        assert first._collection._embedding_function is None
        assert first._collection.configuration["hnsw"]["space"] == "cosine"
    first.close()
    for operation in [
        lambda: first.count,
        lambda: first.add(document, batch(document)),
        lambda: first.get_nodes([]),
        lambda: first.__enter__(),
    ]:
        with pytest.raises(StorageError, match="INDEX_CLOSED"):
            operation()
    with IndexStore.open(path, spec) as reopened:
        assert reopened.manifest == manifest
        assert reopened._collection._embedding_function is None
        nodes = reopened.get_nodes(list(reversed(ids)))
        assert [node.node_id for node in nodes] == list(reversed(ids))
        for chunk, node in zip(reversed(document.chunks), nodes, strict=True):
            assert node.text == chunk.text
            assert node.metadata["path"] == document.path
            assert node.metadata["heading"] == chunk.heading
            assert node.metadata["start_line"] == chunk.start_line
            assert node.metadata["end_line"] == chunk.end_line
            assert node.metadata["start_offset"] == chunk.start_offset
            assert node.metadata["core_start_offset"] == chunk.core_start_offset
            assert node.metadata["content_hash"] == chunk.content_hash
            assert node.metadata["document_id"] == document.document_id
            assert node.source_node.node_id == document.document_id
        assert reopened.count == len(ids)
        assert reopened.get_nodes([]) == ()
        with pytest.raises(AttributeError):
            reopened.manifest = manifest
        with pytest.raises(ValidationError):
            reopened.manifest.spec.dimension = 4


@pytest.mark.parametrize(
    "vector",
    [
        (1e-300, 1e-300, 1e-300),
        (-1e-300, -1e-300, -1e-300),
        (1e300, 1.0, 0.0),
        (-1e300, 1.0, 0.0),
        (3.4028236e38, 0.0, 1.0),
        (-3.4028236e38, 0.0, 1.0),
    ],
)
@pytest.mark.parametrize("bad_last", [False, True])
def test_float32_invalid_conversion_rejected_before_any_write(
    store, document, monkeypatch, vector, bad_last
):
    vectors = list(batch(document).vectors)
    assert len(vectors) > 1
    vectors[-1 if bad_last else 0] = vector

    def forbidden(self, nodes):
        pytest.fail("No backend write for invalid float32 representation")

    monkeypatch.setattr(type(store._vectors), "add", forbidden)
    with pytest.raises(StorageError, match="INDEX_INPUT"):
        store.add(document, EmbeddingBatch("embeddinggemma", 3, tuple(vectors)))
    assert store.count == 0
    # Input failure does not poison the handle or prevent a later valid read.
    assert store.get_nodes([]) == ()


def test_float32_valid_conversion_supplied_to_backend(store, document, monkeypatch):
    from chromadb.api.types import normalize_embeddings

    original_add = type(store._vectors).add
    seen = []

    def capture(self, nodes):
        seen.extend(tuple(node.embedding) for node in nodes)
        return original_add(self, nodes)

    monkeypatch.setattr(type(store._vectors), "add", capture)
    vectors = ((0.1, 1e-300, 1.0),) * len(document.chunks)
    ids = store.add(document, EmbeddingBatch("embeddinggemma", 3, vectors))
    assert seen == [(0.10000000149011612, 0.0, 1.0)] * len(ids)
    assert [value.tolist() for value in normalize_embeddings([list(row) for row in seen])] == [
        list(row) for row in seen
    ]
    persisted = store._collection.get(ids=list(ids), include=["embeddings"])["embeddings"]
    assert len(persisted) == len(ids)
    for row in persisted:
        assert all(math.isfinite(float(value)) for value in row)
        assert any(row)
    assert store.count == len(document.chunks)


@pytest.mark.parametrize(
    "field",
    [
        "section_index",
        "start_offset",
        "end_offset",
        "core_start_offset",
        "start_line",
        "end_line",
        "estimated_tokens",
        "overlap_tokens",
    ],
)
@pytest.mark.parametrize("kind", [bool, float])
@pytest.mark.parametrize("last", [False, True])
def test_strict_chunk_coordinates_before_any_write(store, document, monkeypatch, field, kind, last):
    chunks = list(document.chunks)
    index = -1 if last else 0
    chunks[index] = replace(chunks[index], **{field: kind(getattr(chunks[index], field))})

    def forbidden(self, nodes):
        pytest.fail("No backend write for invalid provenance types")

    monkeypatch.setattr(type(store._vectors), "add", forbidden)
    with pytest.raises(StorageError, match="INDEX_INPUT"):
        store.add(replace(document, chunks=tuple(chunks)), batch(document))
    assert store.count == 0


@pytest.mark.parametrize("kind", [bool, float])
@pytest.mark.parametrize("last", [False, True])
def test_strict_section_coordinates(store, document, kind, last):
    sections = list(document.sections)
    index = -1 if last else 0
    sections[index] = replace(sections[index], level=kind(sections[index].level))
    with pytest.raises(StorageError, match="INDEX_INPUT"):
        store.add(replace(document, sections=tuple(sections)), batch(document))
    assert store.count == 0


def test_strict_document_size(store, document):
    with pytest.raises(StorageError, match="INDEX_INPUT"):
        store.add(replace(document, size_bytes=float(document.size_bytes)), batch(document))
    assert store.count == 0


def test_fingerprint_source_exact_and_order_independent(source):
    empty = SourceDocument("empty.md", "", 0)
    value = corpus_fingerprint([source, empty])
    assert value == corpus_fingerprint([empty, source])
    assert value != corpus_fingerprint([source])
    assert value != corpus_fingerprint([replace(source, path="other.md"), empty])
    text = source.text.replace("\r\n", "\n")
    assert value != corpus_fingerprint(
        [SourceDocument(source.path, text, len(text.encode())), empty]
    )
    with pytest.raises(ValueError):
        corpus_fingerprint([source, source])
    with pytest.raises(ValueError):
        corpus_fingerprint([replace(source, size_bytes=1)])


@pytest.mark.parametrize(
    "path", ["", "/etc/file.md", "../out.md", "a/../out.md", "a//b.md", "./a.md", ".", "a\x00b.md"]
)
def test_fingerprint_rejects_paths(source, path):
    with pytest.raises(ValueError):
        corpus_fingerprint([replace(source, path=path)])


def test_manifest_serialization_identity(spec):
    value = IndexManifest(created_at=datetime.now(UTC), spec=spec)
    assert IndexManifest.model_validate_json(value.canonical_bytes()) == value
    assert len(value.fingerprint) == 64
    assert ChunkingSpec().fingerprint == spec.chunking.fingerprint
    canonical = IndexSpec(
        **{
            **spec.model_dump(),
            "embedding_model": "embeddinggemma:latest",
            "embedding_digest": "sha256:" + "A" * 64,
        }
    )
    value.require_compatible(canonical)
    assert spec.embedding_model == "embeddinggemma:latest"
    unknown = IndexSpec(**{**spec.model_dump(), "embedding_digest": None})
    IndexManifest(created_at=datetime.now(UTC), spec=unknown).require_compatible(unknown)


@pytest.mark.parametrize(
    "change",
    [
        {"dimension": 0},
        {"dimension": True},
        {"dimension": "3"},
        {"dimension": 3.0},
        {"embedding_digest": "bad"},
        {"embedding_model": "https://cloud/model"},
        {"corpus_fingerprint": "bad"},
        {"extra": 1},
        {"chunking": {"target_tokens": True}},
        {"chunking": {"overlap_tokens": 1000}},
        {"chunking": {"max_tokens": 2}},
    ],
)
def test_invalid_spec(spec, change):
    with pytest.raises(ValueError):
        IndexSpec(**{**spec.model_dump(), **change})


@pytest.mark.parametrize(
    "change",
    [
        {"embedding_model": "other:tag"},
        {"embedding_digest": "b" * 64},
        {"embedding_digest": None},
        {"dimension": 4},
        {"corpus_fingerprint": "f" * 64},
        {"chunking": {"target_tokens": 340}},
        {"chunking": {"overlap_tokens": 49}},
        {"chunking": {"algorithm": "future"}},
        {"chunking": {"estimator": "future"}},
    ],
)
def test_incompatible_before_client(store, tmp_path, spec, monkeypatch, change):
    expected = IndexSpec(**{**spec.model_dump(), **change})
    monkeypatch.setattr(
        storage.chromadb, "PersistentClient", lambda **kwargs: pytest.fail("Do not open")
    )
    with pytest.raises(StorageError, match="INDEX_INCOMPATIBLE"):
        IndexStore.open(tmp_path / "index", expected)


def test_unknown_digest_cannot_silently_replace_known(store, tmp_path, spec):
    unknown = IndexSpec(**{**spec.model_dump(), "embedding_digest": None})
    with pytest.raises(StorageError, match="INDEX_INCOMPATIBLE"):
        IndexStore.open(tmp_path / "index", unknown)


def test_never_clobber_existing(store, tmp_path, spec, document):
    ids = store.add(document, batch(document))
    raw = (tmp_path / "index" / "manifest.json").read_bytes()
    with pytest.raises(StorageError, match="INDEX_CREATE"):
        IndexStore.create(tmp_path / "index", spec)
    assert (tmp_path / "index" / "manifest.json").read_bytes() == raw
    assert store.get_nodes(ids)[0].text == document.chunks[0].text


@pytest.mark.parametrize(
    "kind",
    [
        "missing",
        "empty",
        "garbage",
        "oversize",
        "extra",
        "schema",
        "bool_schema",
        "duplicate",
        "naive_date",
        "offset_date",
        "directory",
        "symlink",
        "fifo",
    ],
)
def test_bad_manifest_before_client(tmp_path, spec, monkeypatch, kind):
    path = tmp_path / "index"
    path.mkdir()
    manifest = path / "manifest.json"
    data = IndexManifest(created_at=datetime.now(UTC), spec=spec).model_dump(mode="json")
    if kind == "missing":
        pass
    elif kind == "directory":
        manifest.mkdir()
    elif kind == "symlink":
        target = tmp_path / "other"
        target.write_text(json.dumps(data))
        manifest.symlink_to(target)
    elif kind == "fifo":
        os.mkfifo(manifest)
    elif kind in {"empty", "garbage", "oversize", "duplicate"}:
        manifest.write_text(
            {
                "empty": "",
                "garbage": "no JSON",
                "oversize": " " * 65537,
                "duplicate": '{"schema_version":1,"schema_version":1}',
            }[kind]
        )
    else:
        if kind == "extra":
            data["extra"] = 1
        if kind == "schema":
            data["schema_version"] = 2
        if kind == "bool_schema":
            data["schema_version"] = True
        if kind == "naive_date":
            data["created_at"] = "2026-11-03T22:00:00"
        if kind == "offset_date":
            data["created_at"] = "2026-11-03T22:00:00+01:00"
        manifest.write_text(json.dumps(data))
    monkeypatch.setattr(
        storage.chromadb, "PersistentClient", lambda **kw: pytest.fail("Do not open")
    )
    with pytest.raises(StorageError, match="INDEX_INVALID"):
        IndexStore.open(path, spec)
    assert not (path / "chroma").exists()


def test_missing_database_never_created(tmp_path, spec, monkeypatch):
    path = tmp_path / "index"
    path.mkdir()
    (path / "manifest.json").write_bytes(
        IndexManifest(created_at=datetime.now(UTC), spec=spec).canonical_bytes()
    )
    monkeypatch.setattr(
        storage.chromadb, "PersistentClient", lambda **kw: pytest.fail("Do not open")
    )
    with pytest.raises(StorageError, match="INDEX_INVALID"):
        IndexStore.open(path, spec)
    assert not (path / "chroma").exists()


def test_manifest_database_binding(store, tmp_path, spec):
    path = tmp_path / "index"
    store.close()
    data = json.loads((path / "manifest.json").read_text())
    data["created_at"] = "2020-01-01T00:00:00Z"
    (path / "manifest.json").write_text(json.dumps(data))
    with pytest.raises(StorageError, match="INDEX_INVALID"):
        IndexStore.open(path, spec)


def test_missing_collection_is_not_recreated(store, tmp_path, spec):
    store._client.delete_collection(store.manifest.collection_name)
    store.close()
    with pytest.raises(StorageError, match="INDEX_INVALID"):
        IndexStore.open(tmp_path / "index", spec)


@pytest.mark.parametrize(
    "change",
    [
        {"model_name": "wrong"},
        {"dimension": 4},
        {"dimension": True},
        {"vectors": ()},
        {"vectors": ((1.0, 2.0),)},
        {"vectors": ((True, 1.0, 2.0),)},
        {"vectors": ((0.0, 0.0, 0.0),)},
        {"vectors": ((float("nan"), 1.0, 2.0),)},
        {"vectors": ((float("inf"), 1.0, 2.0),)},
        {"vectors": (("1", 2, 3),)},
    ],
)
def test_invalid_batch_no_partial_write(store, document, change):
    invalid = replace(batch(document), **change)
    if "vectors" in change and len(change["vectors"]) == 1:
        invalid = replace(invalid, vectors=change["vectors"] * len(document.chunks))
    with pytest.raises(StorageError, match="INDEX_INPUT"):
        store.add(document, invalid)
    assert store.count == 0


@pytest.mark.parametrize("kind", ["path", "hash", "chunking", "lines", "text", "ids", "size"])
def test_invalid_document_no_write(store, document, kind):
    changes = {
        "path": {"path": "../escape.md"},
        "hash": {"content_hash": "f" * 64},
        "chunking": {"chunking_fingerprint": "f" * 64},
        "lines": {"chunks": (replace(document.chunks[0], start_line=999), *document.chunks[1:])},
        "text": {"chunks": (replace(document.chunks[0], text="wrong"), *document.chunks[1:])},
        "ids": {"chunks": (replace(document.chunks[0], chunk_id="wrong"), *document.chunks[1:])},
        "size": {"size_bytes": 1},
    }
    with pytest.raises(StorageError, match="INDEX_INPUT"):
        store.add(replace(document, **changes[kind]), batch(document))
    assert store.count == 0


def test_duplicate_not_upsert(store, document):
    ids = store.add(document, batch(document))
    with pytest.raises(StorageError, match="INDEX_DUPLICATE"):
        store.add(document, batch(document))
    assert store.count == len(ids)
    assert store.get_nodes(ids)


@pytest.mark.parametrize("ids", [["missing"], ["a", "a"], [""], "abc", [None], None, b"x"])
def test_bad_or_missing_recovery_ids(store, ids):
    with pytest.raises(StorageError):
        store.get_nodes(ids)


def test_corrupt_metadata_no_legacy_fallback(store, document):
    ids = store.add(document, batch(document))
    metadata = store._collection.get(ids=[ids[0]])["metadatas"][0]
    metadata["_node_content"] = "not JSON"
    store._collection.update(ids=[ids[0]], metadatas=[metadata])
    with pytest.raises(StorageError, match="INDEX_RECORD"):
        store.get_nodes(ids)


def test_write_failure_poisons_handle(store, document, monkeypatch):
    original = store._vectors.add

    def partial(self, nodes):
        original(nodes[:1])
        raise RuntimeError("private document and path")

    monkeypatch.setattr(storage.ChromaVectorStore, "add", partial)
    with pytest.raises(StorageError, match="INDEX_WRITE") as caught:
        store.add(document, batch(document))
    assert "private" not in str(caught.value)
    assert caught.value.__suppress_context__
    with pytest.raises(StorageError, match="INDEX_CLOSED"):
        store.get_nodes([])
    store.close()


def test_local_client_ignores_environment(tmp_path, spec, monkeypatch):
    monkeypatch.setenv("CHROMA_API_IMPL", "chromadb.api.fastapi.FastAPI")
    monkeypatch.setenv("CHROMA_SERVER_HOST", "remote.invalid")
    monkeypatch.setenv("CHROMA_OTEL_COLLECTION_ENDPOINT", "https://remote.invalid")
    monkeypatch.setenv("CHROMA_SERVER_CORS_ALLOW_ORIGINS", "invalid JSON")
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("CHROMA_API_IMPL=bad\nANONYMIZED_TELEMETRY=True\n")
    with IndexStore.create(tmp_path / "index", spec) as value:
        settings = value._client.get_settings()
        assert settings.chroma_api_impl == "chromadb.api.rust.RustBindingsAPI"
        assert settings.anonymized_telemetry is False
        assert settings.chroma_otel_collection_endpoint == ""
        assert settings.chroma_server_host is None
        assert value.count == 0


def test_empty_document_explicitly_empty(store):
    source = SourceDocument("empty.md", "", 0)
    empty = chunk_document(source)
    assert store.add(empty, EmbeddingBatch("embeddinggemma", 3, ())) == ()
    assert store.count == 0


def test_root_paths(tmp_path, spec):
    with pytest.raises(StorageError, match="INDEX_PATH"):
        IndexStore.create(Path("relative"), spec)
    target = tmp_path / "target"
    target.mkdir()
    link = tmp_path / "link"
    link.symlink_to(target, target_is_directory=True)
    with pytest.raises(StorageError, match="INDEX_PATH"):
        IndexStore.open(link, spec)
    assert not list(target.iterdir())


def test_init_failure_closes_owned_client(tmp_path, spec, monkeypatch):
    original = storage.chromadb.PersistentClient
    closed = []

    def factory(**kwargs):
        client = original(**kwargs)
        close = client.close

        def tracked_close():
            closed.append(client)
            close()

        monkeypatch.setattr(client, "close", tracked_close)
        return client

    monkeypatch.setattr(storage.chromadb, "PersistentClient", factory)
    monkeypatch.setattr(
        storage, "ChromaVectorStore", lambda **kw: (_ for _ in ()).throw(ValueError("private"))
    )
    with pytest.raises(StorageError, match="INDEX_CREATE"):
        IndexStore.create(tmp_path / "index", spec)
    assert len(closed) == 1
    assert not (tmp_path / "index" / "manifest.json").exists()


def test_second_process_recovers_disk(tmp_path, spec, document):
    path = tmp_path / "index"
    with IndexStore.create(path, spec) as value:
        ids = value.add(document, batch(document))
    code = """
import json, socket, sys
from pathlib import Path
from docvernia.manifest import IndexSpec
from docvernia.storage import IndexStore

def blocked(*args, **kwargs):
    raise AssertionError("No network")
socket.socket.connect = blocked
socket.socket.connect_ex = blocked
socket.create_connection = blocked
spec = IndexSpec.model_validate_json(sys.argv[2])
with IndexStore.open(Path(sys.argv[1]), spec) as value:
    ids = json.loads(sys.argv[3])
    nodes = value.get_nodes(ids)
    assert value.count == len(ids)
    print(json.dumps([node.text for node in nodes], ensure_ascii=False))
"""
    result = subprocess.run(
        [sys.executable, "-c", code, str(path), spec.model_dump_json(), json.dumps(ids)],
        text=True,
        capture_output=True,
        timeout=30,
        cwd=tmp_path,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == [chunk.text for chunk in document.chunks]


def test_public_close_does_not_stop_other_live_client(tmp_path, spec):
    path = tmp_path / "index"
    with IndexStore.create(path, spec) as first:
        with IndexStore.open(path, spec) as second:
            first.close()
            assert second.count == 0


@pytest.mark.parametrize("field", ["start_line", "core_start_offset", "estimated_tokens"])
def test_recovery_rejects_coherently_corrupt_metadata(store, document, field):
    ids = store.add(document, batch(document))
    metadata = store._collection.get(ids=[ids[0]])["metadatas"][0]
    serialized = json.loads(metadata["_node_content"])
    serialized["metadata"][field] = True
    metadata[field] = True
    metadata["_node_content"] = json.dumps(serialized)
    store._collection.update(ids=[ids[0]], metadatas=[metadata])
    with pytest.raises(StorageError, match="INDEX_RECORD"):
        store.get_nodes(ids)
