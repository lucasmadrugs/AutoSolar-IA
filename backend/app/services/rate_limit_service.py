from __future__ import annotations

import hashlib
import hmac
import logging
import time
from dataclasses import dataclass
from typing import Any

import httpx
from fastapi import HTTPException
from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from app.core.beta import captcha_required
from app.core.config import settings
from app.models.integrador import AuthRateLimit, AuthSecurityEvent

logger = logging.getLogger("autosolar.security")

# Backoff progressivo em segundos após falhas repetidas de login:
# 1..3 falhas = sem bloqueio (evita travar usuário legítimo por erro simples de digitação)
# 4ª falha = 5s, 5ª = 15s, 6ª = 45s, 7ª = 120s, 8ª+ = 300s
_PROGRESSIVE_BACKOFF_STEPS = (0, 0, 0, 5, 15, 45, 120, 300)


@dataclass(frozen=True)
class RateLimitDecision:
    allowed: bool
    hits: int
    retry_after: int = 0
    challenge_required: bool = False


def hash_security_identifier(namespace: str, value: str) -> str:
    """Gera identificador pseudonimizado (HMAC-SHA256) sem persistir IP ou e-mail em claro."""
    raw = f"{namespace}:{(value or '').strip().lower()}".encode("utf-8")
    return hmac.new(settings.jwt_secret_key.encode("utf-8"), raw, hashlib.sha256).hexdigest()


def record_security_event(
    db: Session,
    *,
    event_type: str,
    client_ip: str,
    subject: str | None = None,
    integrador_id: str | None = None,
    details: dict[str, Any] | None = None,
    commit: bool = False,
) -> AuthSecurityEvent:
    """
    Registra evento de abuso/segurança de autenticação sem guardar senha, token
    ou dado pessoal desnecessário (identificadores armazenados como HMAC-SHA256).
    """
    ip_hash = hash_security_identifier("ip", client_ip or "unknown")
    subject_hash = hash_security_identifier("subject", subject) if subject else ""
    safe_details = {
        k: v
        for k, v in (details or {}).items()
        if k.lower() not in {"password", "senha", "token", "access_token", "refresh_token", "email", "secret"}
    }
    event = AuthSecurityEvent(
        event_type=event_type[:64],
        ip_hash=ip_hash,
        subject_hash=subject_hash,
        integrador_id=integrador_id,
        details=safe_details,
    )
    db.add(event)
    if commit:
        db.commit()
    logger.warning(
        "auth_security_event type=%s ip_hash=%s details=%s",
        event.event_type,
        ip_hash[:12],
        safe_details,
    )
    return event


def _cleanup_expired(db: Session, now: int) -> None:
    db.execute(
        delete(AuthRateLimit).where(
            AuthRateLimit.window_expires <= now,
            AuthRateLimit.locked_until <= now,
        )
    )


def consume_fixed_window(
    db: Session,
    *,
    scope: str,
    limit: int,
    window_seconds: int | None = None,
) -> RateLimitDecision:
    """Incrementa atomicamente contador persistente por janela fixa (compatível SQLite e PostgreSQL)."""
    now = int(time.time())
    window = max(1, int(window_seconds or settings.auth_rate_limit_window_seconds))
    bucket = hash_security_identifier("rl", scope)
    _cleanup_expired(db, now)

    row = db.execute(
        text(
            """
            INSERT INTO auth_rate_limits (bucket, hits, window_expires, locked_until)
            VALUES (:bucket, 1, :expires, 0)
            ON CONFLICT (bucket) DO UPDATE SET
                hits = CASE
                    WHEN auth_rate_limits.window_expires <= :now THEN 1
                    ELSE auth_rate_limits.hits + 1
                END,
                window_expires = CASE
                    WHEN auth_rate_limits.window_expires <= :now THEN :expires
                    ELSE auth_rate_limits.window_expires
                END,
                locked_until = CASE
                    WHEN auth_rate_limits.window_expires <= :now THEN 0
                    ELSE auth_rate_limits.locked_until
                END
            RETURNING hits, window_expires, locked_until
            """
        ),
        {"bucket": bucket, "expires": now + window, "now": now},
    ).first()

    hits = int(row[0]) if row else 1
    window_expires = int(row[1]) if row else (now + window)
    if hits > limit:
        return RateLimitDecision(
            allowed=False,
            hits=hits,
            retry_after=max(1, window_expires - now),
            challenge_required=False,
        )
    return RateLimitDecision(allowed=True, hits=hits)


def _read_failure_state(db: Session, scope: str, now: int) -> tuple[int, int]:
    bucket = hash_security_identifier("rl", scope)
    row = db.execute(
        select(AuthRateLimit.hits, AuthRateLimit.window_expires, AuthRateLimit.locked_until).where(
            AuthRateLimit.bucket == bucket
        )
    ).first()
    if row is None:
        return 0, 0
    hits, window_expires, locked_until = int(row[0]), int(row[1]), int(row[2])
    if window_expires <= now and locked_until <= now:
        return 0, 0
    return hits, max(0, locked_until - now)


def verify_captcha_token(token: str | None, client_ip: str) -> bool:
    """Valida token anti-bot opcional (Cloudflare Turnstile ou hCaptcha) quando configurado."""
    provider = settings.auth_captcha_provider
    secret = (settings.auth_captcha_secret or "").strip()
    if provider == "none":
        return not captcha_required()
    if not secret:
        return False
    if not token or not token.strip():
        return False

    endpoint = (
        "https://challenges.cloudflare.com/turnstile/v0/siteverify"
        if provider == "turnstile"
        else "https://hcaptcha.com/siteverify"
    )
    try:
        res = httpx.post(
            endpoint,
            data={"secret": secret, "response": token.strip(), "remoteip": client_ip},
            timeout=5,
        )
        res.raise_for_status()
        body = res.json()
        return body.get("success") is True
    except Exception:
        logger.warning("Falha ao validar desafio anti-bot (%s).", provider)
        return False


def check_login_guard(
    db: Session,
    *,
    client_ip: str,
    normalized_email: str,
    captcha_token: str | None = None,
) -> RateLimitDecision:
    """
    Verifica limites de IP, backoff progressivo da conta/par IP+conta e desafio anti-bot.
    """
    now = int(time.time())
    ip_decision = consume_fixed_window(
        db,
        scope=f"login_ip:{client_ip}",
        limit=settings.auth_login_ip_limit,
        window_seconds=settings.auth_rate_limit_window_seconds,
    )
    if not ip_decision.allowed:
        return RateLimitDecision(
            allowed=False,
            hits=ip_decision.hits,
            retry_after=ip_decision.retry_after,
            challenge_required=True,
        )

    acct_hits, _ = _read_failure_state(db, f"login_fail_acct:{normalized_email}", now)
    pair_hits, pair_lock = _read_failure_state(db, f"login_fail_pair:{client_ip}:{normalized_email}", now)
    # A pressão global aumenta o atraso de pares com falhas, nunca bloqueia um IP novo.
    max_lock = pair_lock
    max_hits = max(acct_hits, pair_hits)

    if max_lock > 0:
        return RateLimitDecision(
            allowed=False,
            hits=max_hits,
            retry_after=max_lock,
            challenge_required=max_hits >= settings.auth_login_challenge_threshold,
        )

    if captcha_required() and not verify_captcha_token(captcha_token, client_ip):
        record_security_event(db, event_type="LOGIN_CHALLENGE_REQUIRED", client_ip=client_ip,
                              subject=normalized_email, commit=True)
        raise HTTPException(429, "Conclua a verificação anti-bot para entrar.",
                            headers={"X-Auth-Challenge-Required": "1"})

    return RateLimitDecision(allowed=True, hits=max_hits)


_PAIR_BACKOFF_STEPS = (0, 0, 0, 5, 15, 45, 120, 300)
_ACCOUNT_BACKOFF_STEPS = (0, 0, 0, 0, 0, 10, 30, 90, 180)


def _backoff_for_hits(hits: int, *, steps: tuple[int, ...]) -> int:
    if hits <= 0:
        return 0
    idx = min(hits - 1, len(steps) - 1)
    return steps[idx]


def record_login_failure(
    db: Session,
    *,
    client_ip: str,
    normalized_email: str,
) -> RateLimitDecision:
    """Incrementa falhas de login para conta e par IP+conta e aplica atraso progressivo."""
    now = int(time.time())
    window = max(60, int(settings.auth_rate_limit_window_seconds))
    max_hits = 0
    applied_lock = 0

    for scope, steps in (
        (f"login_fail_acct:{normalized_email}", _ACCOUNT_BACKOFF_STEPS),
        (f"login_fail_pair:{client_ip}:{normalized_email}", _PAIR_BACKOFF_STEPS),
    ):
        bucket = hash_security_identifier("rl", scope)
        row = db.execute(
            text(
                """
                INSERT INTO auth_rate_limits (bucket, hits, window_expires, locked_until)
                VALUES (:bucket, 1, :expires, 0)
                ON CONFLICT (bucket) DO UPDATE SET
                    hits = CASE
                        WHEN auth_rate_limits.window_expires <= :now THEN 1
                        ELSE auth_rate_limits.hits + 1
                    END,
                    window_expires = CASE
                        WHEN auth_rate_limits.window_expires <= :now THEN :expires
                        ELSE auth_rate_limits.window_expires
                    END
                RETURNING hits
                """
            ),
            {"bucket": bucket, "expires": now + window, "now": now},
        ).first()
        hits = int(row[0]) if row else 1
        # Herda o backoff da conta somente no par que acabou de errar.
        lock_seconds = max(applied_lock, _backoff_for_hits(hits, steps=steps))
        if lock_seconds > 0:
            db.execute(
                text(
                    "UPDATE auth_rate_limits SET locked_until = :locked_until WHERE bucket = :bucket"
                ),
                {"locked_until": now + lock_seconds, "bucket": bucket},
            )
        max_hits = max(max_hits, hits)
        applied_lock = max(applied_lock, lock_seconds)

    return RateLimitDecision(
        allowed=applied_lock == 0,
        hits=max_hits,
        retry_after=applied_lock,
        challenge_required=max_hits >= settings.auth_login_challenge_threshold,
    )


def clear_login_failures(
    db: Session,
    *,
    client_ip: str,
    normalized_email: str,
) -> None:
    """Limpa contadores de falha de login após autenticação bem-sucedida."""
    buckets = [
        hash_security_identifier("rl", f"login_fail_acct:{normalized_email}"),
        hash_security_identifier("rl", f"login_fail_pair:{client_ip}:{normalized_email}"),
    ]
    db.execute(delete(AuthRateLimit).where(AuthRateLimit.bucket.in_(buckets)))
