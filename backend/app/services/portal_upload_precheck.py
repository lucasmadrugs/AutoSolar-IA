"""Pré-checagem de upload no portal da concessionária (item 169).

Avisos nomeados sobre formato, tamanho, nome de arquivo e ordem dos arquivos
do dossiê antes de o integrador subir no portal. Nunca bloqueia a exportação:
é conferência prévia, não regra nova.

Sem inventar regra: o único limite de tamanho registrado no repositório é o
da Cemig (formulário ND-5.30 no APRWEB, até 20 MB, em
``concessionarias_rules``). Para as demais concessionárias o limite é
declarado como não confirmado, com aviso para conferir no portal.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Iterable

# Formatos que a plataforma gera/entrega no dossiê. Fora desta lista não é
# proibido pelo portal (não há regra registrada): é aviso para conferir.
KNOWN_EXTENSIONS = frozenset(
    {"pdf", "xlsx", "xlsm", "dxf", "zip", "json", "png", "jpg", "jpeg"}
)

# Limites comprovados no repositório, por trecho do nome da concessionária.
KNOWN_LIMITS: tuple[tuple[str, int, str], ...] = (
    (
        "cemig",
        20 * 1024 * 1024,
        "Cemig ND-5.30: formulário no portal APRWEB até 20 MB "
        "(concessionarias_rules).",
    ),
)

_MAX_NAME_LENGTH = 120
_PREFIX_RE = re.compile(r"^(\d{1,3})[_.\- ]")
_SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9._\-/]+$")


def _warning(code: str, filename: str | None, message: str) -> dict[str, Any]:
    return {"code": code, "filename": filename, "message": message}


def _known_limit(utility_company: str) -> tuple[int, str] | None:
    name = unicodedata.normalize("NFKD", utility_company or "")
    name = "".join(c for c in name if not unicodedata.combining(c)).lower()
    for needle, limit, source in KNOWN_LIMITS:
        if needle in name:
            return limit, source
    return None


def precheck_portal_upload(
    utility_company: str,
    files: Iterable[dict[str, Any]],
) -> dict[str, Any]:
    """Confere formato/tamanho/nome/ordem; devolve avisos nomeados."""
    entries = [
        {"filename": str(f.get("filename") or ""), "size_bytes": int(f.get("size_bytes") or 0)}
        for f in files
    ]
    warnings: list[dict[str, Any]] = []
    limit = _known_limit(utility_company)
    if entries and limit is None:
        warnings.append(
            _warning(
                "PORTAL_LIMITE_NAO_CONFIRMADO",
                None,
                "Limite de tamanho do portal desta concessionária não está "
                "confirmado na plataforma; confira no portal antes de subir.",
            )
        )

    seen_names: dict[str, str] = {}
    prefixes: dict[int, str] = {}
    unprefixed: list[str] = []
    for entry in entries:
        name, size = entry["filename"], entry["size_bytes"]
        base = name.rsplit("/", 1)[-1]
        if not base:
            warnings.append(_warning("PORTAL_NOME_VAZIO", name, "Arquivo sem nome."))
            continue
        lowered = name.lower()
        if lowered in seen_names:
            warnings.append(
                _warning(
                    "PORTAL_NOME_DUPLICADO",
                    name,
                    f"Nome duplicado no pacote (também em {seen_names[lowered]}); "
                    "o portal pode sobrescrever um dos arquivos.",
                )
            )
        else:
            seen_names[lowered] = name
        if len(base) > _MAX_NAME_LENGTH:
            warnings.append(
                _warning(
                    "PORTAL_NOME_LONGO",
                    name,
                    f"Nome com {len(base)} caracteres; encurte antes de subir no portal.",
                )
            )
        if not _SAFE_NAME_RE.match(name):
            warnings.append(
                _warning(
                    "PORTAL_NOME_CARACTERES",
                    name,
                    "Nome com espaço, acento ou caractere especial; portais "
                    "costumam recusar ou renomear. Use letras, números, _ e -.",
                )
            )
        extension = base.rsplit(".", 1)[-1].lower() if "." in base else ""
        if extension not in KNOWN_EXTENSIONS:
            warnings.append(
                _warning(
                    "PORTAL_FORMATO_CONFERIR",
                    name,
                    f"Formato .{extension or '(sem extensão)'} fora dos gerados "
                    "pela plataforma; confirme se o portal aceita.",
                )
            )
        if size <= 0:
            warnings.append(
                _warning("PORTAL_ARQUIVO_VAZIO", name, "Arquivo com 0 bytes no pacote.")
            )
        elif limit is not None and size > limit[0]:
            warnings.append(
                _warning(
                    "PORTAL_TAMANHO_ACIMA_DO_LIMITE",
                    name,
                    f"Arquivo com {size / 1024 / 1024:.1f} MB acima do limite "
                    f"registrado de {limit[0] // 1024 // 1024} MB. {limit[1]}",
                )
            )
        match = _PREFIX_RE.match(base)
        if match:
            number = int(match.group(1))
            if number in prefixes:
                warnings.append(
                    _warning(
                        "PORTAL_ORDEM_DUPLICADA",
                        name,
                        f"Prefixo de ordem {number:02d} repetido "
                        f"(também em {prefixes[number]}).",
                    )
                )
            else:
                prefixes[number] = name
        else:
            unprefixed.append(name)

    if prefixes and unprefixed:
        for name in unprefixed:
            warnings.append(
                _warning(
                    "PORTAL_SEM_PREFIXO_ORDEM",
                    name,
                    "Arquivo sem prefixo numérico de ordem, enquanto outros "
                    "têm; a ordem de subida no portal pode ficar confusa.",
                )
            )
    if prefixes:
        missing = [n for n in range(min(prefixes), max(prefixes) + 1) if n not in prefixes]
        if missing:
            warnings.append(
                _warning(
                    "PORTAL_ORDEM_COM_LACUNA",
                    None,
                    "Lacuna na sequência de ordem do pacote: faltam "
                    + ", ".join(f"{n:02d}" for n in missing)
                    + ". Confira se algum documento ficou de fora.",
                )
            )

    return {
        "utility_company": utility_company or "",
        "known_limit_bytes": limit[0] if limit else None,
        "known_limit_source": limit[1] if limit else None,
        "files_checked": len(entries),
        "warnings": warnings,
        "ok": not warnings,
    }
