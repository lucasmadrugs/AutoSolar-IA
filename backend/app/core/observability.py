"""Eventos com campos definidos pelo servidor. Sem URL bruta, headers ou corpo."""
from collections import Counter
from contextvars import ContextVar
import json
import logging
from threading import Lock
from time import monotonic
from uuid import uuid4

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

_log = logging.getLogger("autosolar.operations")
_log.setLevel(logging.INFO)
_correlation = ContextVar("correlation", default=None)
_counts = Counter()
_lock = Lock()


def _count(*labels: str) -> int:
    with _lock:
        _counts[labels] += 1
        return _counts[labels]


def _emit(event: str, **fields) -> None:
    _log.info(json.dumps({"event": event, "correlation_id": _correlation.get(), **fields}))


def internal_failure(exc: Exception) -> None:
    # Nunca serializar mensagem, argumentos, corpo da requisição ou traceback.
    cause = exc.__cause__ or exc
    _emit("internal_error", exception_type=type(cause).__name__)


def alert(reason: str) -> None:
    """Ponto de integração do monitor. Aceita apenas códigos internos constantes."""
    _emit("operations_alert", reason=reason)


def generation(kind: str, state: str) -> None:
    _emit("generation", kind=kind, state=state, total=_count("generation", kind, state))


class SafeRequestLog(logging.Filter):
    """Remove texto livre e tracebacks antes dos handlers, inclusive no access log."""
    def filter(self, record: logging.LogRecord) -> bool:
        if record.name == "uvicorn.access":
            return False  # O evento http abaixo já cobre a requisição.
        if _correlation.get() or record.exc_info:
            record.msg = json.dumps({"event": "diagnostic", "correlation_id": _correlation.get(),
                                     "level": record.levelname, "component": record.name})
            record.args = ()
            record.exc_info = record.exc_text = record.stack_info = None
        return True


def configure_production_logs() -> None:
    if not _log.handlers:
        _log.addHandler(logging.StreamHandler())
        _log.propagate = False
    # Inclui clientes HTTP (URLs assinadas) e o tratamento de exceção externo do Uvicorn.
    safe = SafeRequestLog()
    for name in ("uvicorn.access", "uvicorn.error", "httpx", "httpx2", "autosolar.quotas",
                 "autosolar.storage", "autosolar.security", "app.api.v1.proposals",
                 "app.api.v1.homologation", "app.services.invoice_extractor"):
        logging.getLogger(name).addFilter(safe)


class RequestTelemetry:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        correlation = str(uuid4())
        token = _correlation.set(correlation)
        started = monotonic()
        status = 500

        async def send_traced(message: Message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)["X-Correlation-ID"] = correlation
            await send(message)

        try:
            await self.app(scope, receive, send_traced)
        finally:
            try:
                route = getattr(scope.get("route"), "path", "unmatched")
                errors = _count("errors", route) if status >= 400 else None
                _emit("http", route=route, status=status, errors_total=errors,
                      duration_ms=round((monotonic() - started) * 1000))
                if status >= 500:
                    alert("http_5xx")
            finally:
                _correlation.reset(token)


def upload_scan(state: str, reason: str) -> None:
    _emit("upload_scan", state=state, reason=reason)
