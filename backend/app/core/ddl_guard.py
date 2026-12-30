"""Confirmação interativa por alvo e por operação. Nada é lido de flags de aprovação."""
import os
import sys
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone

from sqlalchemy.engine import URL, make_url

_TARGET_ENV = ("PGHOST", "PGHOSTADDR", "PGPORT", "PGDATABASE", "PGSERVICE")
_authorized: ContextVar[URL | None] = ContextVar("ddl_target", default=None)
BLOCKED = "DDL bloqueado. Use terminal interativo, declare o backup recente e confirme o alvo."


def _local(url: URL) -> bool:
    if url.get_backend_name() == "sqlite":
        return True
    return url.host in {"127.0.0.1", "::1"} and not url.query


@contextmanager
def ddl_guard(target: str | URL):
    url = make_url(target)
    if url.get_backend_name() in {"postgres", "postgresql"}:
        url = url.set(drivername="postgresql")
        # Não confirme o host nominal quando o libpq pode usar outro servidor.
        if (set(url.query) & {"host", "hostaddr", "service", "port", "dbname"}
                or any(os.getenv(name) for name in _TARGET_ENV)
                or "," in (url.host or "") or "=" in (url.database or "")):
            raise RuntimeError(BLOCKED)
    if _local(url) or _authorized.get() == url:
        yield
        return
    if not sys.stdin.isatty() or not url.host or not url.database:
        raise RuntimeError(BLOCKED)
    try:
        backup = input("Declaro backup recente deste banco. Digite a data de hoje em UTC (AAAA-MM-DD): ")
        if backup != datetime.now(timezone.utc).date().isoformat():
            raise RuntimeError(BLOCKED)
        # Não exiba a URI, nem aceite autorização genérica ou persistente por ambiente.
        target_name = f"{url.host}:{url.port or 5432}/{url.database}"
        confirmation = input("Para autorizar, digite APLICAR DDL seguido de host:porta/banco: ")
        if confirmation != f"APLICAR DDL {target_name}":
            raise RuntimeError(BLOCKED)
    except (EOFError, OSError):
        raise RuntimeError(BLOCKED) from None
    token = _authorized.set(url)
    try:
        yield
    finally:
        _authorized.reset(token)
