"""Entrada de consola mínima; los comandos de RAG se añadirán en sus tareas."""

import argparse
import json
import sys
from collections.abc import Sequence

from docvernia import __version__


def main(argv: Sequence[str] | None = None) -> int:
    """Ejecutar los comandos disponibles del esqueleto de desarrollo."""
    parser = argparse.ArgumentParser(
        prog="docvernia",
        description="Docvernia: asistente local de documentación (en construcción).",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("api", help="Iniciar la API HTTP local en 127.0.0.1:8000")
    commands.add_parser("mcp", help="Servidor MCP stdio; stdout reservado al protocolo")
    commands.add_parser("doctor", help="Comprobar Ollama y modelos sin cargarlos ni descargarlos")
    commands.add_parser(
        "index", help="Rebuild completo; detener API/MCP y lectores antes de indexar"
    )
    search_parser = commands.add_parser("search", help="Buscar fragmentos; sin generar respuesta")
    search_parser.add_argument("query", help="Consulta (entre comillas si contiene espacios)")
    search_parser.add_argument("--top-k", type=int, default=None, help="Entero entre 1 y 20")
    ask_parser = commands.add_parser("ask", help="Respuesta local JSON con fuentes utilizadas")
    ask_parser.add_argument("query", help="Pregunta (entre comillas si contiene espacios)")
    ask_parser.add_argument("--top-k", type=int, default=None, help="Entero entre 1 y 20")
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
            print("CONFIG_INVALID: revisa .env y las variables de configuración.", file=sys.stderr)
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
            print("CONFIG_INVALID: revisa .env y las variables de configuración.", file=sys.stderr)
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
            print("CONFIG_INVALID: revisa .env y las variables de configuración.", file=sys.stderr)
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
            print("CONFIG_INVALID: revisa .env y las variables de configuración.", file=sys.stderr)
            return 2
        try:
            report = check_ollama(settings)
        except DoctorError as error:
            print(f"{error.code}: {error}", file=sys.stderr)
            return 1
        # La versión viene del servidor: escapar controles antes de imprimir.
        print(f"Ollama accesible, versión {json.dumps(report.version, ensure_ascii=True)}")
        print(f"LLM disponible: {report.llm_model}")
        print(f"Embeddings disponible: {report.embed_model}")
        print("OK: solo metadatos; sin carga, generación, embeddings ni descargas.")
        print("No verifica inferencia, capacidades, residencia en memoria ni GPU.")
        return 0

    if args.command == "api":
        import uvicorn

        from docvernia.config import load_settings
        from docvernia.local_runtime import privacy_log_config

        # uvicorn construye la app (y carga la configuración) dentro de su propio
        # arranque: una configuración inválida acabaría en un traceback de pydantic
        # que reimprime los valores rechazados (p. ej. credenciales en OLLAMA_BASE_URL)
        # y en código 1. Validar antes, igual que el resto de subcomandos.
        try:
            load_settings()
        except (ValueError, OSError):
            print("CONFIG_INVALID: revisa .env y las variables de configuración.", file=sys.stderr)
            return 2
        print("Docvernia API: http://127.0.0.1:8000 (loopback; logs privados)", file=sys.stderr)
        uvicorn.run(
            "docvernia.api:create_app",
            factory=True,
            host="127.0.0.1",
            port=8000,
            access_log=False,
            log_config=privacy_log_config(),
        )
    return 0
