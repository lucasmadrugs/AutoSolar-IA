#!/usr/bin/env python3
"""CLI administrativo seguro para conceder ou revogar papéis de plataforma (sem endpoint público).

Uso (no servidor / Render Shell, com DATABASE_URL e LGPD_ENCRYPTION_KEY já no ambiente):
    PYTHONPATH=backend python backend/scripts/manage_platform_role.py \
        --email socio@empresa.com.br --role platform_admin --bootstrap

Para alterações subsequentes por um administrador já existente:
    PYTHONPATH=backend python backend/scripts/manage_platform_role.py \
        --email editor@empresa.com.br --role platform_editor --actor-email socio@empresa.com.br
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from fastapi import HTTPException
from sqlalchemy import func, select

from app.core.database import SessionLocal, init_db
from app.core.permissions import (
    PLATFORM_ROLE_ADMIN,
    VALID_PLATFORM_ROLES,
    normalize_platform_role,
    set_user_platform_role,
)
from app.core.security_crypto import email_lookup
from app.models.integrador import Usuario


def _find_by_email(db, email: str) -> Usuario | None:
    normalized = email.strip().lower()
    return db.execute(select(Usuario).where(Usuario.email_hash == email_lookup(normalized))).scalar_one_or_none()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Concede, altera ou revoga papel de plataforma de um usuário existente no AutoSolar IA."
    )
    parser.add_argument("--email", required=True, help="E-mail da conta já cadastrada que receberá/perderá o papel.")
    parser.add_argument(
        "--role",
        required=True,
        help=f"Novo papel de plataforma ({', '.join(sorted(VALID_PLATFORM_ROLES))} ou none para revogar).",
    )
    parser.add_argument(
        "--bootstrap",
        action="store_true",
        help="Permite conceder o primeiro platform_admin quando ainda não existe nenhum platform_admin ativo.",
    )
    parser.add_argument(
        "--actor-email",
        default=None,
        help="E-mail do platform_admin responsável pela alteração (obrigatório fora do --bootstrap inicial).",
    )
    args = parser.parse_args(argv)

    try:
        new_role = normalize_platform_role(args.role)
    except ValueError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2

    with SessionLocal() as db:
        db.expire_on_commit = False
        target = _find_by_email(db, args.email)
        if target is None:
            print("Erro: usuário alvo não encontrado. Crie a conta primeiro pelo cadastro normal.", file=sys.stderr)
            return 1
        if not target.ativo:
            print("Erro: usuário alvo está desativado.", file=sys.stderr)
            return 1

        active_admins = db.scalar(
            select(func.count(Usuario.id)).where(
                Usuario.platform_role == PLATFORM_ROLE_ADMIN,
                Usuario.ativo.is_(True),
            )
        ) or 0

        actor_user_id: str | None = None
        actor_integrador_id: str | None = None
        via = "cli"

        if args.bootstrap:
            if active_admins > 0:
                print(
                    "Erro: --bootstrap só é permitido quando não há nenhum platform_admin ativo. "
                    "Use --actor-email com um platform_admin existente.",
                    file=sys.stderr,
                )
                return 1
            if new_role != PLATFORM_ROLE_ADMIN:
                print("Erro: --bootstrap só pode conceder o papel platform_admin.", file=sys.stderr)
                return 2
            via = "cli_bootstrap"
        else:
            if not args.actor_email:
                print(
                    "Erro: informe --actor-email de um platform_admin ativo (ou --bootstrap se ainda não existir nenhum).",
                    file=sys.stderr,
                )
                return 2
            actor = _find_by_email(db, args.actor_email)
            if actor is None or not actor.ativo or actor.platform_role != PLATFORM_ROLE_ADMIN:
                print("Erro: --actor-email precisa pertencer a um platform_admin ativo.", file=sys.stderr)
                return 1
            actor_user_id = actor.id
            actor_integrador_id = actor.integrador_id

        try:
            old_role, applied_role = set_user_platform_role(
                db,
                target_user=target,
                new_role=new_role,
                actor_user_id=actor_user_id,
                actor_integrador_id=actor_integrador_id,
                actor_ip="cli",
                via=via,
                allow_self_change=False,
            )
            db.commit()
        except HTTPException as exc:
            db.rollback()
            print(f"Erro ({exc.status_code}): {exc.detail}", file=sys.stderr)
            return 1

        print(
            f"OK: usuario_id={target.id} platform_role alterado de {old_role!r} para {applied_role!r} (via={via})."
        )
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
