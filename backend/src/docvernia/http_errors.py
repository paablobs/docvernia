"""Allowlist HTTP: jamás serializar excepciones, inputs, Settings o causas remotas."""

from fastapi.responses import JSONResponse

from docvernia.http_contracts import ErrorResponse

_CODES = {
    **dict.fromkeys(("INDEX_BUSY", "AI_BUSY", "EMBED_BUSY"), 409),
    **dict.fromkeys(("SEARCH_INPUT", "CATALOG_ID", "INVALID_INPUT", "CONTEXT_BUDGET"), 422),
    "CATALOG_NOT_FOUND": 404,
    "ORIGIN_FORBIDDEN": 403,
    **dict.fromkeys(
        (
            "OLLAMA_HTTP_ERROR",
            "OLLAMA_INVALID_RESPONSE",
            "OLLAMA_TIMEOUT",
            "OLLAMA_UNREACHABLE",
            "MODEL_MISSING",
            "MODEL_REMOTE",
            "MODEL_AMBIGUOUS",
            "EMBED_DIMENSION_MISMATCH",
            "EMBED_HTTP_ERROR",
            "EMBED_INVALID_RESPONSE",
            "EMBED_MODEL_MISSING",
            "EMBED_TIMEOUT",
            "EMBED_UNAVAILABLE",
            "INDEX_ACTIVE",
            "INDEX_INCOMPATIBLE",
            "INDEX_INVALID",
            "INDEX_LAYOUT",
            "INDEX_LOCK",
            "INDEX_MISSING",
            "INDEX_PATH",
            "INDEX_QUERY",
            "INDEX_READ",
            "INDEX_RECORD",
            "AI_LOCK",
            "CATALOG_CHANGED",
            "CATALOG_READ",
            "CORPUS_CHANGED",
            "DEPTH_LIMIT",
            "FILE_COUNT_LIMIT",
            "FILE_SIZE_LIMIT",
            "INVALID_CONTENT",
            "INVALID_UTF8",
            "INVALID_PATH",
            "READ_ERROR",
            "SCAN_LIMIT",
            "TOTAL_SIZE_LIMIT",
            "UNSAFE_PATH",
            "SEARCH_CHANGED",
            "SEARCH_MODEL_CHANGED",
            "SEARCH_CANCELLED",
            "LLM_TIMEOUT",
            "LLM_UNAVAILABLE",
            "LLM_INVALID_RESPONSE",
            "LLM_INCOMPLETE",
            "LLM_PROFILE",
            "LLM_MODEL_CHANGED",
            "LLM_BUDGET",
            "ANSWER_CANCELLED",
        ),
        503,
    ),
    # Contratos internos/lifecycle inesperados no son input HTTP ni ausencia demostrada.
    **dict.fromkeys(
        (
            "SEARCH_FAILED",
            "CONTEXT_INPUT",
            "EMBED_CLOSED",
            "EMBED_INPUT_INVALID",
            "INDEX_CLOSED",
            "INDEX_CREATE",
            "INDEX_DUPLICATE",
            "INDEX_INPUT",
            "INDEX_READ_ONLY",
            "INDEX_WRITE",
        ),
        500,
    ),
    "INTERNAL_ERROR": 500,
    "NOT_FOUND": 404,
    "METHOD_NOT_ALLOWED": 405,
    "HTTP_ERROR": 400,
}
_MESSAGES = {
    400: "Solicitud no válida.",
    403: "Origen no permitido.",
    404: "Recurso no encontrado.",
    405: "Método no permitido.",
    409: "Recurso ocupado; reintentar más tarde.",
    422: "Entrada inválida.",
    503: (
        "Dependencia, índice o fuentes no disponibles; revisar configuración y reindexar si cambió."
    ),
    500: "Error interno al procesar la solicitud.",
}


def public_code(code: str) -> str:
    return code if code in _CODES else "INTERNAL_ERROR"


def error_response(code: str, *, headers: dict[str, str] | None = None) -> JSONResponse:
    code = public_code(code)
    status = _CODES[code]
    error = ErrorResponse(code=code, message=_MESSAGES[status])
    return JSONResponse(error.model_dump(), status_code=status, headers=headers)
