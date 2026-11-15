"""05.3: CORS/Host/Origin before any work, and privacy of the official process."""

import asyncio
import json
import logging
import subprocess
import sys
import traceback

import pytest
from local_client import TestClient

from docvernia.api import create_app
from docvernia.config import Settings
from docvernia.http_errors import error_response
from docvernia.local_http import (
    FRONTEND_ORIGINS,
    LocalOriginMiddleware,
    PrivateExceptionMiddleware,
)
from docvernia.local_runtime import PrivateFormatter, privacy_log_config


@pytest.mark.parametrize("origin", FRONTEND_ORIGINS)
def test_allowed_preflight_and_requests(tmp_path, origin):
    with TestClient(create_app(Settings(root_dir=tmp_path))) as client:
        preflight = client.options(
            "/ask",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type",
            },
        )
        assert preflight.status_code == 200
        assert preflight.headers["access-control-allow-origin"] == origin
        assert preflight.headers["access-control-allow-methods"] == "GET, POST"
        assert "access-control-allow-credentials" not in preflight.headers
        assert "access-control-allow-private-network" not in preflight.headers
        assert "Origin" in preflight.headers["vary"]
        assert client.get("/health", headers={"Origin": origin}).json() == {"status": "ok"}
        assert client.get("/health").status_code == 200
        # No index/Ollama required, and errors remain readable only by allowed origins.
        response = client.post("/ask", json={"query": ""}, headers={"Origin": origin})
        assert response.status_code == 422
        assert response.headers["access-control-allow-origin"] == origin
        assert not (tmp_path / "data").exists()


@pytest.mark.parametrize(
    "origin",
    [
        "https://example.org",
        "null",
        "",
        "http://localhost:5173",
        "http://127.0.0.1:5174",
        "https://127.0.0.1:5173",
        "http://127.0.0.1:5173/",
        "http://127.0.0.1:5173.evil",
    ],
)
@pytest.mark.parametrize("method", ["POST", "OPTIONS"])
def test_forbidden_origins_rejected_before_body_or_services(origin, method):
    called = []
    messages = []

    async def never(*args):
        called.append(True)
        raise AssertionError("Body/service must not run")

    async def send(message):
        messages.append(message)

    scope = {
        "type": "http",
        "method": method,
        "headers": [(b"host", b"127.0.0.1:8000"), (b"origin", origin.encode())],
    }
    asyncio.run(LocalOriginMiddleware(never)(scope, never, send))
    assert not called
    assert messages[0]["status"] == 403
    assert json.loads(messages[1]["body"])["code"] == "ORIGIN_FORBIDDEN"
    assert b"access-control-allow-origin" not in dict(messages[0]["headers"])


@pytest.mark.parametrize(
    "headers,status",
    [
        (
            [
                (b"host", b"127.0.0.1"),
                (b"origin", b"http://127.0.0.1:5173"),
                (b"origin", b"http://127.0.0.1:5173"),
            ],
            403,
        ),
        ([(b"host", b"127.0.0.1"), (b"host", b"evil")], 400),
        ([], 400),
    ],
)
def test_duplicate_or_missing_headers_no_work(headers, status):
    messages = []

    async def blocked(*args):
        raise AssertionError("No body read or inner call")

    async def send(message):
        messages.append(message)

    asyncio.run(LocalOriginMiddleware(blocked)({"type": "http", "headers": headers}, blocked, send))
    assert messages[0]["status"] == status


@pytest.mark.parametrize("host", ["evil.example:8000", "localhost:8000", "127.0.0.1.evil", "[::1]"])
def test_host_denied_even_with_allowed_origin(tmp_path, host):
    with TestClient(create_app(Settings(root_dir=tmp_path))) as client:
        response = client.get("/health", headers={"Host": host, "Origin": FRONTEND_ORIGINS[0]})
    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers
    assert host not in response.text


@pytest.mark.parametrize("port", [8000, 8001])
def test_host_allows_numeric_loopback_on_other_ports(tmp_path, port):
    with TestClient(
        create_app(Settings(root_dir=tmp_path)), base_url=f"http://127.0.0.1:{port}"
    ) as client:
        assert client.get("/health").status_code == 200


@pytest.mark.parametrize(
    "headers",
    [
        {"Access-Control-Request-Method": "DELETE"},
        {
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Authorization",
        },
        {"Access-Control-Request-Method": "POST", "Access-Control-Request-Private-Network": "true"},
    ],
)
def test_preflight_restricts_methods_headers_and_private_network(tmp_path, headers):
    with TestClient(create_app(Settings(root_dir=tmp_path))) as client:
        response = client.options("/ask", headers={"Origin": FRONTEND_ORIGINS[0], **headers})
    assert response.status_code == 400
    assert "access-control-allow-private-network" not in response.headers


@pytest.mark.parametrize(
    "code,status",
    [("NOT_FOUND", 404), ("INVALID_INPUT", 422), ("AI_BUSY", 409), ("MODEL_MISSING", 503)],
)
def test_cors_on_controlled_error_responses(tmp_path, code, status):
    app = create_app(Settings(root_dir=tmp_path))

    @app.get("/controlled")
    def controlled():
        return error_response(code)

    with TestClient(app) as client:
        response = client.get("/controlled", headers={"Origin": FRONTEND_ORIGINS[0]})
    assert response.status_code == status
    assert response.headers["access-control-allow-origin"] == FRONTEND_ORIGINS[0]


def test_unexpected_500_does_not_escape_with_secret_or_lose_cors(tmp_path, caplog):
    app = create_app(Settings(root_dir=tmp_path))

    @app.get("/failure")
    def failure():
        raise RuntimeError("SECRET_053 /private document query body")

    with TestClient(app) as client:  # raise_server_exceptions=True intentionally.
        response = client.get("/failure", headers={"Origin": FRONTEND_ORIGINS[0]})
    assert response.status_code == 500
    assert response.json()["code"] == "INTERNAL_ERROR"
    assert response.headers["access-control-allow-origin"] == FRONTEND_ORIGINS[0]
    assert "SECRET_053" not in response.text + caplog.text
    assert "HTTP_REQUEST_FAILED" in caplog.text


@pytest.mark.parametrize("started", [False, True])
def test_sanitizer_response_start_once_and_no_original_exception_chain(started):
    messages = []

    async def inner(scope, receive, send):
        if started:
            await send({"type": "http.response.start", "status": 200, "headers": []})
        raise RuntimeError("SECRET_053")

    async def receive():
        raise AssertionError("No reads")

    async def send(message):
        messages.append(message)

    action = PrivateExceptionMiddleware(inner)({"type": "http"}, receive, send)
    if started:
        with pytest.raises(RuntimeError, match="^HTTP_RESPONSE_ABORTED$") as error:
            asyncio.run(action)
        assert error.value.__context__ is None
        assert "SECRET_053" not in "".join(traceback.format_exception(error.value))
        assert messages == [{"type": "http.response.start", "status": 200, "headers": []}]
    else:
        asyncio.run(action)
        assert messages[0]["status"] == 500
        assert len([m for m in messages if m["type"] == "http.response.start"]) == 1
        assert json.loads(messages[1]["body"])["code"] == "INTERNAL_ERROR"


@pytest.mark.parametrize("kind", ["lifespan", "websocket"])
def test_non_http_sanitizer_passthrough(kind):
    calls = []

    async def inner(scope, receive, send):
        calls.append(scope["type"])
        raise ValueError("Not an HTTP exception")

    with pytest.raises(ValueError, match="Not an HTTP exception"):
        asyncio.run(PrivateExceptionMiddleware(inner)({"type": kind}, None, None))
    assert calls == [kind]


def test_sanitizer_does_not_swallow_cancellation():
    async def inner(*args):
        raise asyncio.CancelledError()

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(PrivateExceptionMiddleware(inner)({"type": "http"}, None, None))


def test_formatter_never_evaluates_raw_message_arguments_or_trace():
    class Explodes:
        def __str__(self):
            raise AssertionError("Message evaluated")

    record = logging.LogRecord("SECRET_053", logging.ERROR, "SECRET_053", 1, Explodes(), (), None)
    record.exc_text = "SECRET_053"
    record.stack_info = "SECRET_053"
    assert (
        PrivateFormatter().format(record)
        == "ERROR: API_RUNTIME_EVENT (detalle omitido por privacidad)"
    )


def test_real_uvicorn_logging_config_in_fresh_process():
    script = r"""
import logging,sys,uvicorn
from docvernia.local_runtime import privacy_log_config
old=logging.getLogger("old_sdk")
old.addHandler(logging.StreamHandler(sys.stderr))
uvicorn.Config("docvernia.api:create_app",factory=True,host="127.0.0.1",port=8000,
    access_log=False,log_config=privacy_log_config(),use_colors=False)
old.error("SECRET_053 old logger")
for name in ("uvicorn.error","uvicorn.access","httpx","httpcore","chromadb","llama_index"):
    try: raise ValueError("SECRET_053 /private docs question")
    except ValueError:
        logging.getLogger(name).error("SECRET_053 %s", "SECRET_053", exc_info=True,stack_info=True)
print("PASS process-local config")
"""
    result = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, timeout=30
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout == "PASS process-local config\n"
    assert "SECRET_053" not in result.stderr
    assert result.stderr and all("API_RUNTIME_EVENT" in line for line in result.stderr.splitlines())
    assert privacy_log_config()["disable_existing_loggers"] is True
