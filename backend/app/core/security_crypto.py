from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import re

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import settings

logger = logging.getLogger(__name__)

ANONYMIZED_PLACEHOLDER = "[ANONIMIZADO_LGPD]"
FERNET_PREFIX = "enc::fernet::"

_DEV_FALLBACK_SEED = b"autosolar-ia-local-dev-lgpd-fernet-seed-2026-change-in-prod"


def _resolve_fernet_key_bytes() -> bytes:
    """
    Obtém a chave mestra Fernet da variável de ambiente LGPD_ENCRYPTION_KEY.
    Em desenvolvimento local gratuito, deriva uma chave determinística se não estiver definida.
    """
    configured = (settings.lgpd_encryption_key or "").strip()
    if configured:
        raw = configured.encode("utf-8")
        try:
            # Valida se já é uma chave Fernet válida (32 bytes url-safe base64)
            Fernet(raw)
            return raw
        except Exception:
            # Permite passar uma passphrase arbitrária derivando 32 bytes SHA-256 -> urlsafe_b64
            digest = hashlib.sha256(raw).digest()
            return base64.urlsafe_b64encode(digest)

    # Fallback determinístico seguro apenas para desenvolvimento local
    digest = hashlib.sha256(_DEV_FALLBACK_SEED + settings.jwt_secret_key.encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


def get_fernet() -> Fernet:
    return Fernet(_resolve_fernet_key_bytes())


def is_encrypted_value(value: str | None) -> bool:
    return bool(value and value.startswith(FERNET_PREFIX))


def encrypt_sensitive(value: str | None) -> str:
    """Criptografa texto sensível LGPD com Fernet (AES-128-CBC + HMAC-SHA256) antes de gravar no banco."""
    if value is None:
        return ""
    cleaned = value.strip()
    if not cleaned:
        return ""
    if cleaned == ANONYMIZED_PLACEHOLDER:
        return ANONYMIZED_PLACEHOLDER
    if is_encrypted_value(cleaned):
        return cleaned
    token = get_fernet().encrypt(cleaned.encode("utf-8")).decode("utf-8")
    return f"{FERNET_PREFIX}{token}"


def decrypt_sensitive(value: str | None) -> str:
    """Descriptografa texto sensível LGPD apenas em leituras autorizadas pelo integrador dono."""
    if not value:
        return ""
    if value == ANONYMIZED_PLACEHOLDER:
        return ANONYMIZED_PLACEHOLDER
    if not is_encrypted_value(value):
        # Compatibilidade graciosa com registros legados anteriores à criptografia
        return value
    token = value.removeprefix(FERNET_PREFIX).encode("utf-8")
    try:
        return get_fernet().decrypt(token).decode("utf-8")
    except InvalidToken:
        logger.warning("Falha ao descriptografar campo LGPD (chave divergente ou dado corrompido).")
        return "[DADO_PROTEGIDO]"


def normalize_cpf_cnpj(document: str | None) -> str:
    """Normaliza CPF/CNPJ mantendo apenas dígitos para geração de índice HMAC consistente."""
    if not document or document.strip() == ANONYMIZED_PLACEHOLDER:
        return ""
    return re.sub(r"\D+", "", document)


def hash_cpf_cnpj(document: str | None) -> str:
    """
    Gera índice determinístico HMAC-SHA256 do CPF/CNPJ sem expor o documento em texto puro.
    Permite buscar clientes existentes por documento mantendo conformidade LGPD.
    """
    normalized = normalize_cpf_cnpj(document)
    if not normalized:
        return ""
    key = hashlib.sha256(b"lgpd-cpf-cnpj-hmac::" + _resolve_fernet_key_bytes()).digest()
    return hmac.new(key, normalized.encode("utf-8"), hashlib.sha256).hexdigest()


from sqlalchemy.types import Text, TypeDecorator  # noqa: E402


class EncryptedText(TypeDecorator):
    """Tipo SQLAlchemy que criptografa automaticamente com Fernet ao persistir e descriptografa na leitura autorizada."""

    impl = Text
    cache_ok = True

    def process_bind_param(self, value: str | None, dialect):
        if value is None:
            return ""
        return encrypt_sensitive(value)

    def process_result_value(self, value: str | None, dialect):
        if value is None:
            return ""
        return decrypt_sensitive(value)
