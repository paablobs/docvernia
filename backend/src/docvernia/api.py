"""Adaptadores HTTP locales, síncronos en threadpool; sin CORS ni logging de prompts."""

from fastapi import FastAPI, Path, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from docvernia.config import Settings, load_settings
from docvernia.http_contracts import (
    AnswerResponse,
    AskRequest,
    DocumentListResponse,
    DocumentResponse,
    DocumentSummaryResponse,
    ErrorResponse,
    HealthResponse,
    SearchHitResponse,
    SearchRequest,
    SearchResponse,
    StatusResponse,
)
from docvernia.http_errors import error_response


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = load_settings() if settings is None else settings
    app = FastAPI(
        title="Docvernia",
        telemetry={
            "tracing": False,
            "metrics": False,
            "logs": False,
            "operation_spans": False,
            "auto_configure": False,
        },
        description="Asistente documental local: estado, catálogo, búsqueda y preguntas citadas.",
        docs_url=None,
        redoc_url=None,
        responses={code: {"model": ErrorResponse} for code in (404, 409, 422, 500, 503)},
    )
    app.state.settings = settings

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
        # No usar error.errors(): input/loc/ctx pueden contener secretos del cuerpo.
        return error_response("INVALID_INPUT")

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, error: HTTPException) -> JSONResponse:
        code = {400: "INVALID_INPUT", 404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(
            error.status_code, "HTTP_ERROR"
        )
        return error_response(code, headers=error.headers)

    @app.exception_handler(Exception)
    async def unexpected(request: Request, error: Exception) -> JSONResponse:
        return error_response("INTERNAL_ERROR")

    @app.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse()

    @app.get("/status", response_model=StatusResponse)
    def status() -> StatusResponse:
        from docvernia.status import inspect_status

        return inspect_status(settings)

    @app.get("/documents", response_model=DocumentListResponse)
    def documents() -> DocumentListResponse | JSONResponse:
        from docvernia.catalog import CatalogError, DocumentCatalog

        try:
            return DocumentListResponse(
                documents=tuple(
                    DocumentSummaryResponse.model_validate(doc)
                    for doc in DocumentCatalog(settings).list_documents()
                )
            )
        except CatalogError as error:
            return error_response(error.code)

    @app.get("/documents/{document_id}", response_model=DocumentResponse)
    def document(
        document_id: str = Path(pattern=r"^doc_[0-9a-f]{64}$", min_length=68, max_length=68),
    ) -> DocumentResponse | JSONResponse:
        from docvernia.catalog import CatalogError, DocumentCatalog

        try:
            return DocumentResponse.model_validate(
                DocumentCatalog(settings).get_document(document_id)
            )
        except CatalogError as error:
            return error_response(error.code)

    @app.post("/search", response_model=SearchResponse)
    def search(body: SearchRequest) -> SearchResponse | JSONResponse:
        from docvernia.search import SearchError, SearchService

        try:
            return SearchResponse(
                hits=tuple(
                    SearchHitResponse.model_validate(hit)
                    for hit in SearchService(settings).search(body.query, body.top_k)
                )
            )
        except SearchError as error:
            return error_response(error.code)

    @app.post("/ask", response_model=AnswerResponse)
    def ask(body: AskRequest) -> AnswerResponse | JSONResponse:
        from docvernia.answer import AnswerError, AnswerService

        try:
            # El servicio posee SH→AI EX hasta terminar; no adquirir locks en HTTP.
            return AnswerResponse.model_validate(
                AnswerService(settings).ask(body.query, body.top_k)
            )
        except AnswerError as error:
            return error_response(error.code)

    return app
