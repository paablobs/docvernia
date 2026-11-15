"""Doctor usa exclusivamente metadatos falsos; red real bloqueada por conftest."""

import json
from collections.abc import Callable
from pathlib import Path

import httpx
import pytest

from docvernia.cli import main
from docvernia.config import Settings
from docvernia.doctor import DoctorError, DoctorReport, check_ollama


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(root_dir=tmp_path)


@pytest.fixture
def mock_ollama(monkeypatch: pytest.MonkeyPatch):
    real_client = httpx.Client
    requests: list[httpx.Request] = []
    clients: list[httpx.Client] = []
    options: list[dict] = []

    def install(handler: Callable[[httpx.Request], httpx.Response]):
        def record(request: httpx.Request) -> httpx.Response:
            requests.append(request)
            return handler(request)

        def factory(**kwargs):
            options.append(kwargs)
            client = real_client(**kwargs, transport=httpx.MockTransport(record))
            clients.append(client)
            return client

        monkeypatch.setattr("docvernia.doctor.httpx.Client", factory)
        return requests, clients, options

    return install


def metadata(request: httpx.Request) -> httpx.Response:
    if request.url.path == "/api/version":
        return httpx.Response(200, json={"version": "0.40.13", "future": True})
    assert request.url.path == "/api/tags"
    return httpx.Response(
        200,
        json={
            "models": [
                {"name": "qwen3:4b", "model": "qwen3:4b", "details": {}},
                {"name": "embeddinggemma:latest", "size": 621875917},
            ]
        },
    )


def test_success_only_two_gets_no_credentials_or_env_proxies(
    settings: Settings, mock_ollama, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("OLLAMA_API_KEY", "secret-key-must-not-be-sent")
    monkeypatch.setenv("OLLAMA_HOST", "https://untrusted.invalid")
    monkeypatch.setenv("HTTP_PROXY", "http://untrusted.invalid:3128")
    monkeypatch.setenv("HTTPS_PROXY", "http://untrusted.invalid:3128")
    monkeypatch.setenv("ALL_PROXY", "http://untrusted.invalid:3128")
    monkeypatch.setenv("SSL_CERT_FILE", "/nonexistent/cert.pem")
    netrc = tmp_path / "credentials.netrc"
    netrc.write_text("machine 127.0.0.1 login private password secret\n")
    monkeypatch.setenv("NETRC", str(netrc))
    requests, clients, options = mock_ollama(metadata)
    assert check_ollama(settings) == DoctorReport("0.40.13", "qwen3:4b", "embeddinggemma:latest")
    assert [(r.method, r.url.path, r.content) for r in requests] == [
        ("GET", "/api/version", b""),
        ("GET", "/api/tags", b""),
    ]
    assert all(r.url.host == "127.0.0.1" and r.url.port == 11434 for r in requests)
    assert all(
        "authorization" not in r.headers and "proxy-authorization" not in r.headers
        for r in requests
    )
    assert options == [
        {
            "base_url": str(settings.ollama_base_url),
            "timeout": 120.0,
            "trust_env": False,
            "follow_redirects": False,
        }
    ]
    assert clients[0].is_closed
    assert not settings.index_dir.exists()
    assert not settings.docs_dir.exists()


@pytest.mark.parametrize(
    "requested,available",
    [
        ("sample", "sample:latest"),
        ("sample:latest", "sample"),
        ("owner/sample", "owner/sample:latest"),
        ("registry:5000/owner/sample", "registry:5000/owner/sample:latest"),
    ],
)
def test_only_latest_tag_is_equivalent(
    settings: Settings, mock_ollama, requested: str, available: str
) -> None:
    configured = Settings(root_dir=settings.root_dir, llm_model=requested, embed_model=requested)
    mock_ollama(
        lambda r: httpx.Response(
            200,
            json={"version": "dev build"}
            if r.url.path == "/api/version"
            else {"models": [{"name": available}]},
        )
    )
    result = check_ollama(configured)
    assert result.llm_model == result.embed_model == available.removesuffix(":latest") + ":latest"


@pytest.mark.parametrize(
    "names,missing",
    [
        ([], ["qwen3:4b", "embeddinggemma:latest"]),
        (["qwen3:4b"], ["embeddinggemma:latest"]),
        (["embeddinggemma:latest"], ["qwen3:4b"]),
        (["qwen3:8b", "embeddinggemma:v2"], ["qwen3:4b", "embeddinggemma:latest"]),
        (["other/qwen3:4b", "embeddinggemma:latest"], ["qwen3:4b"]),
    ],
)
def test_missing_or_wrong_tag_is_actionable(
    settings: Settings, mock_ollama, names: list[str], missing: list[str]
) -> None:
    requests, clients, _ = mock_ollama(
        lambda r: httpx.Response(
            200,
            json={"version": "test"}
            if r.url.path == "/api/version"
            else {"models": [{"name": name} for name in names]},
        )
    )
    with pytest.raises(DoctorError) as error:
        check_ollama(settings)
    assert error.value.code == "MODEL_MISSING"
    assert all(name in str(error.value) for name in missing)
    assert "ollama list" in str(error.value) and "does not download" in str(error.value)
    assert len(requests) == 2 and clients[0].is_closed


@pytest.mark.parametrize("field", ["remote_host", "remote_model"])
def test_selected_remote_alias_is_rejected(settings: Settings, mock_ollama, field: str) -> None:
    def remote(request):
        response = metadata(request)
        data = response.json()
        if request.url.path == "/api/tags":
            data["models"][0][field] = "private-remote-value"
        return httpx.Response(200, json=data)

    requests, _, _ = mock_ollama(remote)
    with pytest.raises(DoctorError) as error:
        check_ollama(settings)
    assert error.value.code == "MODEL_REMOTE"
    assert "private-remote-value" not in str(error.value)
    assert len(requests) == 2


def test_duplicate_local_entry_cannot_hide_remote_variant(settings: Settings, mock_ollama) -> None:
    def duplicate(request):
        data = metadata(request).json()
        if request.url.path == "/api/tags":
            data["models"].append({"name": "qwen3:4b", "remote_model": "remote-alias"})
        return httpx.Response(200, json=data)

    mock_ollama(duplicate)
    with pytest.raises(DoctorError) as error:
        check_ollama(settings)
    assert error.value.code == "MODEL_REMOTE"


def test_explicit_endpoint_and_timeout_are_used(settings: Settings, mock_ollama) -> None:
    configured = Settings(
        root_dir=settings.root_dir, ollama_base_url="http://[::1]:11999", ollama_timeout_seconds=3.5
    )
    requests, _, options = mock_ollama(metadata)
    check_ollama(configured)
    assert all(r.url.host == "::1" and r.url.port == 11999 for r in requests)
    assert options[0]["timeout"] == 3.5


def test_unrelated_remote_model_does_not_block_local_models(
    settings: Settings, mock_ollama
) -> None:
    def extra(request):
        data = metadata(request).json()
        if request.url.path == "/api/tags":
            data["models"].append({"name": "other", "remote_host": "https://remote.invalid"})
        return httpx.Response(200, json=data)

    mock_ollama(extra)
    assert check_ollama(settings).llm_model == "qwen3:4b"


@pytest.mark.parametrize("path", ["/api/version", "/api/tags"])
@pytest.mark.parametrize(
    "exception,code",
    [
        (httpx.ConnectError, "OLLAMA_UNREACHABLE"),
        (httpx.ReadError, "OLLAMA_UNREACHABLE"),
        (httpx.ConnectTimeout, "OLLAMA_TIMEOUT"),
        (httpx.ReadTimeout, "OLLAMA_TIMEOUT"),
    ],
)
def test_network_errors_are_safe_and_close_client(
    settings: Settings, mock_ollama, path: str, exception: type[httpx.RequestError], code: str
) -> None:
    def failed(request):
        if request.url.path == path:
            raise exception("secret-server-error http://private.invalid/path", request=request)
        return metadata(request)

    _, clients, _ = mock_ollama(failed)
    with pytest.raises(DoctorError) as error:
        check_ollama(settings)
    assert error.value.code == code
    assert "secret" not in str(error.value) and "private" not in str(error.value)
    assert clients[0].is_closed


@pytest.mark.parametrize("path", ["/api/version", "/api/tags"])
@pytest.mark.parametrize("status", [301, 307, 401, 404, 500, 204])
def test_http_errors_and_redirects_are_not_followed(
    settings: Settings, mock_ollama, path: str, status: int
) -> None:
    def failed(request):
        if request.url.path == path:
            return httpx.Response(
                status,
                headers={"location": "https://private.invalid/secret"},
                text="secret-server-body",
            )
        return metadata(request)

    requests, clients, _ = mock_ollama(failed)
    with pytest.raises(DoctorError) as error:
        check_ollama(settings)
    assert error.value.code == "OLLAMA_HTTP_ERROR"
    assert str(status) in str(error.value)
    assert "secret" not in str(error.value) and "private" not in str(error.value)
    assert all(r.url.host == "127.0.0.1" for r in requests)
    assert len(requests) == (1 if path == "/api/version" else 2)
    assert clients[0].is_closed


@pytest.mark.parametrize(
    "path,data",
    [
        ("/api/version", None),
        ("/api/version", []),
        ("/api/version", {}),
        ("/api/version", {"version": 123}),
        ("/api/version", {"version": "  "}),
        ("/api/version", {"version": "x" * 101}),
        ("/api/tags", None),
        ("/api/tags", {}),
        ("/api/tags", {"models": None}),
        ("/api/tags", {"models": {}}),
        ("/api/tags", {"models": [None]}),
        ("/api/tags", {"models": [{"name": 123}]}),
        ("/api/tags", {"models": [{"name": ""}]}),
        ("/api/tags", {"models": [{"name": "qwen3:4b", "remote_host": 123}]}),
    ],
)
def test_invalid_metadata_schema_fails_closed(settings: Settings, mock_ollama, path, data) -> None:
    mock_ollama(
        lambda r: (
            httpx.Response(200, content="null" if data is None else json.dumps(data))
            if r.url.path == path
            else metadata(r)
        )
    )
    with pytest.raises(DoctorError) as error:
        check_ollama(settings)
    assert error.value.code == "OLLAMA_INVALID_RESPONSE"


@pytest.mark.parametrize("path", ["/api/version", "/api/tags"])
def test_invalid_json(settings: Settings, mock_ollama, path: str) -> None:
    mock_ollama(
        lambda r: (
            httpx.Response(200, text="<html>secret</html>") if r.url.path == path else metadata(r)
        )
    )
    with pytest.raises(DoctorError) as error:
        check_ollama(settings)
    assert error.value.code == "OLLAMA_INVALID_RESPONSE"
    assert "secret" not in str(error.value)


def test_cli_success_with_real_checker_and_escaped_version(
    settings: Settings, mock_ollama, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    monkeypatch.setattr("docvernia.config.load_settings", lambda: settings)

    def terminal_version(request):
        return (
            httpx.Response(200, json={"version": "dev\n\x1b[31m"})
            if (request.url.path == "/api/version")
            else metadata(request)
        )

    mock_ollama(terminal_version)
    assert main(["doctor"]) == 0
    captured = capsys.readouterr()
    assert not captured.err
    assert "qwen3:4b" in captured.out and "embeddinggemma:latest" in captured.out
    assert "metadata only" in captured.out and "Does not verify" in captured.out
    assert "dev\\n\\u001b[31m" in captured.out
    assert "\x1b" not in captured.out


@pytest.mark.parametrize("code", ["OLLAMA_UNREACHABLE", "MODEL_MISSING", "OLLAMA_TIMEOUT"])
def test_cli_diagnostic_error_to_stderr(settings: Settings, monkeypatch, capsys, code: str) -> None:
    monkeypatch.setattr("docvernia.config.load_settings", lambda: settings)

    def failed(_):
        raise DoctorError(code, "Safe action.")

    monkeypatch.setattr("docvernia.doctor.check_ollama", failed)
    assert main(["doctor"]) == 1
    captured = capsys.readouterr()
    assert not captured.out and captured.err == f"{code}: Safe action.\n"


@pytest.mark.parametrize("exception", [ValueError, PermissionError, UnicodeDecodeError])
def test_cli_configuration_error_before_http(monkeypatch, capsys, exception) -> None:
    def invalid():
        if exception is UnicodeDecodeError:
            raise exception("utf8", b"\xff", 0, 1, "secret-config")
        raise exception("secret-config /private/path")

    def unexpected(_):
        pytest.fail("Must not contact Ollama if the configuration is invalid")

    monkeypatch.setattr("docvernia.config.load_settings", invalid)
    monkeypatch.setattr("docvernia.doctor.check_ollama", unexpected)
    assert main(["doctor"]) == 2
    captured = capsys.readouterr()
    assert not captured.out and captured.err.startswith("CONFIG_INVALID:")
    assert "secret-config" not in captured.err and "/private" not in captured.err


@pytest.mark.parametrize(
    "scenario,code",
    [
        ("server_absent", "OLLAMA_UNREACHABLE"),
        ("model_absent", "MODEL_MISSING"),
    ],
)
def test_cli_required_failures_with_real_checker(
    settings: Settings, mock_ollama, monkeypatch, capsys, scenario: str, code: str
) -> None:
    monkeypatch.setattr("docvernia.config.load_settings", lambda: settings)

    def failed(request):
        if scenario == "server_absent":
            raise httpx.ConnectError("secret-connection-detail", request=request)
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "qwen3:4b"}]})
        return metadata(request)

    mock_ollama(failed)
    assert main(["doctor"]) == 1
    captured = capsys.readouterr()
    assert not captured.out and captured.err.startswith(code + ":")
    assert "secret-connection-detail" not in captured.err
    if scenario == "model_absent":
        assert "embeddinggemma:latest" in captured.err


def test_cli_invalid_environment_configuration(tmp_path: Path, monkeypatch, capsys) -> None:
    monkeypatch.setenv("DOCVERNIA_ROOT", str(tmp_path))
    monkeypatch.setenv("OLLAMA_BASE_URL", "https://example.invalid/secret")
    assert main(["doctor"]) == 2
    assert "CONFIG_INVALID" in capsys.readouterr().err
