"""Política de logging del proceso API oficial; no toca configuración persistente."""

import logging
from typing import Any


class PrivateFormatter(logging.Formatter):
    """No evaluar mensajes/args ni formatear excepción, stack, nombre o contenido."""

    def __init__(self, *, use_colors: bool | None = None) -> None:
        super().__init__()

    def format(self, record: logging.LogRecord) -> str:
        level = {
            logging.DEBUG: "DEBUG",
            logging.INFO: "INFO",
            logging.WARNING: "WARNING",
            logging.ERROR: "ERROR",
            logging.CRITICAL: "CRITICAL",
        }.get(record.levelno, "LOG")
        return f"{level}: API_RUNTIME_EVENT (detalle omitido por privacidad)"


class DiscardAccess(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        # Uvicorn elimina handlers con access_log=False; evitar también lastResort.
        return False


def privacy_log_config() -> dict[str, Any]:
    """Root/SDKs posteriores usan salida fija; descartar handlers previos del proceso."""
    return {
        "version": 1,
        "disable_existing_loggers": True,
        "formatters": {
            "default": {"()": "docvernia.local_runtime.PrivateFormatter"},
            "access": {"()": "docvernia.local_runtime.PrivateFormatter"},
        },
        "filters": {"discard_access": {"()": "docvernia.local_runtime.DiscardAccess"}},
        "handlers": {
            "private": {
                "class": "logging.StreamHandler",
                "stream": "ext://sys.stderr",
                "formatter": "default",
            }
        },
        "root": {"level": "WARNING", "handlers": ["private"]},
        "loggers": {
            "uvicorn": {"level": "WARNING", "handlers": ["private"], "propagate": False},
            "uvicorn.error": {"level": "WARNING", "handlers": ["private"], "propagate": False},
            "uvicorn.access": {"handlers": [], "filters": ["discard_access"], "propagate": False},
        },
    }
