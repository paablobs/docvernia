"""HTTP allowlist: never serialize exceptions, inputs, Settings or remote causes."""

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
    # Unexpected internal contracts/lifecycle are neither HTTP input nor proven absence.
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
    400: "Invalid request.",
    403: "Origin not allowed.",
    404: "Resource not found.",
    405: "Method not allowed.",
    409: "Resource busy; retry later.",
    422: "Invalid input.",
    503: (
        "Dependency, index or sources unavailable; "
        "check the configuration and reindex if it changed."
    ),
    500: "Internal error while processing the request.",
}


def public_code(code: str) -> str:
    return code if code in _CODES else "INTERNAL_ERROR"


def error_response(code: str, *, headers: dict[str, str] | None = None) -> JSONResponse:
    code = public_code(code)
    status = _CODES[code]
    error = ErrorResponse(code=code, message=_MESSAGES[status])
    return JSONResponse(error.model_dump(), status_code=status, headers=headers)
