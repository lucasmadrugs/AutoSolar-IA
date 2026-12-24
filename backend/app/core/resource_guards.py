from __future__ import annotations

import threading
from collections import Counter
from contextvars import ContextVar
from contextlib import contextmanager
from typing import Iterator

from fastapi import HTTPException, status

from app.core.config import settings

_queue = threading.Condition()
_active = Counter()
_per_tenant = Counter()
_held = ContextVar("held_guards", default=())

_OPERATION_LABELS: dict[str, str] = {
    "libreoffice": "conversão LibreOffice",
    "ocr": "leitura de imagem",
    "invoice_native": "leitura de PDF",
    "pdf": "geração de PDF",
    "zip": "empacotamento de dossiê ZIP",
    "cad": "geração de diagrama CAD",
    "external_nasa": "consulta externa de irradiação",
}


def _configured_limit(kind: str) -> int:
    mapping = {
        "libreoffice": settings.guard_max_concurrency_libreoffice,
        "ocr": settings.guard_max_concurrency_ocr,
        "invoice_native": 1,
        "pdf": settings.guard_max_concurrency_pdf,
        "zip": settings.guard_max_concurrency_zip,
        "cad": settings.guard_max_concurrency_cad,
        "external_nasa": settings.guard_max_concurrency_external,
    }
    return max(1, int(mapping.get(kind, 2)))


@contextmanager
def guarded_operation(kind: str, *, tenant: str | None = None, timeout: float | None = None,
                      nested: bool = False) -> Iterator[None]:
    """Fila curta por processo. Mudanças de limite preservam os detentores atuais."""
    held = _held.get()
    if nested and kind in held:
        yield
        return
    wait = min(2.0, settings.guard_acquire_timeout_seconds if timeout is None else timeout)
    key = (kind, tenant)

    def available():
        limit = _configured_limit(kind)
        return _active[kind] < limit and (not tenant or _per_tenant[key] < max(1, limit // 2))

    with _queue:
        if not _queue.wait_for(available, timeout=max(0, wait)):
            label = _OPERATION_LABELS.get(kind, kind)
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                                detail=f"Servidor ocupado em {label}. Tente novamente.",
                                headers={"Retry-After": "5"})
        _active[kind] += 1
        _per_tenant[key] += 1
    token = _held.set((*held, kind))
    try:
        yield
    finally:
        _held.reset(token)
        with _queue:
            _active[kind] -= 1
            _per_tenant[key] -= 1
            if not _per_tenant[key]:
                del _per_tenant[key]
            _queue.notify_all()
