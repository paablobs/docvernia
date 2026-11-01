"""Configuración determinista: sin Ollama, credenciales ni directorios de datos."""

import shutil
from pathlib import Path

import pytest
from pydantic import ValidationError

from docvernia.api import create_app
from docvernia.config import Settings, load_settings, project_root


def test_plan_defaults() -> None:
    settings = Settings()
    root = project_root()
    assert settings.root_dir == root
    assert str(settings.ollama_base_url) == "http://127.0.0.1:11434/"
    assert settings.llm_model == "qwen3:4b"
    assert settings.embed_model == "embeddinggemma"
    assert settings.llm_context_size == 4096
    assert settings.llm_max_output_tokens == 512
    assert settings.retrieval_top_k == 4
    assert settings.docs_dir == root / "examples/docs"
    assert settings.index_dir == root / "data/index"
    assert settings.ollama_timeout_seconds == 120
    assert (settings.max_files, settings.max_file_bytes, settings.max_total_bytes) == (
        200,
        1048576,
        20971520,
    )
    assert settings.max_question_chars == 2000
    with pytest.raises(ValidationError):
        settings.retrieval_top_k = 10


def test_source_paths_ignore_cwd(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = project_root()
    before = Settings()
    monkeypatch.chdir(tmp_path)
    assert project_root() == root
    assert Settings() == before


def test_root_dotenv_precedence_and_no_side_effects(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "project"
    root.mkdir()
    (root / ".env").write_text("DOCS_DIR=corpus\nINDEX_DIR=store\nRETRIEVAL_TOP_K=6\n")
    other = tmp_path / "elsewhere"
    other.mkdir()
    (other / ".env").write_text("RETRIEVAL_TOP_K=invalid\n")
    monkeypatch.setenv("DOCVERNIA_ROOT", str(root))
    expected = load_settings()
    monkeypatch.chdir(other)
    assert load_settings() == expected
    assert expected.docs_dir == root / "corpus"
    assert expected.index_dir == root / "store"
    assert expected.retrieval_top_k == 6
    assert not expected.docs_dir.exists()
    assert not expected.index_dir.exists()
    monkeypatch.setenv("RETRIEVAL_TOP_K", "3")
    assert load_settings().retrieval_top_k == 3
    alternate = tmp_path / "alternate"
    alternate.mkdir()
    assert load_settings(alternate).root_dir == alternate
    assert load_settings(alternate).docs_dir == alternate / "examples/docs"


def test_default_loader_uses_source_root_not_cwd(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "source"
    root.mkdir()
    (root / ".env").write_text("RETRIEVAL_TOP_K=7\n")
    monkeypatch.setattr("docvernia.config.project_root", lambda: root)
    monkeypatch.chdir(tmp_path)
    assert load_settings().retrieval_top_k == 7


def test_absolute_external_paths(tmp_path: Path) -> None:
    docs = tmp_path / "external-corpus"
    index = tmp_path / "external-index"
    settings = Settings(docs_dir=docs, index_dir=index)
    assert settings.docs_dir == docs
    assert settings.index_dir == index
    assert not docs.exists() and not index.exists()


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("llm_context_size", 0),
        ("llm_context_size", -1),
        ("llm_context_size", 262145),
        ("llm_max_output_tokens", 0),
        ("llm_max_output_tokens", 4096),
        ("retrieval_top_k", 0),
        ("retrieval_top_k", 21),
        ("retrieval_top_k", "four"),
        ("ollama_timeout_seconds", 0),
        ("ollama_timeout_seconds", 601),
        ("ollama_timeout_seconds", float("nan")),
        ("ollama_timeout_seconds", float("inf")),
        ("max_files", -1),
        ("max_file_bytes", 0),
        ("max_file_bytes", 20971521),
        ("max_total_bytes", 0),
        ("max_question_chars", 0),
        ("docs_dir", ""),
        ("index_dir", "  "),
        ("docs_dir", "bad\x00path"),
        ("llm_model", ""),
        ("embed_model", "model name"),
        ("llm_model", "https://remote/model"),
        ("llm_model", "qwen3:cloud"),
        ("embed_model", "remote-cloud:latest"),
    ],
)
def test_invalid_fields(field: str, value: object) -> None:
    with pytest.raises(ValidationError):
        Settings(**{field: value})


@pytest.mark.parametrize(
    "url",
    [
        "https://ollama.com",
        "http://192.168.1.10:11434",
        "http://0.0.0.0:11434",
        "http://[::]:11434",
        "http://localhost.evil.test:11434",
        "http://user:secret@127.0.0.1:11434",
        "http://127.0.0.1:11434/api",
        "http://127.0.0.1:11434?key=secret",
        "http://127.0.0.1:11434#fragment",
        "http://127.0.0.1:0",
        "ftp://127.0.0.1:11434",
        "not a URL",
    ],
)
def test_only_local_credential_free_endpoints(url: str) -> None:
    with pytest.raises(ValidationError):
        Settings(ollama_base_url=url)


@pytest.mark.parametrize("url", ["http://localhost:11434", "http://127.0.0.1:11434"])
def test_normalize_localhost(url: str) -> None:
    assert str(Settings(ollama_base_url=url).ollama_base_url) == "http://127.0.0.1:11434/"


def test_ipv6_loopback() -> None:
    assert str(Settings(ollama_base_url="http://[::1]:11434").ollama_base_url) == (
        "http://[::1]:11434/"
    )


@pytest.mark.parametrize("index", ["corpus", "corpus/index", "."])
def test_overlapping_directories(tmp_path: Path, index: str) -> None:
    with pytest.raises(ValidationError):
        Settings(root_dir=tmp_path, docs_dir="corpus", index_dir=index)


def test_existing_file_is_not_directory(tmp_path: Path) -> None:
    file = tmp_path / "file.md"
    file.write_text("not a directory")
    with pytest.raises(ValidationError):
        Settings(root_dir=tmp_path, docs_dir=file)


def test_symlink_overlap_is_detected(tmp_path: Path) -> None:
    (tmp_path / "corpus").mkdir()
    (tmp_path / "alias").symlink_to(tmp_path / "corpus", target_is_directory=True)
    with pytest.raises(ValidationError):
        Settings(root_dir=tmp_path, docs_dir="corpus", index_dir="alias/index")


@pytest.mark.parametrize("root", ["relative", "", "./project"])
def test_relative_root_rejected(root: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DOCVERNIA_ROOT", root)
    with pytest.raises(ValueError, match="ruta absoluta"):
        load_settings()


def test_missing_root_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="directorio existente"):
        load_settings(tmp_path / "absent")


def test_env_example_and_no_external_credentials(tmp_path: Path) -> None:
    shutil.copyfile(project_root() / ".env.example", tmp_path / ".env")
    settings = load_settings(tmp_path)
    assert settings.llm_model == "qwen3:4b"
    assert settings.docs_dir == tmp_path / "examples/docs"
    assert not any("key" in name or "token" == name for name in Settings.model_fields)
    assert not any("api_key" in name.lower() for name in settings.model_dump())


def test_invalid_dotenv_fails_api_startup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DOCVERNIA_ROOT", str(tmp_path))
    (tmp_path / ".env").write_text("RETRIEVAL_TOP_K=invalid\n")
    with pytest.raises(ValidationError):
        create_app()


def test_dotenv_unknown_keys_fail_instead_of_silent_typo(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text("RETRIVAL_TOP_K=4\n")
    with pytest.raises(ValidationError):
        load_settings(tmp_path)


def test_api_loads_settings_without_models(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DOCVERNIA_ROOT", str(tmp_path))
    monkeypatch.setenv("RETRIEVAL_TOP_K", "5")
    assert create_app().state.settings.retrieval_top_k == 5
    assert not (tmp_path / "data").exists()
