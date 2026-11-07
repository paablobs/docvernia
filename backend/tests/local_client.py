"""Cliente de pruebas con el mismo hostname loopback que el arranque soportado."""

from fastapi.testclient import TestClient as StarletteTestClient


class TestClient(StarletteTestClient):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("base_url", "http://127.0.0.1:8000")
        super().__init__(*args, **kwargs)
