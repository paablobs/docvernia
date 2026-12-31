"""Real search in temporary Chroma with synthetic vectors; sockets blocked."""

import errno
import json
import os
import subprocess
import sys
from dataclasses import FrozenInstanceError, asdict

import pytest

from docvernia import cli, generations, search
from docvernia.chunking import chunk_document
from docvernia.config import Settings
from docvernia.corpus import read_corpus
from docvernia.doctor import DoctorError, EmbeddingIdentity
from docvernia.embeddings import EmbeddingBatch, EmbeddingError
from docvernia.generations import ActiveGeneration, ai_lock, index_lock, publish_active
from docvernia.manifest import CatalogSpec, IndexSpec, StorageError, corpus_fingerprint
from docvernia.search import SearchError, SearchService
from docvernia.storage import IndexStore


class FakeModel:
    model_name = "embeddinggemma"

    def __init__(self):
        self.closed = False
        self.inputs = []
        self.vector = [1.0, 0.0, 0.0]

    def get_query_embedding(self, query):
        self.inputs.append(query)
        return self.vector

    def get_text_embedding_batch(self, *args, **kwargs):
        pytest.fail("No corpus embedding, probe or rebuild during search")

    def close(self):
        self.closed = True


@pytest.fixture
def indexed(tmp_path, monkeypatch):
    settings = Settings(root_dir=tmp_path)
    settings.docs_dir.mkdir(parents=True)
    (settings.docs_dir / "a.md").write_bytes(
        ("\ufeff# Title ñ 漢字\r\n" + "original αβ\r\n" * 480).encode()
    )
    (settings.docs_dir / "b.md").write_text("# Other\nDifferent document with no trailing newline")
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
                vector = (1.0, 0.0, 0.0) if source.path == "a.md" else (0.0, 1.0, 0.0)
                store.add(
                    document,
                    EmbeddingBatch(settings.embed_model, 3, (vector,) * len(document.chunks)),
                )
            active = ActiveGeneration(
                generation=container.name,
                manifest_sha256=store.manifest.fingerprint,
                chunks=store.count,
            )
        publish_active(settings.index_dir, active)
    models = []

    def factory(settings):
        model = FakeModel()
        models.append(model)
        return model

    monkeypatch.setattr(search, "create_embed_model", factory)
    monkeypatch.setattr(
        search, "embedding_identity", lambda _: EmbeddingIdentity("embeddinggemma:latest", "a" * 64)
    )
    return settings, spec, corpus, path, models


def test_top_k_exact_source_score_dto_and_cleanup(indexed):
    settings, spec, corpus, path, models = indexed
    expected = {c.chunk_id: c for source in corpus.documents for c in chunk_document(source).chunks}
    before = (settings.index_dir / "ACTIVE").read_bytes()
    hits = SearchService(settings).search("  consulta 漢字\r\n", 3)
    assert len(hits) == 3 and len({hit.chunk_id for hit in hits}) == 3
    for hit in hits:
        chunk = expected[hit.chunk_id]
        assert hit.path == "a.md" and hit.score == pytest.approx(1.0)
        assert asdict(hit) == {
            key: getattr(chunk, key) for key in asdict(hit) if key != "score"
        } | {"score": hit.score}
        with pytest.raises(FrozenInstanceError):
            hit.text = "changed"
    assert models[0].closed and models[0].inputs == ["  consulta 漢字\r\n"]
    assert (settings.index_dir / "ACTIVE").read_bytes() == before
    with index_lock(settings.index_dir, exclusive=True):
        with ai_lock(settings.index_dir):
            pass


def test_defaults_limits_less_than_requested_and_second_query_no_cache(indexed, monkeypatch):
    settings, spec, corpus, path, models = indexed
    service = SearchService(settings)
    assert len(service.search("first")) == settings.retrieval_top_k
    assert len(service.search("all", 20)) == sum(
        len(chunk_document(s).chunks) for s in corpus.documents
    )
    second = FakeModel()
    second.vector = [0.0, 1.0, 0.0]
    monkeypatch.setattr(search, "create_embed_model", lambda _: second)
    hits = service.search("otra", 1)
    assert len(hits) == 1 and hits[0].path == "b.md" and second.closed


@pytest.mark.parametrize(
    "value", [None, True, 12, [], {}, "", " \r\n", "a\x00b", "\ud800", "a" * 2001]
)
def test_invalid_query_before_any_io(tmp_path, monkeypatch, value):
    monkeypatch.setattr(search, "index_lock", lambda *a, **kw: pytest.fail("Invalid I/O"))
    with pytest.raises(SearchError) as error:
        SearchService(Settings(root_dir=tmp_path)).search(value)
    assert error.value.code == "SEARCH_INPUT"


@pytest.mark.parametrize("value", [True, False, 0, -1, 21, 1.0, "4", [], {}, float("nan")])
def test_invalid_top_k_before_io(tmp_path, monkeypatch, value):
    monkeypatch.setattr(search, "index_lock", lambda *a, **kw: pytest.fail("Invalid I/O"))
    with pytest.raises(SearchError, match="SEARCH_INPUT"):
        SearchService(Settings(root_dir=tmp_path)).search("valid", value)


def test_exact_max_question_and_configured_default(indexed):
    settings, *_ = indexed
    settings = Settings(root_dir=settings.root_dir, max_question_chars=3, retrieval_top_k=1)
    assert len(SearchService(settings).search("字ab")) == 1
    with pytest.raises(SearchError, match="SEARCH_INPUT"):
        SearchService(settings).search("字abc")


def test_missing_index_before_ollama(tmp_path, monkeypatch):
    monkeypatch.setattr(search, "embedding_identity", lambda _: pytest.fail("No index, no HTTP"))
    with pytest.raises(SearchError, match="INDEX_MISSING"):
        SearchService(Settings(root_dir=tmp_path)).search("valid")
    assert not (tmp_path / "data").exists()


@pytest.mark.parametrize(
    "change", ["digest", "unknown", "model", "dimension", "corpus", "chunking"]
)
def test_full_current_spec_incompatibility(indexed, monkeypatch, change):
    settings, spec, corpus, path, models = indexed
    if change == "digest":
        monkeypatch.setattr(
            search,
            "embedding_identity",
            lambda _: EmbeddingIdentity(spec.embedding_model, "b" * 64),
        )
    elif change == "unknown":
        monkeypatch.setattr(
            search, "embedding_identity", lambda _: EmbeddingIdentity(spec.embedding_model, None)
        )
    elif change == "model":
        settings = Settings(root_dir=settings.root_dir, embed_model="other")
        monkeypatch.setattr(
            search, "embedding_identity", lambda _: EmbeddingIdentity("other:latest", "a" * 64)
        )
        FakeModel.model_name = "other"
    elif change == "dimension":

        def factory(_):
            model = FakeModel()
            model.vector = [1.0, 0.0]
            models.append(model)
            return model

        monkeypatch.setattr(search, "create_embed_model", factory)
    elif change == "corpus":
        (settings.docs_dir / "a.md").write_text(
            (settings.docs_dir / "a.md").read_text().replace("original", "altered")
        )
    else:
        from docvernia.manifest import ChunkingSpec

        spec = spec.model_copy(update={"chunking": ChunkingSpec(target_tokens=349)})
        active = generations.read_active(settings.index_dir)
        # Correct binding of a manifest with another configuration: validating ACTIVE is not enough.
        with IndexStore.open(
            path,
            IndexSpec(
                embedding_model=settings.embed_model,
                embedding_digest="a" * 64,
                dimension=3,
                corpus_fingerprint=corpus_fingerprint(corpus.documents),
            ),
        ) as store:
            manifest = store.manifest.model_copy(update={"spec": spec})
            store._collection.modify(metadata={"manifest_sha256": manifest.fingerprint})
        (path / "manifest.json").write_bytes(manifest.canonical_bytes())
        with index_lock(settings.index_dir, exclusive=True):
            publish_active(
                settings.index_dir,
                active.model_copy(update={"manifest_sha256": manifest.fingerprint}),
            )
    try:
        with pytest.raises(SearchError) as error:
            SearchService(settings).search("valid")
        assert error.value.code in ("INDEX_INCOMPATIBLE", "SEARCH_CHANGED")
        assert all(model.closed for model in models)
    finally:
        FakeModel.model_name = "embeddinggemma"


def test_identity_change_during_query_rejected_and_model_closed(indexed, monkeypatch):
    settings, spec, corpus, path, models = indexed
    identities = iter(
        [
            EmbeddingIdentity(spec.embedding_model, "a" * 64),
            EmbeddingIdentity(spec.embedding_model, "b" * 64),
        ]
    )
    monkeypatch.setattr(search, "embedding_identity", lambda _: next(identities))
    with pytest.raises(SearchError, match="SEARCH_MODEL_CHANGED"):
        SearchService(settings).search("valid")
    assert models[0].closed


def test_both_unknown_digests_are_explicitly_allowed(indexed, monkeypatch):
    settings, spec, corpus, path, models = indexed
    spec = spec.model_copy(update={"embedding_digest": None})
    with IndexStore.open(path, spec.model_copy(update={"embedding_digest": "a" * 64})) as store:
        manifest = store.manifest.model_copy(update={"spec": spec})
        store._collection.modify(metadata={"manifest_sha256": manifest.fingerprint})
    (path / "manifest.json").write_bytes(manifest.canonical_bytes())
    with index_lock(settings.index_dir, exclusive=True):
        active = generations.read_active(settings.index_dir)
        publish_active(
            settings.index_dir, active.model_copy(update={"manifest_sha256": manifest.fingerprint})
        )
    monkeypatch.setattr(
        search, "embedding_identity", lambda _: EmbeddingIdentity(spec.embedding_model, None)
    )
    assert SearchService(settings).search("valid", 1)


@pytest.mark.parametrize("where", ["embedding", "query", "storeclose", "modelclose", "sources"])
def test_failure_cleanup_safe_messages_and_no_partial_results(indexed, monkeypatch, where):
    settings, spec, corpus, path, models = indexed

    def fail(*a, **kw):
        raise RuntimeError("PRIVATE_QUERY SECRET_SOURCE /etc/passwd")

    if where == "embedding":
        monkeypatch.setattr(FakeModel, "get_query_embedding", fail)
    elif where == "query":
        monkeypatch.setattr(IndexStore, "query", fail)
    elif where == "storeclose":
        original = IndexStore.close

        def close(store):
            original(store)
            fail()

        monkeypatch.setattr(IndexStore, "close", close)
    elif where == "modelclose":
        original = FakeModel.close

        def close(model):
            original(model)
            fail()

        monkeypatch.setattr(FakeModel, "close", close)
    else:
        original = search.read_corpus
        calls = 0

        def read(settings):
            nonlocal calls
            calls += 1
            if calls == 2:
                (settings.docs_dir / "b.md").write_text("# Changed\n")
            return original(settings)

        monkeypatch.setattr(search, "read_corpus", read)
    with pytest.raises(SearchError) as error:
        SearchService(settings).search("PRIVATE_QUERY")
    assert "PRIVATE_QUERY" not in str(error.value) and "SECRET_SOURCE" not in str(error.value)
    assert models[0].closed
    with index_lock(settings.index_dir, exclusive=True):
        with ai_lock(settings.index_dir):
            pass


@pytest.mark.parametrize(
    "code", ["MODEL_MISSING", "MODEL_REMOTE", "OLLAMA_TIMEOUT", "EMBED_TIMEOUT"]
)
def test_controlled_errors_keep_code_no_payload(indexed, monkeypatch, code):
    settings, *_ = indexed

    def fail(*args):
        if code.startswith("EMBED"):
            raise EmbeddingError(code, "SECRET")
        raise DoctorError(code, "SECRET")

    monkeypatch.setattr(search, "embedding_identity", fail)
    with pytest.raises(SearchError) as error:
        SearchService(settings).search("valid")
    assert error.value.code == code and "SECRET" not in str(error.value)


@pytest.mark.parametrize(
    "field,value", [("heading", "forged"), ("start_line", 2), ("path", "../outside.md")]
)
def test_corrupt_provenance_rejected(indexed, field, value):
    settings, spec, corpus, path, models = indexed
    chunk = chunk_document(corpus.documents[0]).chunks[0]
    with IndexStore.open(path, spec) as store:
        node = store.get_nodes([chunk.chunk_id])[0]
        node.metadata[field] = value
        node.embedding = [1.0, 0.0, 0.0]
        store._vectors.delete_nodes([chunk.chunk_id])
        store._vectors.add([node])
    with pytest.raises(SearchError) as error:
        SearchService(settings).search("valid", 20)
    assert error.value.code in ("INDEX_QUERY", "INDEX_RECORD")


@pytest.mark.parametrize(
    "vector", [[1e300] * 3, [1e-300] * 3, [float("nan"), 1, 0], [True, 0, 0], [0, 0, 0], [1, 0]]
)
def test_float32_and_raw_vectors_rejected_before_backend(indexed, monkeypatch, vector):
    settings, spec, corpus, path, models = indexed
    with IndexStore.open(path, spec) as store:
        monkeypatch.setattr(
            type(store._collection),
            "query",
            lambda *a, **kw: pytest.fail("Invalid query must not reach backend"),
        )
        with pytest.raises(StorageError, match="INDEX_INPUT"):
            store.query(vector, 1)


@pytest.mark.parametrize(
    "response",
    [
        {},
        {"ids": [], "distances": []},
        {"ids": [["x"]], "distances": [[None]]},
        {"ids": [["x"]], "distances": [[float("nan")]]},
        {"ids": [["x"]], "distances": [[True]]},
        {"ids": [["x"]], "distances": [["0.1"]]},
        {"ids": [["x"]], "distances": [[float("inf")]]},
        {"ids": [["x"], ["y"]], "distances": [[1], [2]]},
        {"ids": [["x", "x"]], "distances": [[0, 0]]},
        {"ids": [[{}]], "distances": [[0]]},
        {"ids": [["missing"]], "distances": [[0]]},
    ],
)
def test_malformed_backend_results_fail_closed(indexed, monkeypatch, response):
    settings, spec, corpus, path, models = indexed
    with IndexStore.open(path, spec) as store:
        monkeypatch.setattr(type(store._collection), "query", lambda *a, **kw: response)
        with pytest.raises(StorageError, match="INDEX_QUERY"):
            store.query([1, 0, 0], 1)


def test_negative_cosine_score_sorted_not_probability(indexed, monkeypatch):
    settings, spec, corpus, path, models = indexed
    ids = [chunk_document(s).chunks[0].chunk_id for s in corpus.documents]
    with IndexStore.open(path, spec) as store:

        def query(collection, **kwargs):
            assert set(kwargs) == {"query_embeddings", "n_results", "include"}
            assert kwargs["include"] == ["distances"] and kwargs["n_results"] == 2
            return {"ids": [ids], "distances": [[2.0, 0.25]]}

        monkeypatch.setattr(type(store._collection), "query", query)
        hits = store.query([0.1, 0.2, 0.3], 2)
        assert [score for _, score in hits] == [0.75, -1.0]
        assert [node.node_id for node, _ in hits] == ids[::-1]
    with IndexStore.open_catalog(
        path,
        CatalogSpec(
            embedding_model=settings.embed_model, corpus_fingerprint=spec.corpus_fingerprint
        ),
    ) as store:
        with pytest.raises(StorageError, match="INDEX_READ_ONLY"):
            store.query([1, 0, 0], 1)
    with pytest.raises(StorageError, match="INDEX_CLOSED"):
        store.query([1, 0, 0], 1)


@pytest.mark.parametrize("mode", ["reader_ai", "writer"])
def test_busy_cross_process_no_inference_and_release(indexed, monkeypatch, mode):
    settings, spec, corpus, path, models = indexed
    code = """
import sys
from pathlib import Path
from contextlib import nullcontext
from docvernia.generations import index_lock, ai_lock
root=Path(sys.argv[1])
with index_lock(root, exclusive=sys.argv[2]=='writer'):
    with ai_lock(root) if sys.argv[2]=='reader_ai' else nullcontext():
        print('READY', flush=True)
        sys.stdin.read()
"""
    process = subprocess.Popen(
        [sys.executable, "-c", code, str(settings.index_dir), mode],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert process.stdout.readline().strip() == "READY"
        with pytest.raises(SearchError, match="AI_BUSY" if mode == "reader_ai" else "INDEX_BUSY"):
            SearchService(settings).search("valid")
        assert not models
    finally:
        process.kill()
        process.communicate(timeout=20)
    assert SearchService(settings).search("valid", 1)


@pytest.mark.parametrize("kind", ["symlink", "hardlink", "fifo"])
def test_unsafe_ai_lock_rejected_without_hanging(indexed, kind):
    settings, *_ = indexed
    lock = settings.index_dir / ".ai.lock"
    outside = settings.root_dir / "outside"
    outside.write_text("untouched")
    if kind == "symlink":
        lock.symlink_to(outside)
    elif kind == "hardlink":
        os.link(outside, lock)
    else:
        os.mkfifo(lock)
    with pytest.raises(SearchError, match="AI_LOCK"):
        SearchService(settings).search("valid")
    assert outside.read_text() == "untouched"


def test_ai_lock_io_is_not_busy(indexed, monkeypatch):
    settings, *_ = indexed
    original = generations.fcntl.flock

    def fail(fd, flags):
        if flags == generations.fcntl.LOCK_EX | generations.fcntl.LOCK_NB:
            raise OSError(errno.EIO, "PRIVATE")
        return original(fd, flags)

    monkeypatch.setattr(generations.fcntl, "flock", fail)
    with pytest.raises(SearchError, match="AI_LOCK"):
        SearchService(settings).search("valid")


def test_store_get_duplicate_raw_ids_rejected(indexed, monkeypatch):
    settings, spec, corpus, path, models = indexed
    with IndexStore.open(path, spec) as store:
        node_id = chunk_document(corpus.documents[0]).chunks[0].chunk_id
        response = store._collection.get(ids=[node_id], include=["documents", "metadatas"])
        for key in ["ids", "documents", "metadatas"]:
            response[key] *= 2
        monkeypatch.setattr(type(store._collection), "get", lambda *a, **kw: response)
        with pytest.raises(StorageError, match="INDEX_RECORD"):
            store.get_nodes([node_id])


def test_cli_search_json_and_controlled_error(indexed, monkeypatch, capsys):
    settings, *_ = indexed
    from docvernia import config

    monkeypatch.setattr(config, "load_settings", lambda: settings)
    assert cli.main(["search", "valid", "--top-k", "1"]) == 0
    output = capsys.readouterr()
    assert output.err == "" and len(json.loads(output.out)["hits"]) == 1
    assert "\\u" in output.out
    assert cli.main(["search", "PRIVATE", "--top-k", "21"]) == 1
    output = capsys.readouterr()
    assert output.out == "" and json.loads(output.err)["code"] == "SEARCH_INPUT"
    assert "PRIVATE" not in output.err

    def fail():
        raise ValueError("SECRET")

    monkeypatch.setattr(config, "load_settings", fail)
    assert cli.main(["search", "valid"]) == 2
    output = capsys.readouterr()
    assert "CONFIG_INVALID" in output.err and "SECRET" not in output.err


@pytest.mark.parametrize("value", [True, 0, 21, 1.0, "1"])
def test_store_query_top_k_validated_before_backend(indexed, monkeypatch, value):
    settings, spec, corpus, path, models = indexed
    with IndexStore.open(path, spec) as store:
        monkeypatch.setattr(
            type(store._collection), "query", lambda *a, **kw: pytest.fail("No query")
        )
        with pytest.raises(StorageError, match="INDEX_INPUT"):
            store.query([1, 0, 0], value)


@pytest.mark.parametrize("change", ["active_count", "active_sha", "manifest_missing"])
def test_active_and_manifest_invalid_fail_closed(indexed, change):
    settings, spec, corpus, path, models = indexed
    with index_lock(settings.index_dir, exclusive=True):
        active = generations.read_active(settings.index_dir)
        if change == "active_count":
            publish_active(
                settings.index_dir, active.model_copy(update={"chunks": active.chunks + 1})
            )
        elif change == "active_sha":
            publish_active(
                settings.index_dir, active.model_copy(update={"manifest_sha256": "b" * 64})
            )
        else:
            (path / "manifest.json").unlink()
    with pytest.raises(SearchError) as error:
        SearchService(settings).search("valid")
    assert error.value.code in ("SEARCH_CHANGED", "INDEX_ACTIVE", "INDEX_INVALID")
    assert all(model.closed for model in models)


def test_cancel_cli_and_locks_released(indexed, monkeypatch, capsys):
    settings, spec, corpus, path, models = indexed
    from docvernia import config

    def cancel(*args):
        raise KeyboardInterrupt

    monkeypatch.setattr(FakeModel, "get_query_embedding", cancel)
    monkeypatch.setattr(config, "load_settings", lambda: settings)
    assert cli.main(["search", "PRIVATE"]) == 130
    output = capsys.readouterr()
    assert output.out == "" and json.loads(output.err)["code"] == "SEARCH_CANCELLED"
    assert "PRIVATE" not in output.err and models[0].closed
    with index_lock(settings.index_dir, exclusive=True):
        with ai_lock(settings.index_dir):
            pass


def test_ai_lock_inode_stable_across_searches(indexed):
    settings, *_ = indexed
    service = SearchService(settings)
    service.search("first", 1)
    inode = (settings.index_dir / ".ai.lock").stat().st_ino
    service.search("second", 1)
    assert (settings.index_dir / ".ai.lock").stat().st_ino == inode


def test_empty_low_level_store_query_returns_empty_without_backend(tmp_path, monkeypatch):
    spec = IndexSpec(embedding_model="embeddinggemma", dimension=3, corpus_fingerprint="a" * 64)
    with IndexStore.create(tmp_path / "empty", spec) as store:
        monkeypatch.setattr(
            type(store._collection), "query", lambda *a, **kw: pytest.fail("No query")
        )
        assert store.query([1, 0, 0], 1) == ()
