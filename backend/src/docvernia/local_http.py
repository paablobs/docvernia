"""Barrera local HTTP; no es autenticación ni sustituye el bind a loopback."""

import logging

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from docvernia.http_errors import error_response

FRONTEND_ORIGINS = ("http://127.0.0.1:5173", "http://127.0.0.1:4173")


class LocalOriginMiddleware:
    """Validar Origin/duplicados antes de CORS, cuerpo o servicios; CLI sin Origin sí."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            origins = [value for key, value in scope["headers"] if key.lower() == b"origin"]
            hosts = [value for key, value in scope["headers"] if key.lower() == b"host"]
            if len(hosts) != 1:
                await error_response("HTTP_ERROR")(scope, receive, send)
                return
            if origins and (
                len(origins) != 1 or origins[0] not in tuple(o.encode() for o in FRONTEND_ORIGINS)
            ):
                await error_response("ORIGIN_FORBIDDEN")(scope, receive, send)
                return
        await self.app(scope, receive, send)


class PrivateExceptionMiddleware:
    """Evitar que ServerErrorMiddleware/Uvicorn reciban excepciones con datos."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = False
        failed_after_start = False

        async def tracked(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, receive, tracked)
        except Exception:
            # Nunca exc_info ni str(error), query, cuerpo o rutas en el log.
            logging.getLogger(__name__).warning("HTTP_REQUEST_FAILED")
            if started:
                failed_after_start = True
            else:
                await error_response("INTERNAL_ERROR")(scope, receive, tracked)
        if failed_after_start:
            # Fuera del except: ni encadenar causa original ni emitir otra respuesta.
            raise RuntimeError("HTTP_RESPONSE_ABORTED") from None
