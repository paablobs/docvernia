"""07.2 child-only harness: real services/stdio or ASGI, synthetic query provider."""

import json
import logging
import socket
import sys
import time
from pathlib import Path


def no_network(*args, **kwargs):
    raise AssertionError("offline integration must not open network connections")


def main():
    socket.socket.connect = no_network
    socket.socket.connect_ex = no_network
    socket.create_connection = no_network

    from docvernia import mcp_server, search
    from docvernia.config import Settings
    from docvernia.doctor import EmbeddingIdentity

    settings = Settings(root_dir=Path(sys.argv[2]))
    mode = sys.argv[1]
    gate = sys.argv[3] == "gate"

    class Model:
        model_name = "embeddinggemma"

        def get_query_embedding(self, query):
            if gate:
                (settings.root_dir / "entered").write_text("ready")
                deadline = time.monotonic() + 20
                while not (settings.root_dir / "release").exists():
                    if time.monotonic() > deadline:
                        raise TimeoutError("test gate expired")
                    time.sleep(0.01)
            if mode == "mcp":
                print("MCP_TEST_MARKER_072")
                logging.warning("SECRET_072 provider log %s", query)
            return [1.0, 0.0, 0.0]

        def close(self):
            (settings.root_dir / "model_closed").write_text("closed")

    search.create_embed_model = lambda _: Model()
    search.embedding_identity = lambda _: EmbeddingIdentity("embeddinggemma:latest", "a" * 64)

    if mode == "mcp":
        mcp_server.load_settings = lambda: settings
        return mcp_server.run_stdio()

    from fastapi.testclient import TestClient

    from docvernia.api import create_app

    with TestClient(create_app(settings), base_url="http://127.0.0.1:8000") as client:
        response = client.post("/search", json={"query": "HTTP query"})
        print(json.dumps({"status": response.status_code, "body": response.json()}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
