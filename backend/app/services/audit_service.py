from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog


def record_audit_log(
    db: Session,
    *,
    integrador_id: str,
    usuario_id: str | None,
    acao: str,
    entidade: str,
    entidade_id: str | None = None,
    ip: str = "",
    detalhes: dict[str, Any] | None = None,
    commit: bool = True,
) -> AuditLog:
    """Registra evento de auditoria LGPD na tabela audit_logs."""
    if (acao == "NORMA_ARQUIVO_ACESSADO" and usuario_id
            and (detalhes or {}).get("escopo") == "global"):
        from app.models.integrador import Usuario
        actor = db.get(Usuario, usuario_id)
        if actor and actor.platform_role == "platform_admin":
            acao, detalhes = "ADMIN_DOWNLOAD_GLOBAL", {}
    entry = AuditLog(
        integrador_id=integrador_id,
        usuario_id=usuario_id,
        acao=acao,
        entidade=entidade,
        entidade_id=entidade_id,
        ip=ip or "unknown",
        detalhes=detalhes or {},
    )
    db.add(entry)
    if commit:
        db.commit()
    return entry
