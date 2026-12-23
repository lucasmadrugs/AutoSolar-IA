from __future__ import annotations

import threading
from contextlib import contextmanager
from typing import Iterator

from fastapi import HTTPException, status

from app.core.config import settings

_SEMAPHORE_LOCK = threading.Lock()
_SEMAPHORES: dict[str, tuple[int, threading.Semaphore]] = {}

_OPERATION_LABELS: dict[str, str] = {
    "libreoffice": "conversão LibreOffice",
    "ocr": "leitura OCR de fatura",
    "pdf": "geração de PDF",
    "zip": "empacotamento de dossiê ZIP",
    "cad": "geração de diagrama CAD",
    "external_nasa": "consulta externa de irradiação",
}


def _configured_limit(kind: str) -> int:
    mapping = {
        "libreoffice": settings.guard_max_concurrency_libreoffice,
        "ocr": settings.guard_max_concurrency_ocr,
        "pdf": settings.guard_max_concurrency_pdf,
        "zip": settings.guard_max_concurrency_zip,
        "cad": settings.guard_max_concurrency_cad,
        "external_nasa": settings.guard_max_concurrency_external,
    }
    return max(1, int(mapping.get(kind, 2)))


def _get_semaphore(kind: str) -> threading.Semaphore:
    desired = _configured_limit(kind)
    with _SEMAPHORE_LOCK:
        current = _SEMAPHORES.get(kind)
        if current is None or current[0] != desired:
            sem = threading.Semaphore(desired)
            _SEMAPHORES[kind] = (desired, sem)
            return sem
        return current[1]


@contextmanager
def guarded_operation(kind: str, *, timeout: float | None = None) -> Iterator[None]:
    """
    Controla concorrência máxima e timeout de espera para operações pesadas
    (LibreOffice, OCR, PDF, ZIP, CAD, chamadas externas), retornando HTTP 503 limpo
    sem derrubar a aplicação em picos de carga.
    """
    sem = _get_semaphore(kind)
    wait_timeout = (
        float(timeout)
        if timeout is not None
        else max(0.05, float(settings.guard_acquire_timeout_seconds))
    )
    acquired = sem.acquire(timeout=wait_timeout)
    if not acquired:
        label = _OPERATION_LABELS.get(kind, kind)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Servidor temporariamente ocupado em {label}. Tente novamente em alguns segundos.",
            headers={"Retry-After": "5"},
        )
    try:
        yield
    finally:
        sem.release()
