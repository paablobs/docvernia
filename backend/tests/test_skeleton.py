"""Smoke tests without Ollama, models or downloads."""

import importlib
import subprocess
import sys
from pathlib import Path

import pytest
from local_client import TestClient

from docvernia import __version__
from docvernia.api import create_app
from docvernia.cli import main
from docvernia.config import Settings


@pytest.mark.parametrize(
    "module",
    [
        "pydantic_settings",
        "httpx",
        "uvicorn",
        "llama_index.core",
        "llama_index.llms.ollama",
        "llama_index.embeddings.ollama",
        "llama_index.vector_stores.chroma",
        "chromadb",
        "mcp",
    ],
)
def test_dependencies_import(module: str) -> None:
    importlib.import_module(module)


def test_app_has_only_05_1_and_05_2_routes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("docvernia.api.load_settings", lambda: Settings(root_dir=tmp_path))
    with TestClient(create_app()) as client:
        response = client.get("/openapi.json")
        assert response.status_code == 200
        assert response.json()["info"]["title"] == "Docvernia"
        assert set(response.json()["paths"]) == {
            "/health",
            "/status",
            "/documents",
            "/documents/{document_id}",
            "/search",
            "/ask",
        }
        assert client.get("/health").json() == {"status": "ok"}
        assert client.post("/ask", json={"query": ""}).status_code == 422
        assert client.get("/docs").status_code == 404
        assert client.get("/redoc").status_code == 404


def test_cli_module_version() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "docvernia", "--version"],
        capture_output=True,
        text=True,
        check=True,
    )
    assert result.stdout.strip() == f"docvernia {__version__}"


def test_api_command_binds_loopback(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    # `api` validates the configuration before starting: do not depend on the real .env/environment.
    monkeypatch.setattr("docvernia.config.load_settings", lambda: Settings(root_dir=tmp_path))
    calls = []
    monkeypatch.setattr("uvicorn.run", lambda *args, **kwargs: calls.append((args, kwargs)))
    assert main(["api"]) == 0
    from docvernia.local_runtime import privacy_log_config

    assert calls == [
        (
            ("docvernia.api:create_app",),
            {
                "factory": True,
                "host": "127.0.0.1",
                "port": 8000,
                "access_log": False,
                "log_config": privacy_log_config(),
            },
        )
    ]


def test_api_command_rejects_invalid_config_before_serving(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def invalid():
        raise ValueError("secret-config user:secretpw@127.0.0.1")

    def unexpected(*args, **kwargs):
        pytest.fail("uvicorn must not start if the configuration is invalid")

    monkeypatch.setattr("docvernia.config.load_settings", invalid)
    monkeypatch.setattr("uvicorn.run", unexpected)
    assert main(["api"]) == 2
    captured = capsys.readouterr()
    assert not captured.out and captured.err.startswith("CONFIG_INVALID:")
    assert "secret" not in captured.err and "Traceback" not in captured.err
    # No startup banner: the server never started.
    assert "http://127.0.0.1:8000" not in captured.err


def test_api_command_real_invalid_config_exits_2_without_echoing_values(
    tmp_path: Path,
) -> None:
    """Real process: it used to exit with a traceback, code 1 and the rejected value on stderr."""
    import os

    env = {
        **os.environ,
        "DOCVERNIA_ROOT": str(tmp_path),
        "OLLAMA_BASE_URL": "http://user:secretpw@127.0.0.1:11434",
    }
    result = subprocess.run(
        [sys.executable, "-m", "docvernia", "api"],
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )
    assert result.returncode == 2
    assert result.stdout == ""
    assert result.stderr.startswith("CONFIG_INVALID:")
    assert "secretpw" not in result.stderr and "Traceback" not in result.stderr


def test_unknown_command_is_not_implemented() -> None:
    with pytest.raises(SystemExit) as error:
        main(["not-a-command"])
    assert error.value.code == 2
