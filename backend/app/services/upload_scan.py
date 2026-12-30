"""Uma decisão por upload antes da leitura ou publicação. Sem provedor embutido."""
import asyncio
from collections.abc import Awaitable, Callable
from datetime import date, datetime
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from app.core.config import settings
from app.core.observability import alert, upload_scan

Verdict = Literal["pending", "clean", "refused"]
# Somente o código de inicialização confiável poderá instalar um adaptador aprovado.
provider: Callable[[bytes], Awaitable[Verdict]] | None = None


_EXCEPTION_REASON = "upload_scan_exception_active"
_BRASILIA = ZoneInfo("America/Sao_Paulo")


def _exception_active() -> bool:
    raw = settings.upload_scan_exception_until
    if settings.app_env != "production" or not raw:
        return False
    try:
        until = date.fromisoformat(raw)
    except ValueError:
        return False
    # Apenas AAAA-MM-DD. Reavaliar por arquivo, inclusive no dia final.
    return raw == until.isoformat() and datetime.now(_BRASILIA).date() <= until


def _deny(code: str, message: str, *, refused: bool = False):
    state = "refused" if refused else "pending"
    upload_scan(state, code)
    if not refused:
        alert(code)
    raise HTTPException(422 if refused else 503, message,
                        headers={"X-Upload-Error": code, "X-Upload-Scan": state})


async def require_clean(raw: bytes) -> None:
    if settings.app_env in ("test", "development") and not settings.upload_scan_required:
        upload_scan("disabled", "local")
        return
    if provider is None:
        if _exception_active():
            upload_scan("exception", _EXCEPTION_REASON)
            alert(_EXCEPTION_REASON)
            return
        _deny("scan_unconfigured", "Varredura de segurança não configurada. Upload bloqueado.")
    try:
        verdict = await asyncio.wait_for(provider(raw), settings.upload_scan_timeout_seconds)
    except TimeoutError:
        _deny("scan_timeout", "Tempo de varredura esgotado. Tente novamente.")
    except Exception:
        _deny("scan_unavailable", "Varredura indisponível. Tente novamente.")
    if verdict == "pending":
        _deny("scan_pending", "Varredura pendente. Arquivo não armazenado. Reenvie mais tarde.")
    if verdict == "refused":
        _deny("scan_refused", "Arquivo recusado na varredura de segurança.", refused=True)
    if verdict != "clean":
        _deny("scan_unavailable", "A varredura não confirmou a segurança do arquivo.")
    upload_scan("clean", "verified")
