"""07.1 contracts through the official SDK, model-free in-memory JSON-RPC."""

import asyncio
import json
import threading

import pytest
from jsonschema import Draft202012Validator
from mcp import Client

from docvernia.catalog import CatalogError, DocumentContent, DocumentSummary
from docvernia.cli import main
from docvernia.config import Settings
from docvernia.mcp_server import create_server
from docvernia.search import SearchHit

ID = "doc_" + "a" * 64
CHUNK = "chk_" + "b" * 64
HIT = SearchHit(CHUNK, ID, "a.md", "Título", 1, 2, "# Título\nTexto", 0.8)


@pytest.fixture
def services(monkeypatch, tmp_path):
    calls = []
    owner = threading.get_ident()

    def search(self, query, top_k):
        assert threading.get_ident() != owner
        calls.append((query, top_k))
        return (HIT,)

    monkeypatch.setattr("docvernia.search.SearchService.search", search)
    monkeypatch.setattr(
        "docvernia.catalog.DocumentCatalog.list_documents",
        lambda self: (DocumentSummary(ID, "a.md", "Título"),),
    )
    monkeypatch.setattr(
        "docvernia.catalog.DocumentCatalog.get_document",
        lambda self, document_id: DocumentContent(document_id, "a.md", "Título", HIT.text),
    )
    return create_server(Settings(root_dir=tmp_path)), calls


def test_sdk_lists_only_three_schemas_and_checks_outputs(services, capsys):
    server, calls = services

    async def scenario():
        # legacy explicitly uses the SDK memory transport/JSON-RPC, not direct dispatch.
        async with Client(server, mode="legacy") as client:
            tools = (await client.list_tools()).tools
            assert {tool.name for tool in tools} == {
                "search_docs",
                "list_documents",
                "get_document",
            }
            for tool in tools:
                assert tool.input_schema["additionalProperties"] is False
                assert tool.annotations.read_only_hint is True
                assert tool.annotations.open_world_hint is False
                Draft202012Validator.check_schema(tool.input_schema)
                Draft202012Validator.check_schema(tool.output_schema)
                args = {
                    "search_docs": {"query": "  consulta 🦉  ", "top_k": 2},
                    "list_documents": {},
                    "get_document": {"document_id": ID},
                }[tool.name]
                result = await client.call_tool(tool.name, args)
                assert not result.is_error
                Draft202012Validator(tool.output_schema).validate(result.structured_content)
                assert json.loads(result.content[0].text) == result.structured_content
                if tool.name == "search_docs":
                    assert result.structured_content["hits"][0]["text"] == HIT.text
                if tool.name == "get_document":
                    assert result.structured_content["text"] == HIT.text
            assert calls == [("  consulta 🦉  ", 2)]
        assert server.middleware == []

    asyncio.run(scenario())
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize(
    "name,args",
    [
        ("search_docs", {}),
        ("search_docs", {"query": ""}),
        ("search_docs", {"query": 123}),
        ("search_docs", {"query": "secret", "top_k": True}),
        ("search_docs", {"query": "secret", "top_k": "2"}),
        ("search_docs", {"query": "secret", "top_k": 0}),
        ("search_docs", {"query": "secret", "top_k": 21}),
        ("search_docs", {"query": "secret", "path": "/secret"}),
        ("search_docs", {"query": "x" * 2001}),
        ("list_documents", {"query": "secret"}),
        ("get_document", {"document_id": "../../secret"}),
        ("get_document", {"document_id": ID, "path": "/secret"}),
    ],
)
def test_strict_invalid_arguments_are_private_before_service(services, name, args):
    server, calls = services

    async def scenario():
        async with Client(server, mode="legacy") as client:
            result = await client.call_tool(name, args)
            assert result.is_error
            assert result.structured_content["code"] == "INVALID_INPUT"
            assert "secret" not in result.model_dump_json()
            assert result.structured_content["details"] == {}
            assert not calls

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "code,expected", [("INDEX_BUSY", "INDEX_BUSY"), ("SECRET", "INTERNAL_ERROR")]
)
def test_tool_errors_are_fixed_not_exception_messages(services, monkeypatch, code, expected):
    server, _ = services

    def fail(self):
        raise CatalogError(code, "SECRET_PATH_AND_CONTENT")

    monkeypatch.setattr("docvernia.catalog.DocumentCatalog.list_documents", fail)

    async def scenario():
        async with Client(server, mode="legacy") as client:
            result = await client.call_tool("list_documents", {})
            assert result.is_error
            assert result.structured_content["code"] == expected
            assert "SECRET" not in result.model_dump_json()

    asyncio.run(scenario())


def test_invalid_output_is_not_silently_coerced(services, monkeypatch):
    server, _ = services
    monkeypatch.setattr(
        "docvernia.catalog.DocumentCatalog.list_documents", lambda self: (object(),)
    )

    async def scenario():
        async with Client(server, mode="legacy") as client:
            result = await client.call_tool("list_documents", {})
            assert result.is_error
            assert result.structured_content["code"] == "INTERNAL_ERROR"

    asyncio.run(scenario())


def test_unknown_tool_does_not_echo_name(services):
    server, _ = services

    async def scenario():
        async with Client(server, mode="legacy") as client:
            result = await client.call_tool("SECRET_UNKNOWN", {})
            assert result.is_error
            assert result.structured_content["code"] == "TOOL_NOT_FOUND"
            assert "SECRET" not in result.model_dump_json()

    asyncio.run(scenario())


def test_configured_query_limit_is_advertised_and_enforced(tmp_path):
    server = create_server(Settings(root_dir=tmp_path, max_question_chars=3))

    async def scenario():
        async with Client(server, mode="legacy") as client:
            tools = (await client.list_tools()).tools
            search = next(tool for tool in tools if tool.name == "search_docs")
            assert search.input_schema["properties"]["query"]["maxLength"] == 3
            result = await client.call_tool("search_docs", {"query": "four"})
            assert result.is_error
            assert result.structured_content["code"] == "INVALID_INPUT"

    asyncio.run(scenario())


def test_cli_dispatches_stdio_only(monkeypatch):
    calls = []
    monkeypatch.setattr("docvernia.mcp_server.run_stdio", lambda: calls.append(1) or 0)
    assert main(["mcp"]) == 0
    assert calls == [1]
