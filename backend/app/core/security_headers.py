"""Cabeçalhos da API e coleta mínima das violações CSP do app e da API."""

import json
import logging
import re

from fastapi import Request, Response
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger(__name__)


def _merge_vary_header(existing: str | None, required: tuple[str, ...]) -> str:
    tokens = [token.strip() for token in (existing or "").split(",") if token.strip()]
    seen = {token.lower() for token in tokens}
    for name in required:
        if name.lower() not in seen:
            tokens.append(name)
            seen.add(name.lower())
    return ", ".join(tokens)


class SecurityHeaders:
    def __init__(self, app: ASGIApp, production: bool):
        self.app = app
        # APIs não executam scripts. Em desenvolvimento, Swagger e ReDoc usam CDN.
        policy = "default-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"
        if not production:
            policy += (
                "; script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net"
                "; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com"
                "; font-src 'self' https://fonts.gstatic.com"
                "; img-src 'self' data: https://fastapi.tiangolo.com"
                "; connect-src 'self'; worker-src blob:"
            )
        self.headers = {
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "strict-origin-when-cross-origin",
            "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
            # Após revisar os relatórios, trocar a chave por Content-Security-Policy.
            "Content-Security-Policy-Report-Only": policy
            + "; report-uri /api/csp-report",
        }
        if production:
            self.headers["Strict-Transport-Security"] = "max-age=31536000"

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        path = scope.get("path") or ""
        private_api = any(path == prefix or path.startswith(prefix + "/")
                          for prefix in ("/api/admin", "/api/v1/bom"))

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.update(self.headers)
                if private_api:
                    headers["Cache-Control"] = "private, no-store"
                    headers["Pragma"] = "no-cache"
                    headers["Vary"] = _merge_vary_header(
                        headers.get("vary"), ("Cookie", "Authorization")
                    )
            await send(message)

        await self.app(scope, receive, send_with_headers)


async def receive_csp_report(request: Request) -> Response:
    # Nunca registrar o corpo, URI do documento, referer, amostras ou URLs assinadas.
    if (
        request.headers.get("content-type", "").split(";")[0]
        != "application/csp-report"
    ):
        return Response(status_code=415)
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > 16384:
            return Response(status_code=413)
        body.extend(chunk)
    try:
        report = json.loads(body)["csp-report"]
        directive = report["effective-directive"]
        blocked = report["blocked-uri"]
    except (ValueError, KeyError, TypeError, RecursionError):
        return Response(status_code=400)
    if not isinstance(directive, str) or not re.fullmatch(r"[a-z-]{1,48}", directive):
        return Response(status_code=400)
    kind = (
        blocked if blocked in ("inline", "eval", "blob", "data", "wasm-eval") else "url"
    )
    logger.warning("CSP report-only directive=%s resource=%s", directive, kind)
    return Response(status_code=204)
