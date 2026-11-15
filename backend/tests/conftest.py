"""Basic tests must not contact Ollama or external providers."""

import os
import socket

import pytest

from docvernia.config import Settings


@pytest.fixture(autouse=True)
def clean_config_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    names = set(Settings.model_fields) | {
        "docvernia_root",
        "ollama_api_key",
        "ollama_host",
        "openai_api_key",
        "anthropic_api_key",
        "google_api_key",
        "hf_token",
    }
    for name in os.environ:
        if name.lower() in names:
            monkeypatch.delenv(name)


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    def blocked(*args: object, **kwargs: object) -> None:
        raise AssertionError("Smoke tests do not allow network connections")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)
