"""Minimal console entry point."""

import argparse
import json
import sys
from collections.abc import Sequence

from docvernia import __version__


def main(argv: Sequence[str] | None = None) -> int:
    """Run the available commands."""
    parser = argparse.ArgumentParser(
        prog="docvernia",
        description="Docvernia: local documentation assistant (under construction).",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("api", help="Start the local HTTP API on 127.0.0.1:8000")
    commands.add_parser("mcp", help="MCP stdio server; stdout is reserved for the protocol")
    commands.add_parser(
        "doctor", help="Check Ollama and models without loading or downloading them"
    )
    commands.add_parser("index", help="Full rebuild; stop API/MCP and readers before indexing")
    search_parser = commands.add_parser("search", help="Search fragments; no answer is generated")
    search_parser.add_argument("query", help="Query (quoted if it contains spaces)")
    search_parser.add_argument("--top-k", type=int, default=None, help="Integer between 1 and 20")
    ask_parser = commands.add_parser("ask", help="Local JSON answer with the sources used")
    ask_parser.add_argument("query", help="Question (quoted if it contains spaces)")
    ask_parser.add_argument("--top-k", type=int, default=None, help="Integer between 1 and 20")
    args = parser.parse_args(argv)

    if args.command == "mcp":
        from docvernia.mcp_server import run_stdio

        return run_stdio()

    if args.command == "ask":
        from dataclasses import asdict

        from docvernia.answer import AnswerError, AnswerService
        from docvernia.config import load_settings

        try:
            settings = load_settings()
        except (ValueError, OSError):
            print("CONFIG_INVALID: check .env and the configuration variables.", file=sys.stderr)
            return 2
        try:
            answer = AnswerService(settings).ask(args.query, args.top_k)
        except AnswerError as error:
            print(json.dumps({"status": "error", "code": error.code}), file=sys.stderr)
            return 130 if error.code == "ANSWER_CANCELLED" else 1
        print(json.dumps(asdict(answer), ensure_ascii=True, allow_nan=False))
        return 0

    if args.command == "search":
        from dataclasses import asdict

        from docvernia.config import load_settings
        from docvernia.search import SearchError, SearchService

        try:
            settings = load_settings()
        except (ValueError, OSError):
            print("CONFIG_INVALID: check .env and the configuration variables.", file=sys.stderr)
            return 2
        try:
            hits = SearchService(settings).search(args.query, args.top_k)
        except SearchError as error:
            print(json.dumps({"status": "error", "code": error.code}), file=sys.stderr)
            return 130 if error.code == "SEARCH_CANCELLED" else 1
        print(
            json.dumps({"hits": [asdict(hit) for hit in hits]}, ensure_ascii=True, allow_nan=False)
        )
        return 0

    if args.command == "index":
        from dataclasses import asdict

        from docvernia.config import load_settings
        from docvernia.indexing import IndexingError, rebuild

        try:
            settings = load_settings()
        except (ValueError, OSError):
            print("CONFIG_INVALID: check .env and the configuration variables.", file=sys.stderr)
            return 2
        try:
            report = rebuild(settings)
        except IndexingError as error:
            print(
                json.dumps(
                    {
                        "status": "error",
                        "code": error.code,
                        "files": error.files,
                        "chunks": error.chunks,
                        "skipped": error.skipped,
                        "errors": 1,
                    },
                    ensure_ascii=True,
                ),
                file=sys.stderr,
            )
            return 130 if error.code == "INDEX_CANCELLED" else 1
        print(json.dumps({"status": "ok", **asdict(report)}, ensure_ascii=True))
        return 0

    if args.command == "doctor":
        from docvernia.config import load_settings
        from docvernia.doctor import DoctorError, check_ollama

        try:
            settings = load_settings()
        except (ValueError, OSError):
            print("CONFIG_INVALID: check .env and the configuration variables.", file=sys.stderr)
            return 2
        try:
            report = check_ollama(settings)
        except DoctorError as error:
            print(f"{error.code}: {error}", file=sys.stderr)
            return 1
        # The version comes from the server: escape control characters before printing.
        print(f"Ollama reachable, version {json.dumps(report.version, ensure_ascii=True)}")
        print(f"LLM available: {report.llm_model}")
        print(f"Embeddings available: {report.embed_model}")
        print("OK: metadata only; no loading, generation, embeddings or downloads.")
        print("Does not verify inference, capabilities, memory residency or GPU.")
        return 0

    if args.command == "api":
        import uvicorn

        from docvernia.config import load_settings
        from docvernia.local_runtime import privacy_log_config

        # uvicorn builds the app (and loads the configuration) inside its own
        # startup: an invalid configuration would end in a pydantic traceback
        # that reprints the rejected values (e.g. credentials in OLLAMA_BASE_URL)
        # and exit code 1. Validate first, like the other subcommands.
        try:
            load_settings()
        except (ValueError, OSError):
            print("CONFIG_INVALID: check .env and the configuration variables.", file=sys.stderr)
            return 2
        print("Docvernia API: http://127.0.0.1:8000 (loopback; private logs)", file=sys.stderr)
        uvicorn.run(
            "docvernia.api:create_app",
            factory=True,
            host="127.0.0.1",
            port=8000,
            access_log=False,
            log_config=privacy_log_config(),
        )
    return 0
