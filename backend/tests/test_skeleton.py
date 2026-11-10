"""Smoke tests sin Ollama, modelos ni descargas."""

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


def test_api_command_binds_loopback(monkeypatch: pytest.MonkeyPatch) -> None:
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


def test_unknown_command_is_not_implemented() -> None:
    with pytest.raises(SystemExit) as error:
        main(["not-a-command"])
    assert error.value.code == 2
