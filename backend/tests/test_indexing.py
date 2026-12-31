"""Real rebuild over temporary Chroma; synthetic embeddings and no network."""

import json
import os
import subprocess
import sys
from pathlib import Path

import httpx
import pytest

from docvernia import generations, indexing
from docvernia.chunking import chunk_document
from docvernia.cli import main
from docvernia.config import Settings
from docvernia.corpus import read_corpus
from docvernia.doctor import DoctorError, EmbeddingIdentity, embedding_identity
from docvernia.embeddings import EmbeddingError
from docvernia.generations import ActiveGeneration, index_lock, open_active, read_active
from docvernia.indexing import IndexingError, rebuild
from docvernia.manifest import IndexSpec, StorageError, corpus_fingerprint
from docvernia.storage import IndexStore


class FakeModel:
    model_name = "embeddinggemma"

    def __init__(self):
        self.inputs = []
        self.closed = False

    def get_text_embedding_batch(self, texts, show_progress=False):
        self.inputs.extend(texts)
        return [[0.2, 0.4, 0.8] for _ in texts]

    def close(self):
        self.closed = True


@pytest.fixture
def setup(tmp_path, monkeypatch):
    settings = Settings(root_dir=tmp_path)
    settings.docs_dir.mkdir(parents=True)
    (settings.docs_dir / "a.md").write_text("# One\n" + "Unicode ñ and 漢字.\n" * 90)
    (settings.docs_dir / "b.md").write_text("# Two\r\n```py\r\nx = 1\r\n```\r\n")
    (settings.docs_dir / "empty.md").write_text("\n")
    models = []

    def factory(_settings):
        model = FakeModel()
        models.append(model)
        return model

    monkeypatch.setattr(indexing, "create_embed_model", factory)
    monkeypatch.setattr(
        indexing,
        "embedding_identity",
        lambda _: EmbeddingIdentity("embeddinggemma:latest", "a" * 64),
    )
    return settings, models


def expected(settings):
    return IndexSpec(
        embedding_model=settings.embed_model,
        embedding_digest="a" * 64,
        dimension=3,
        corpus_fingerprint=corpus_fingerprint(read_corpus(settings).documents),
    )


def assert_old_active(settings, raw, spec):
    assert (settings.index_dir / "ACTIVE").read_bytes() == raw
    with open_active(settings.index_dir, spec) as store:
        assert store.count > 0


def test_rebuild_twice_and_reopen_without_duplicates(setup):
    settings, models = setup
    corpus = read_corpus(settings)
    all_chunks = [chunk for source in corpus.documents for chunk in chunk_document(source).chunks]
    reports = []
    for _ in range(2):
        report = rebuild(settings)
        reports.append(report)
        assert report.files == 2 and report.skipped == 1 and report.errors == 0
        assert report.chunks == len(all_chunks) and report.dimension == 3
        assert models[-1].closed
        assert models[-1].inputs == [c.text for c in all_chunks]  # Reuse the first batch, no probe.
        with open_active(settings.index_dir, expected(settings)) as store:
            assert store.count == len(all_chunks)
            nodes = store.get_nodes([c.chunk_id for c in all_chunks])
            assert [node.text for node in nodes] == [c.text for c in all_chunks]
    assert reports[0].generation != reports[1].generation
    assert len(list((settings.index_dir / "generations").iterdir())) == 2
    old = settings.index_dir / "generations" / reports[0].generation / "index"
    with IndexStore.open(old, expected(settings)) as store:
        assert store.count == len(all_chunks)


@pytest.mark.parametrize("stage", ["create", "write", "close", "reopen", "verify", "model_close"])
def test_precommit_failure_preserves_old_and_discards_only_owned_staging(setup, monkeypatch, stage):
    settings, models = setup
    rebuild(settings)
    raw = (settings.index_dir / "ACTIVE").read_bytes()
    spec = expected(settings)
    previous = set((settings.index_dir / "generations").iterdir())
    if stage == "model_close":

        def fail_close(self):
            self.closed = True
            raise RuntimeError("private internal detail")

        monkeypatch.setattr(FakeModel, "close", fail_close)
    elif stage == "write":
        original = IndexStore.add

        def fail_write(self, document, batch):
            original(self, document, batch)  # Real partial write, never activate.
            raise StorageError("INDEX_WRITE", "private internal detail")

        monkeypatch.setattr(IndexStore, "add", fail_write)
    elif stage == "close":
        original = IndexStore.close
        calls = []

        def fail_close(self):
            original(self)
            calls.append(1)
            if len(calls) == 1:
                raise OSError("private internal detail")

        monkeypatch.setattr(IndexStore, "close", fail_close)
    else:
        name = {"create": "create", "reopen": "open", "verify": "get_nodes"}[stage]

        def fail(*args, **kwargs):
            raise StorageError("INDEX_VERIFY", "private internal detail")

        monkeypatch.setattr(IndexStore, name, fail)
    with pytest.raises(IndexingError) as error:
        rebuild(settings)
    assert "private" not in str(error.value)
    assert set((settings.index_dir / "generations").iterdir()) == previous
    assert models[-1].closed
    monkeypatch.undo()
    assert_old_active(settings, raw, spec)


@pytest.mark.parametrize("change", ["corpus", "digest", "unknown", "tag", "read_failure"])
def test_changes_during_build_abort_before_activation(setup, monkeypatch, change):
    settings, _ = setup
    rebuild(settings)
    raw = (settings.index_dir / "ACTIVE").read_bytes()
    spec = expected(settings)
    identity = indexing.embedding_identity
    reader = indexing.read_corpus
    calls = []
    if change in ("corpus", "read_failure"):

        def reread(value):
            calls.append(1)
            if len(calls) == 2:
                if change == "read_failure":
                    raise OSError("private")
                (value.docs_dir / "a.md").write_text("# Changed\n")
            return reader(value)

        monkeypatch.setattr(indexing, "read_corpus", reread)
    else:

        def changed(value):
            calls.append(1)
            if len(calls) == 1:
                return identity(value)
            if change == "digest":
                return EmbeddingIdentity("embeddinggemma:latest", "b" * 64)
            if change == "unknown":
                return EmbeddingIdentity("embeddinggemma:latest", None)
            return EmbeddingIdentity("other:latest", "a" * 64)

        monkeypatch.setattr(indexing, "embedding_identity", changed)
    with pytest.raises(IndexingError):
        rebuild(settings)
    assert_old_active(settings, raw, spec)
    assert len(list((settings.index_dir / "generations").iterdir())) == 1


def test_embedding_failure_closes_client_and_preserves_active(setup, monkeypatch):
    settings, models = setup
    rebuild(settings)
    raw = (settings.index_dir / "ACTIVE").read_bytes()
    spec = expected(settings)

    def fail(self, *args, **kwargs):
        raise EmbeddingError("EMBED_TIMEOUT", "private")

    monkeypatch.setattr(FakeModel, "get_text_embedding_batch", fail)
    with pytest.raises(IndexingError, match="EMBED_TIMEOUT"):
        rebuild(settings)
    assert models[-1].closed
    assert_old_active(settings, raw, spec)


def test_empty_corpus_does_not_publish_or_load_model(setup):
    settings, models = setup
    rebuild(settings)
    raw = (settings.index_dir / "ACTIVE").read_bytes()
    spec = expected(settings)
    for path in settings.docs_dir.iterdir():
        path.write_text("\n")
    with pytest.raises(IndexingError, match="INDEX_EMPTY") as error:
        rebuild(settings)
    assert error.value.files == error.value.chunks == 0 and error.value.skipped == 3
    assert len(models) == 1
    assert_old_active(settings, raw, spec)


def test_legacy_low_level_index_is_not_overwritten(setup):
    settings, _ = setup
    settings.index_dir.mkdir(parents=True)
    (settings.index_dir / "manifest.json").write_text("keep")
    with pytest.raises(IndexingError, match="INDEX_LAYOUT"):
        rebuild(settings)
    assert (settings.index_dir / "manifest.json").read_text() == "keep"


@pytest.mark.parametrize("when", ["before", "after", "interrupt_after"])
def test_publication_failure_or_signal_never_deletes_potentially_active_candidate(
    setup, monkeypatch, when
):
    settings, _ = setup
    rebuild(settings)
    raw = (settings.index_dir / "ACTIVE").read_bytes()
    spec = expected(settings)
    replace = os.replace

    def fail(source, target):
        if when != "before":
            replace(source, target)
        if when == "interrupt_after":
            raise KeyboardInterrupt
        raise OSError("private failure around commit")

    monkeypatch.setattr(generations.os, "replace", fail)
    with pytest.raises(IndexingError, match="INDEX_ACTIVATION_UNCERTAIN"):
        rebuild(settings)
    # Activation may have happened: no rollback and no deletion after the attempt.
    assert len(list((settings.index_dir / "generations").iterdir())) == 2
    if when == "before":
        assert_old_active(settings, raw, spec)
    else:
        assert (settings.index_dir / "ACTIVE").read_bytes() != raw
        with open_active(settings.index_dir, spec) as store:
            assert store.count > 0
    assert not list(settings.index_dir.glob(".ACTIVE-*"))


def test_postcommit_directory_fsync_failure_is_success_with_warning(setup, monkeypatch):
    settings, _ = setup
    rebuild(settings)
    original = os.fsync
    calls = []

    def fsync(fd):
        calls.append(1)
        if len(calls) == 2:
            raise OSError("directory sync failure")
        original(fd)

    monkeypatch.setattr(generations.os, "fsync", fsync)
    report = rebuild(settings)
    assert report.durability_warning
    with index_lock(settings.index_dir):
        assert read_active(settings.index_dir).generation == report.generation


def test_first_pointer_fsync_failure_leaves_active_unchanged(setup, monkeypatch):
    settings, _ = setup
    rebuild(settings)
    raw = (settings.index_dir / "ACTIVE").read_bytes()

    def fsync(fd):
        raise OSError("private")

    monkeypatch.setattr(generations.os, "fsync", fsync)
    with pytest.raises(IndexingError, match="INDEX_ACTIVATION_UNCERTAIN"):
        rebuild(settings)
    assert_old_active(settings, raw, expected(settings))


@pytest.mark.parametrize(
    "invalid",
    [
        b"{}",
        b"[]",
        b"null",
        b"x" * 4097,
        b'{"schema_version":1,"schema_version":1}',
    ],
)
def test_invalid_active_is_controlled(setup, invalid):
    settings, _ = setup
    rebuild(settings)
    (settings.index_dir / "ACTIVE").write_bytes(invalid)
    with pytest.raises(StorageError, match="INDEX_ACTIVE"):
        with open_active(settings.index_dir, expected(settings)):
            pytest.fail("Invalid ACTIVE opened")


@pytest.mark.parametrize(
    "field,value",
    [
        ("generation", "../../outside"),
        ("generation", "gen_" + "a" * 31),
        ("generation", "GEN_" + "a" * 32),
        ("schema_version", True),
        ("schema_version", 2),
        ("chunks", True),
        ("chunks", 1.0),
        ("chunks", 0),
        ("extra", 1),
        ("manifest_sha256", "x" * 64),
    ],
)
def test_active_schema_strict(field, value):
    body = {"generation": "gen_" + "a" * 32, "chunks": 1, "manifest_sha256": "b" * 64}
    body[field] = value
    with pytest.raises(ValueError):
        ActiveGeneration.model_validate_json(json.dumps(body))


@pytest.mark.parametrize("kind", ["symlink", "fifo", "missing", "count", "hash", "generation_link"])
def test_active_paths_and_binding_fail_closed(setup, kind, tmp_path):
    settings, _ = setup
    rebuild(settings)
    target = settings.index_dir / "ACTIVE"
    active = json.loads(target.read_bytes())
    if kind in ("symlink", "fifo", "missing"):
        target.unlink()
        if kind == "symlink":
            outside = tmp_path / "outside"
            outside.write_text(json.dumps(active))
            target.symlink_to(outside)
        elif kind == "fifo":
            os.mkfifo(target)
    elif kind == "generation_link":
        active["generation"] = "gen_" + "a" * 32
        (settings.index_dir / "generations" / active["generation"]).symlink_to(tmp_path)
        target.write_text(json.dumps(active))
    else:
        active["chunks" if kind == "count" else "manifest_sha256"] = (
            999 if kind == "count" else "f" * 64
        )
        target.write_text(json.dumps(active))
    with pytest.raises(StorageError):
        with open_active(settings.index_dir, expected(settings)):
            pytest.fail("Invalid generation opened")


def test_reader_requires_current_full_spec(setup):
    settings, _ = setup
    rebuild(settings)
    spec = expected(settings).model_copy(update={"dimension": 4})
    with pytest.raises(StorageError, match="INDEX_INCOMPATIBLE"):
        with open_active(settings.index_dir, spec):
            pytest.fail("Incompatible reader opened")


def test_orphan_is_not_reused_and_lock_inode_stable(setup):
    settings, _ = setup
    report = rebuild(settings)
    inode = (settings.index_dir / ".lock").stat().st_ino
    orphan = settings.index_dir / "generations" / ("gen_" + "a" * 32)
    orphan.mkdir()
    (orphan / "keep").write_text("not complete")
    second = rebuild(settings)
    assert second.generation not in (report.generation, orphan.name)
    assert (orphan / "keep").read_text() == "not complete"
    assert (settings.index_dir / ".lock").stat().st_ino == inode


# Separate processes and a stdout/stdin handshake; no sleeps or network.
HOLDER = """
import socket, sys
from pathlib import Path
from docvernia.generations import index_lock
socket.socket.connect=lambda *a,**k: (_ for _ in ()).throw(AssertionError("network"))
with index_lock(Path(sys.argv[1]), exclusive=sys.argv[2]=="writer"):
    print("LOCKED", flush=True)
    sys.stdin.readline()
"""


@pytest.mark.parametrize("holder", ["writer", "reader"])
def test_interprocess_lock_contention_and_release(setup, holder):
    settings, _ = setup
    rebuild(settings)
    with subprocess.Popen(
        [sys.executable, "-c", HOLDER, str(settings.index_dir), holder],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    ) as process:
        try:
            assert process.stdout.readline().strip() == "LOCKED"
            with pytest.raises(IndexingError, match="INDEX_BUSY"):
                rebuild(settings)
            if holder == "writer":
                with pytest.raises(StorageError, match="INDEX_BUSY"):
                    with open_active(settings.index_dir, expected(settings)):
                        pytest.fail("Reader opened during writer")
            else:
                with open_active(settings.index_dir, expected(settings)) as store:
                    assert store.count > 0  # SH/SH allowed.
        finally:
            process.stdin.write("release\n")
            process.stdin.flush()
            assert process.wait(timeout=20) == 0
    assert rebuild(settings).files == 2


def test_reader_lock_is_held_until_store_closed(setup):
    settings, _ = setup
    rebuild(settings)
    with open_active(settings.index_dir, expected(settings)):
        with pytest.raises(IndexingError, match="INDEX_BUSY"):
            rebuild(settings)
    assert rebuild(settings).files == 2


def test_lock_released_after_process_killed(setup):
    settings, _ = setup
    rebuild(settings)
    process = subprocess.Popen(
        [sys.executable, "-c", HOLDER, str(settings.index_dir), "writer"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert process.stdout.readline().strip() == "LOCKED"
    finally:
        process.kill()
        process.communicate(timeout=20)
    assert rebuild(settings).files == 2


@pytest.mark.parametrize("kind", ["symlink", "fifo", "hardlink"])
def test_unsafe_lock_denied(setup, kind, tmp_path):
    settings, _ = setup
    rebuild(settings)
    lock = settings.index_dir / ".lock"
    lock.unlink()  # Fixture without holders; the product never deletes it.
    other = tmp_path / "outside"
    other.write_text("")
    if kind == "symlink":
        lock.symlink_to(other)
    elif kind == "fifo":
        os.mkfifo(lock)
    else:
        os.link(other, lock)
    with pytest.raises(IndexingError, match="INDEX_(LOCK|LAYOUT)"):
        rebuild(settings)


def test_lock_io_failure_is_not_busy(setup, monkeypatch):
    settings, _ = setup

    def fail(*args):
        raise OSError(5, "private IO error")

    monkeypatch.setattr(generations.fcntl, "flock", fail)
    with pytest.raises(IndexingError, match="INDEX_LOCK"):
        rebuild(settings)


def test_missing_active_and_relative_root(tmp_path):
    with pytest.raises(StorageError, match="INDEX_MISSING"):
        with index_lock(tmp_path / "missing"):
            pytest.fail("Missing index opened")
    with pytest.raises(StorageError, match="INDEX_LAYOUT"):
        with index_lock(Path("must-not-create"), exclusive=True):
            pytest.fail("Relative root accepted")
    assert not Path("must-not-create").exists()


@pytest.mark.parametrize(
    "models,result",
    [
        ([{"name": "embeddinggemma"}], None),
        ([{"name": "embeddinggemma:latest", "digest": "sha256:" + "A" * 64}], "a" * 64),
        (
            [
                {"name": "embeddinggemma", "digest": "a" * 64},
                {"name": "embeddinggemma:latest", "digest": "a" * 64},
            ],
            "a" * 64,
        ),
    ],
)
def test_embedding_identity_only_tags_without_llm_or_credentials(
    tmp_path, monkeypatch, models, result
):
    calls = []
    client = httpx.Client

    def request(value):
        calls.append(value)
        assert value.url.path == "/api/tags"
        assert "authorization" not in value.headers
        return httpx.Response(200, json={"models": models})

    def factory(**kwargs):
        assert kwargs["trust_env"] is False and kwargs["follow_redirects"] is False
        assert kwargs["timeout"] == 120.0
        return client(**kwargs, transport=httpx.MockTransport(request))

    monkeypatch.setenv("OLLAMA_API_KEY", "private")
    monkeypatch.setenv("HTTP_PROXY", "https://invalid.example")
    monkeypatch.setattr("docvernia.doctor.httpx.Client", factory)
    value = embedding_identity(Settings(root_dir=tmp_path))
    assert value == EmbeddingIdentity("embeddinggemma:latest", result)
    assert len(calls) == 1


@pytest.mark.parametrize(
    "models,code",
    [
        ([], "MODEL_MISSING"),
        ([{"name": "embeddinggemma", "digest": "bad"}], "OLLAMA_INVALID_RESPONSE"),
        ([{"name": "embeddinggemma", "digest": 1}], "OLLAMA_INVALID_RESPONSE"),
        ([{"name": "embeddinggemma", "remote_host": "private upstream"}], "MODEL_REMOTE"),
        ([{"name": "embeddinggemma", "remote_model": "private upstream"}], "MODEL_REMOTE"),
        (
            [
                {"name": "embeddinggemma", "digest": "a" * 64},
                {"name": "embeddinggemma", "digest": None},
            ],
            "MODEL_AMBIGUOUS",
        ),
    ],
)
def test_embedding_identity_errors_safe(tmp_path, monkeypatch, models, code):
    client = httpx.Client
    monkeypatch.setattr(
        "docvernia.doctor.httpx.Client",
        lambda **kw: client(
            **kw,
            transport=httpx.MockTransport(lambda _: httpx.Response(200, json={"models": models})),
        ),
    )
    with pytest.raises(DoctorError) as error:
        embedding_identity(Settings(root_dir=tmp_path))
    assert error.value.code == code
    assert "private" not in str(error.value)


def test_cli_index_success_summary(setup, monkeypatch, capsys):
    settings, _ = setup
    monkeypatch.setattr("docvernia.config.load_settings", lambda: settings)
    assert main(["index"]) == 0
    output = capsys.readouterr()
    body = json.loads(output.out)
    assert body["status"] == "ok" and body["files"] == 2 and body["errors"] == 0
    assert body["skipped"] == 1 and body["chunks"] > 1
    assert output.err == "" and str(settings.root_dir) not in output.out


@pytest.mark.parametrize(
    "code,status",
    [
        ("INDEX_BUSY", 1),
        ("EMBED_TIMEOUT", 1),
        ("INDEX_CANCELLED", 130),
        ("INDEX_ACTIVATION_UNCERTAIN", 1),
    ],
)
def test_cli_index_error_safe_counts(tmp_path, monkeypatch, capsys, code, status):
    monkeypatch.setattr("docvernia.config.load_settings", lambda: Settings(root_dir=tmp_path))

    def fail(_):
        raise IndexingError(code, 2, 4, 1)

    monkeypatch.setattr(indexing, "rebuild", fail)
    assert main(["index"]) == status
    output = capsys.readouterr()
    assert output.out == ""
    assert json.loads(output.err) == {
        "status": "error",
        "code": code,
        "files": 2,
        "chunks": 4,
        "skipped": 1,
        "errors": 1,
    }


@pytest.mark.parametrize("stage", ["model", "write", "verify"])
def test_precommit_interrupt_preserves_old_and_releases_lock(setup, monkeypatch, stage):
    settings, models = setup
    rebuild(settings)
    raw = (settings.index_dir / "ACTIVE").read_bytes()
    spec = expected(settings)

    def interrupt(*args, **kwargs):
        raise KeyboardInterrupt

    if stage == "model":
        monkeypatch.setattr(FakeModel, "get_text_embedding_batch", interrupt)
    elif stage == "write":
        monkeypatch.setattr(IndexStore, "add", interrupt)
    else:
        monkeypatch.setattr(IndexStore, "get_nodes", interrupt)
    with pytest.raises(IndexingError, match="INDEX_CANCELLED"):
        rebuild(settings)
    assert models[-1].closed
    assert len(list((settings.index_dir / "generations").iterdir())) == 1
    monkeypatch.undo()
    assert_old_active(settings, raw, spec)


@pytest.mark.parametrize(
    "raw",
    [
        "\n# Title\nBody\n",
        "\n" * 1000 + "# Title\nBody\n",
        "# Title\nBody\n" + "\r\n" * 600 + "# Second\nOther body\n",
        "# Title\nBody\n" + " \t\n" * 500,
    ],
)
@pytest.mark.parametrize("filename", ["a.md", "b.md"])
def test_whitespace_only_chunks_keep_exact_provenance_and_use_document_context(
    setup, raw, filename
):
    settings, models = setup
    (settings.docs_dir / filename).write_bytes(raw.encode("utf-8"))
    sources = read_corpus(settings).documents
    documents = [chunk_document(source) for source in sources]
    assert any(not chunk.text.strip() for document in documents for chunk in document.chunks)
    inputs = []
    for document in documents:
        for index, chunk in enumerate(document.chunks):
            if chunk.text.strip():
                inputs.append(chunk.text)
            else:
                donor = min(
                    (i for i, candidate in enumerate(document.chunks) if candidate.text.strip()),
                    key=lambda i: (abs(i - index), i),
                )
                inputs.append(document.chunks[donor].text)
    report = rebuild(settings)
    assert report.files == 2
    assert report.chunks == sum(len(document.chunks) for document in documents)
    assert all(text.strip() for text in models[-1].inputs)
    assert models[-1].inputs == inputs  # Deterministic donors, isolated per document.
    assert len(models[-1].inputs) == report.chunks
    with open_active(settings.index_dir, expected(settings)) as store:
        for source, document in zip(sources, documents, strict=True):
            nodes = store.get_nodes([chunk.chunk_id for chunk in document.chunks])
            for node, chunk in zip(nodes, document.chunks, strict=True):
                assert node.text == chunk.text == source.text[chunk.start_offset : chunk.end_offset]


@pytest.mark.parametrize(
    "raw,expected_texts",
    [
        (["left", "\n", "right"], ["left", "left", "right"]),
        (["\n", "\t", "right"], ["right", "right", "right"]),
        (["left", "\n", "\t"], ["left", "left", "left"]),
        ([" left ", "\n", "\t", "\n", "right"], [" left ", " left ", " left ", "right", "right"]),
    ],
)
def test_embedding_representation_nearest_and_ties(raw, expected_texts):
    from types import SimpleNamespace

    document = SimpleNamespace(chunks=tuple(SimpleNamespace(text=text) for text in raw))
    assert indexing._embedding_texts(document) == expected_texts


def test_embedding_representation_rejects_no_donors():
    from docvernia.corpus import SourceDocument

    document = chunk_document(SourceDocument("blank.md", "\n", 1))
    with pytest.raises(StorageError, match="INDEX_EMPTY"):
        indexing._embedding_texts(document)


def test_first_failed_build_has_no_active_or_candidate(setup, monkeypatch):
    settings, _ = setup

    def fail(*args, **kwargs):
        raise StorageError("INDEX_WRITE", "private")

    monkeypatch.setattr(IndexStore, "add", fail)
    with pytest.raises(IndexingError):
        rebuild(settings)
    assert not (settings.index_dir / "ACTIVE").exists()
    assert not list((settings.index_dir / "generations").iterdir())
    with index_lock(settings.index_dir, exclusive=True):
        pass  # Lock released even without a previous generation.


def test_verify_batches_cover_every_chunk_and_no_dimension_probe(setup, monkeypatch):
    settings, models = setup
    batches = []
    original = IndexStore.get_nodes
    monkeypatch.setattr(indexing, "VERIFY_BATCH_SIZE", 2)

    def record(self, ids):
        batches.append(ids)
        return original(self, ids)

    monkeypatch.setattr(IndexStore, "get_nodes", record)
    report = rebuild(settings)
    assert max(map(len, batches)) <= 2
    largest = max(len(chunk_document(d).chunks) for d in read_corpus(settings).documents)
    assert largest > 2  # Otherwise no document would need a second batch.
    assert len({item for batch in batches for item in batch}) == report.chunks
    assert len(models[0].inputs) == report.chunks


def test_unknown_digest_twice_is_recorded_without_inventing_identity(setup, monkeypatch):
    settings, _ = setup
    monkeypatch.setattr(
        indexing, "embedding_identity", lambda _: EmbeddingIdentity("embeddinggemma:latest", None)
    )
    rebuild(settings)
    spec = expected(settings).model_copy(update={"embedding_digest": None})
    with open_active(settings.index_dir, spec) as store:
        assert store.manifest.spec.embedding_digest is None


def test_uuid_collision_does_not_delete_preexisting_generation(setup, monkeypatch):
    settings, _ = setup
    report = rebuild(settings)
    raw = (settings.index_dir / "ACTIVE").read_bytes()
    spec = expected(settings)
    from uuid import UUID

    monkeypatch.setattr(indexing.uuid, "uuid4", lambda: UUID(report.generation[4:]))
    with pytest.raises(IndexingError):
        rebuild(settings)
    assert_old_active(settings, raw, spec)


def test_generations_symlink_does_not_write_outside(setup, tmp_path):
    settings, models = setup
    settings.index_dir.mkdir(parents=True)
    outside = tmp_path / "outside"
    outside.mkdir()
    (settings.index_dir / "generations").symlink_to(outside)
    with pytest.raises(IndexingError, match="INDEX_LAYOUT"):
        rebuild(settings)
    assert not list(outside.iterdir()) and not models


def test_fresh_process_opens_active_with_current_spec(setup):
    settings, _ = setup
    report = rebuild(settings)
    script = """
import socket, sys
from pathlib import Path
from docvernia.config import Settings
from docvernia.corpus import read_corpus
from docvernia.manifest import IndexSpec, corpus_fingerprint
from docvernia.generations import open_active
socket.socket.connect=lambda *a,**k: (_ for _ in ()).throw(AssertionError("network"))
s=Settings(root_dir=Path(sys.argv[1]))
expected=IndexSpec(embedding_model=s.embed_model, embedding_digest="a"*64,
    dimension=3, corpus_fingerprint=corpus_fingerprint(read_corpus(s).documents))
with open_active(s.index_dir,expected) as store:
    print(store.count)
"""
    result = subprocess.run(
        [sys.executable, "-c", script, str(settings.root_dir)],
        cwd="/tmp",
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert int(result.stdout) == report.chunks


def test_cli_index_invalid_config_before_work(monkeypatch, capsys):
    def fail():
        raise ValueError("private detail")

    monkeypatch.setattr("docvernia.config.load_settings", fail)
    assert main(["index"]) == 2
    assert capsys.readouterr().err.startswith("CONFIG_INVALID:")
