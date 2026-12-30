"""Limite de transporte antes da gravação temporária pelo parser multipart."""
from fastapi import HTTPException
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

# A maior operação admite dois PDFs de 20 MiB e campos de formulário.
MAX_MULTIPART_BYTES = 41 * 1024 * 1024
_DETAIL = "O formulário de upload excede o limite de 41 MiB."
_HEADERS = {"X-Upload-Error": "multipart_too_large"}


class MultipartLimit:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = Headers(scope=scope)
        if not headers.get("content-type", "").strip().lower().startswith("multipart/"):
            return await self.app(scope, receive, send)
        length = headers.get("content-length")
        if length and (not length.isdecimal() or len(length) > 12 or int(length) > MAX_MULTIPART_BYTES):
            return await JSONResponse({"detail": _DETAIL}, 413, headers=_HEADERS)(scope, receive, send)
        total = 0

        async def bounded_receive() -> Message:
            nonlocal total
            message = await receive()
            total += len(message.get("body", b""))
            if total > MAX_MULTIPART_BYTES:
                # Starlette fecha os temporários no erro de leitura. FastAPI
                # preserva o HTTPException levantado durante o parse.
                raise HTTPException(413, _DETAIL, headers=_HEADERS)
            return message

        await self.app(scope, bounded_receive, send)
