"""Snapshot comum das exportações CAD e de homologação."""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import CurrentIntegradorContext, get_owned_project_or_403
from app.models.project import Project
from app.models.technical_profile import TechnicalProfile


def get_tenant_profile(project: Project, db: Session, integrador_id: str) -> TechnicalProfile | None:
    if project.technical_profile_id:
        profile = db.execute(
            select(TechnicalProfile).where(
                TechnicalProfile.id == project.technical_profile_id,
                TechnicalProfile.integrador_id == integrador_id,
            )
        ).scalar_one_or_none()
        if profile is not None:
            return profile
    return db.execute(
        select(TechnicalProfile).where(TechnicalProfile.integrador_id == integrador_id)
    ).scalar_one_or_none()


def generation_base(project: Project, profile: TechnicalProfile | None) -> tuple[int, str]:
    from app.services.guided_flow_service import compute_base_fingerprint

    return project.versao, compute_base_fingerprint(project, profile)


def lock_generated_base(
    db: Session, project_id: str, ctx: CurrentIntegradorContext, expected: tuple[int, str]
) -> tuple[Project, TechnicalProfile | None]:
    # Depois do trabalho pesado e antes de consumir a extração, recuse uma geração concorrente obsoleta.
    db.expire_all()
    project = get_owned_project_or_403(db, project_id, ctx, lock=True)
    profile = get_tenant_profile(project, db, ctx.integrador_id)
    if generation_base(project, profile) != expected:
        raise HTTPException(409, "Projeto alterado durante a geração. Recarregue e gere novamente.")
    return project, profile
