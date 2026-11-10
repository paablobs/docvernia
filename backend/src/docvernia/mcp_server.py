"""MCP SDK v2 stdio adapter; no HTTP server, model inference or index at startup."""

import asyncio
import contextlib
import json
import logging.config
import sys
from typing import Any

import anyio
from mcp.server import Server, ServerRequestContext
from mcp.server.stdio import stdio_server
from mcp.types import (
    CallToolRequestParams,
    CallToolResult,
    ListToolsResult,
    PaginatedRequestParams,
    TextContent,
    Tool,
    ToolAnnotations,
)
from pydantic import Field, ValidationError

from docvernia import __version__
from docvernia.config import Settings, load_settings
from docvernia.http_contracts import (
    DocumentListResponse,
    DocumentResponse,
    HTTPModel,
    SearchResponse,
)
from docvernia.http_errors import public_code
from docvernia.local_runtime import privacy_log_config


class NoArguments(HTTPModel):
    """Reject any additional arguments, including arbitrary paths."""


class SearchArguments(HTTPModel):
    query: str = Field(min_length=1)
    top_k: int | None = Field(default=None, ge=1, le=20)


class DocumentArguments(HTTPModel):
    document_id: str = Field(pattern=r"^doc_[0-9a-f]{64}$", min_length=68, max_length=68)


def _result(data: dict[str, Any], *, error: bool = False) -> CallToolResult:
    return CallToolResult(
        content=[
            TextContent(type="text", text=json.dumps(data, ensure_ascii=True, allow_nan=False))
        ],
        structured_content=data,
        is_error=error,
    )


def _failure(code: str) -> CallToolResult:
    return _result(
        {
            "code": code,
            "message": (
                "Revisa el código: argumentos, corpus/índice y Ollama local. "
                "Sin reparación automática."
            ),
            "details": {},
        },
        error=True,
    )


def create_server(settings: Settings | None = None) -> Server:
    """Advertise only read tools; lazy services retain their existing locks/lifecycle."""
    config = settings if settings is not None else load_settings()
    query_field = Field(min_length=1, max_length=config.max_question_chars)

    class ConfiguredSearch(SearchArguments):
        query: str = query_field

    definitions = {
        "search_docs": (
            ConfiguredSearch,
            SearchResponse,
            "Buscar fragmentos originales, sin responder.",
        ),
        "list_documents": (
            NoArguments,
            DocumentListResponse,
            "Listar documentos del corpus activo.",
        ),
        "get_document": (
            DocumentArguments,
            DocumentResponse,
            "Leer texto original por ID conocido.",
        ),
    }

    async def list_tools(
        ctx: ServerRequestContext, params: PaginatedRequestParams | None
    ) -> ListToolsResult:
        return ListToolsResult(
            tools=[
                Tool(
                    name=name,
                    description=description,
                    input_schema=input_model.model_json_schema(),
                    output_schema=output_model.model_json_schema(),
                    annotations=ToolAnnotations(read_only_hint=True, open_world_hint=False),
                )
                for name, (input_model, output_model, description) in definitions.items()
            ]
        )

    def execute(name: str, arguments: HTTPModel) -> HTTPModel:
        if name == "search_docs":
            from docvernia.search import SearchService

            assert isinstance(arguments, SearchArguments)
            hits = SearchService(config).search(arguments.query, arguments.top_k)
            return SearchResponse.model_validate({"hits": hits})
        from docvernia.catalog import DocumentCatalog

        catalog = DocumentCatalog(config)
        if name == "list_documents":
            return DocumentListResponse.model_validate({"documents": catalog.list_documents()})
        assert isinstance(arguments, DocumentArguments)
        return DocumentResponse.model_validate(catalog.get_document(arguments.document_id))

    async def call_tool(ctx: ServerRequestContext, params: CallToolRequestParams) -> CallToolResult:
        if params.name not in definitions:
            return _failure("TOOL_NOT_FOUND")
        input_model = definitions[params.name][0]
        try:
            arguments = input_model.model_validate(
                {} if params.arguments is None else params.arguments
            )
        except ValidationError:
            return _failure("INVALID_INPUT")
        try:
            # Do not abandon the thread on cancellation: core cleanup must finish under its locks.
            result = await anyio.to_thread.run_sync(
                execute, params.name, arguments, abandon_on_cancel=False
            )
            return _result(result.model_dump(mode="json"))
        except Exception as error:
            from docvernia.catalog import CatalogError
            from docvernia.search import SearchError

            code = (
                public_code(error.code)
                if isinstance(error, (CatalogError, SearchError))
                else "INTERNAL_ERROR"
            )
            return _failure(code)

    # Low-level public handlers avoid SDK decorator validation errors echoing user input.
    server = Server(
        "Docvernia", version=__version__, on_list_tools=list_tools, on_call_tool=call_tool
    )
    # Public middleware list: opt out of the SDK's default OpenTelemetry spans.
    server.middleware.clear()
    return server


def run_stdio() -> int:
    """stdout is exclusively SDK JSON-RPC; diagnostics use fixed stderr events."""
    logging.config.dictConfig(privacy_log_config())
    try:
        server = create_server()
    except (ValueError, OSError):
        print("CONFIG_INVALID", file=sys.stderr)
        return 2

    async def serve() -> None:
        # Third-party print() goes to stderr; the transport keeps the original stdout handle.
        async with stdio_server() as (read_stream, write_stream):
            with contextlib.redirect_stdout(sys.stderr):
                await server.run(read_stream, write_stream, server.create_initialization_options())

    try:
        asyncio.run(serve())
    except KeyboardInterrupt:
        return 130
    except Exception:
        print("MCP_FAILED", file=sys.stderr)
        return 1
    return 0
