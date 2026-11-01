"""Entrada de consola mínima; los comandos de RAG se añadirán en sus tareas."""

import argparse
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
    commands.add_parser("api", help="Iniciar el esqueleto HTTP en 127.0.0.1:8000")
    args = parser.parse_args(argv)

    if args.command == "api":
        import uvicorn

        uvicorn.run("docvernia.api:create_app", factory=True, host="127.0.0.1", port=8000)
    return 0
