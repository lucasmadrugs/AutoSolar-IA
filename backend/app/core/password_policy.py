from __future__ import annotations

import re

PASSWORD_MIN_LENGTH = 8
PASSWORD_MAX_LENGTH = 128

# Conjunto de senhas muito comuns/vazadas (globais + português BR).
# Seguindo NIST SP 800-63B: bloqueia senhas triviais sem impor regra arbitrária de símbolos.
COMMON_PASSWORDS: frozenset[str] = frozenset(
    {
        "00000000",
        "11111111",
        "12345678",
        "123456789",
        "1234567890",
        "123456789a",
        "12345678a",
        "12341234",
        "123123123",
        "11223344",
        "1q2w3e4r",
        "1q2w3e4r5t",
        "1qaz2wsx",
        "22222222",
        "33333333",
        "44444444",
        "55555555",
        "66666666",
        "77777777",
        "87654321",
        "88888888",
        "98765432",
        "987654321",
        "99999999",
        "a1b2c3d4",
        "aaaaaaaa",
        "abc12345",
        "abc123456",
        "abcdefgh",
        "admin123",
        "admin1234",
        "administrador",
        "alterar123",
        "autosolar",
        "autosolar123",
        "autosolaria",
        "baseball",
        "brasil123",
        "brasil2024",
        "brasil2025",
        "brasil2026",
        "changeme",
        "computer",
        "dragon12",
        "energia123",
        "football",
        "fotovoltaico",
        "iloveyou",
        "internet",
        "letmein1",
        "master12",
        "minhasenha",
        "minhasenha1",
        "minhasenha123",
        "mudar123",
        "mudar1234",
        "novasenha",
        "padrao123",
        "passw0rd",
        "password",
        "password1",
        "password12",
        "password123",
        "password1234",
        "princess",
        "qazwsx12",
        "qazwsxedc",
        "qwerty12",
        "qwerty123",
        "qwerty1234",
        "qwertyui",
        "qwertyuiop",
        "root1234",
        "senha123",
        "senha1234",
        "senha12345",
        "senha@123",
        "senhaforte",
        "senhasegura",
        "solar123",
        "solar1234",
        "sunshine",
        "suporte123",
        "teste123",
        "teste1234",
        "trocar123",
        "trustno1",
        "welcome1",
        "welcome123",
        "zaq12wsx",
        "zxcvbnm1",
    }
)

_SEQUENCES = (
    "01234567890123456789",
    "98765432109876543210",
    "abcdefghijklmnopqrstuvwxyz",
    "zyxwvutsrqponmlkjihgfedcba",
    "qwertyuiopasdfghjklzxcvbnm",
)


def _is_trivial_sequence(value: str) -> bool:
    lowered = value.lower()
    if len(set(lowered)) <= 1:
        return True
    if re.fullmatch(r"[0-9a-z]+", lowered):
        for seq in _SEQUENCES:
            if lowered in seq:
                return True
    return False


def validate_password_policy(password: str, *, email: str | None = None) -> str | None:
    """
    Valida a política unificada de senha para cadastro, recuperação e troca de senha.
    Retorna mensagem de erro em português ou `None` quando válida.
    """
    if not isinstance(password, str) or not password.strip():
        return f"Use uma senha com {PASSWORD_MIN_LENGTH} a {PASSWORD_MAX_LENGTH} caracteres."
    if len(password) < PASSWORD_MIN_LENGTH or len(password) > PASSWORD_MAX_LENGTH:
        return f"Use uma senha com {PASSWORD_MIN_LENGTH} a {PASSWORD_MAX_LENGTH} caracteres."

    normalized = password.strip().lower()
    compact = re.sub(r"[\s._-]+", "", normalized)
    if normalized in COMMON_PASSWORDS or compact in COMMON_PASSWORDS or _is_trivial_sequence(compact):
        return "Escolha uma senha menos comum. Use uma frase longa ou combinação difícil de adivinhar."

    if email:
        clean_email = email.strip().lower()
        local_part = clean_email.split("@", 1)[0] if "@" in clean_email else clean_email
        if normalized == clean_email or (len(local_part) >= 4 and normalized == local_part):
            return "A senha não pode ser igual ao seu e-mail de acesso."

    return None
