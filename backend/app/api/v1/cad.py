from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.schemas.cad import UnifilarPreviewResponse, UnifilarRequest
from app.services.cad_service import generate_unifilar_bundle

router = APIRouter(prefix="/projects", tags=["Diagrama Unifilar AutoCAD (DXF)"])


def _get_project_or_404(project_id: str, db: Session) -> Project:
    project = (
        db.execute(
            select(Project).options(selectinload(Project.attachments)).where(Project.id == project_id)
        )
        .scalar_one_or_none()
    )
    if project is None:
        raise HTTPException(status_code=404, detail="Projeto não encontrado.")
    return project


def _get_profile(project: Project, db: Session) -> TechnicalProfile | None:
    if project.technical_profile_id:
        profile = db.execute(
            select(TechnicalProfile).where(TechnicalProfile.id == project.technical_profile_id)
        ).scalar_one_or_none()
        if profile is not None:
            return profile
    return db.execute(select(TechnicalProfile).limit(1)).scalar_one_or_none()


@router.post("/{project_id}/cad/unifilar/preview", response_model=UnifilarPreviewResponse)
def preview_unifilar_cad(
    project_id: str,
    payload: UnifilarRequest | None = None,
    db: Session = Depends(get_db),
) -> UnifilarPreviewResponse:
    """Gera o diagrama unifilar CAD (ezdxf) e retorna a pré-visualização vetorial SVG + metadados."""
    project = _get_project_or_404(project_id, db)
    profile = _get_profile(project, db)
    _, preview = generate_unifilar_bundle(project=project, profile=profile, req=payload or UnifilarRequest())
    return preview


@router.post("/{project_id}/cad/unifilar/dxf")
def download_unifilar_dxf(
    project_id: str,
    payload: UnifilarRequest | None = None,
    db: Session = Depends(get_db),
) -> Response:
    """Gera e devolve o arquivo nativo .dxf editável (AutoCAD / ZWCAD / LibreCAD)."""
    project = _get_project_or_404(project_id, db)
    profile = _get_profile(project, db)
    dxf_bytes, preview = generate_unifilar_bundle(project=project, profile=profile, req=payload or UnifilarRequest())
    return Response(
        content=dxf_bytes,
        media_type="application/dxf",
        headers={
            "Content-Disposition": f'attachment; filename="{preview.dxf_filename}"',
            "X-Cad-Filename": preview.dxf_filename,
        },
    )


@router.post("/{project_id}/cad/unifilar/svg")
def download_unifilar_svg(
    project_id: str,
    payload: UnifilarRequest | None = None,
    db: Session = Depends(get_db),
) -> Response:
    """Gera e devolve a renderização vetorial .svg de alta resolução do diagrama unifilar."""
    project = _get_project_or_404(project_id, db)
    profile = _get_profile(project, db)
    _, preview = generate_unifilar_bundle(project=project, profile=profile, req=payload or UnifilarRequest())
    svg_filename = preview.dxf_filename.replace(".dxf", ".svg")
    return Response(
        content=preview.svg_preview.encode("utf-8"),
        media_type="image/svg+xml",
        headers={
            "Content-Disposition": f'attachment; filename="{svg_filename}"',
            "X-Cad-Filename": svg_filename,
        },
    )
