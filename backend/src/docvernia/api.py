"""Esqueleto ASGI; todavía no expone los endpoints funcionales de Docvernia."""

from fastapi import FastAPI

from docvernia import __version__


def create_app() -> FastAPI:
    """Crear la aplicación sin cargar modelos, índices ni servicios externos."""
    return FastAPI(
        title="Docvernia",
        version=__version__,
        docs_url=None,
        redoc_url=None,
        description="Esqueleto de desarrollo. Los endpoints funcionales están pendientes.",
    )
