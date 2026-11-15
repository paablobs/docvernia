"""Local HTTP barrier; it is not authentication nor a substitute for the loopback bind."""

import logging

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from docvernia.http_errors import error_response

FRONTEND_ORIGINS = ("http://127.0.0.1:5173", "http://127.0.0.1:4173")


class LocalOriginMiddleware:
    """Validate Origin/duplicates before CORS, body or services; CLI without Origin is allowed."""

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
    """Keep ServerErrorMiddleware/Uvicorn from receiving exceptions that carry data."""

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
            # Never exc_info or str(error), query, body or paths in the log.
            logging.getLogger(__name__).warning("HTTP_REQUEST_FAILED")
            if started:
                failed_after_start = True
            else:
                await error_response("INTERNAL_ERROR")(scope, receive, tracked)
        if failed_after_start:
            # Outside the except: neither chain the original cause nor emit another response.
            raise RuntimeError("HTTP_RESPONSE_ABORTED") from None
