"""Compatibilidade de importação direta a partir de /backend/core/security_crypto.py."""

from app.core.security_crypto import (
    ANONYMIZED_PLACEHOLDER,
    FERNET_PREFIX,
    decrypt_sensitive,
    encrypt_sensitive,
    get_fernet,
    hash_cpf_cnpj,
    is_encrypted_value,
    normalize_cpf_cnpj,
)

__all__ = [
    "ANONYMIZED_PLACEHOLDER",
    "FERNET_PREFIX",
    "decrypt_sensitive",
    "encrypt_sensitive",
    "get_fernet",
    "hash_cpf_cnpj",
    "is_encrypted_value",
    "normalize_cpf_cnpj",
]
