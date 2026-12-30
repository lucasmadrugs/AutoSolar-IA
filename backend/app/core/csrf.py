"""Escritas do navegador precisam vir de uma origem do frontend configurado."""
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.auth import ACCESS_COOKIE_NAME, REFRESH_COOKIE_NAME


class CookieOriginGuard:
    def __init__(self, app: ASGIApp, origins: list[str]):
        self.app = app
        self.origins = frozenset(origins)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["method"] not in {"GET", "HEAD", "OPTIONS"}:
            request = Request(scope)
            origins = request.headers.getlist("origin")
            session = ACCESS_COOKIE_NAME in request.cookies or REFRESH_COOKIE_NAME in request.cookies
            # O login também pode definir cookies. Recuse origens externas antes
            # de ler o corpo. Clientes sem cookies (Bearer) não dependem de Origin.
            if (session or origins) and (len(origins) != 1 or origins[0] not in self.origins):
                response = JSONResponse(
                    {"detail": "Proteção CSRF. Origem ausente ou não autorizada."},
                    status_code=403,
                    headers={"Cache-Control": "no-store", "Vary": "Origin, Cookie"},
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
