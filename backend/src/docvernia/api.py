"""Esqueleto ASGI; todavía no expone los endpoints funcionales de Docvernia."""

from fastapi import FastAPI

from docvernia import __version__
from docvernia.config import load_settings


def create_app() -> FastAPI:
    """Crear la aplicación sin cargar modelos, índices ni servicios externos."""
    settings = load_settings()
    app = FastAPI(
        title="Docvernia",
        version=__version__,
        docs_url=None,
        redoc_url=None,
        description="Esqueleto de desarrollo. Los endpoints funcionales están pendientes.",
    )
    app.state.settings = settings
    return app
