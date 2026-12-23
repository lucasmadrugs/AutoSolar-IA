"""Edição transacional do diagrama. Pré-visualizar nunca altera o projeto."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.v1.cad import _get_tenant_profile
from app.core.auth import CurrentIntegradorContext, get_current_integrador, get_owned_project_or_403
from app.core.database import get_db
from app.models.diagram_revision import DiagramRevision
from app.schemas.cad import UnifilarRequest
from app.schemas.diagram_editor import EditorManifest, EditorRequest, ZoneEdit
from app.services.quota_service import metered_operation
from app.services.audit_service import record_audit_log
from app.services.cad_service import generate_unifilar_bundle
from engine.unifilar.editor_manifest import InvalidEdit, RevisionConflict, ZoneRegistry

router = APIRouter(prefix="/projetos/{projeto_id}/diagrama/editor", tags=["Prancheta CAD"])
Database = Annotated[Session, Depends(get_db)]
Tenant = Annotated[CurrentIntegradorContext, Depends(get_current_integrador)]


def _render(projeto_id, options, db, ctx, *, save=False) -> EditorManifest:
    project = get_owned_project_or_403(db, projeto_id, ctx)
    if project.anonimizado_lgpd:
        raise HTTPException(403, "O projeto anonimizado não permite edições.")
    profile = _get_tenant_profile(project, db, ctx.integrador_id)
    registry = ZoneRegistry(options if isinstance(options, EditorRequest) else None)
    try:
        with metered_operation(db, ctx, "cad"):
            generate_unifilar_bundle(project, profile, options, editor=registry)
    except InvalidEdit as exc:
        raise HTTPException(422, str(exc)) from exc
    except RevisionConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    result = registry.result
    if save:
        result.revisao += 1
        db.add(DiagramRevision(
            tenant_id=ctx.integrador_id, projeto_id=project.id, variante=result.variante,
            revisao=result.revisao, schema_version=result.schema_version,
            overrides={k: v.model_dump(exclude_defaults=True) for k, v in result.overrides_ativos.items()},
        ))
        record_audit_log(db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id, ip=ctx.client_ip,
                         acao="EDITAR_DIAGRAMA", entidade="diagrama_cad", entidade_id=project.id,
                         detalhes={"modelo": result.modelo_id, "revisao": result.revisao}, commit=False)
        try:
            db.commit()
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(409, "Revisão em conflito. Reabra o editor para carregar a versão atual.") from exc
    else:
        db.commit()
    return result


@router.get("")
def editor(projeto_id: str, options: Annotated[UnifilarRequest, Query()], request: Request,
           db: Database, ctx: Tenant) -> EditorManifest:
    # FastAPI preenche defaults de query. A ausência da folha ativa a escolha do modelo.
    if "sheet_format" not in request.query_params:
        options.model_fields_set.discard("sheet_format")
    return _render(projeto_id, options, db, ctx)


@router.post("/preview")
def preview(projeto_id: str, payload: EditorRequest, db: Database, ctx: Tenant) -> EditorManifest:
    return _render(projeto_id, payload, db, ctx)


@router.put("")
def save(projeto_id: str, payload: EditorRequest, db: Database, ctx: Tenant) -> EditorManifest:
    return _render(projeto_id, payload, db, ctx, save=True)


@router.get("/revisoes/{revisao}")
def revision(projeto_id: str, revisao: int, variante: str, db: Database, ctx: Tenant) -> dict[str, ZoneEdit]:
    """Recupera somente os ajustes. A restauração passa pelo preview e cria nova revisão."""
    project = get_owned_project_or_403(db, projeto_id, ctx)
    if project.anonimizado_lgpd:
        raise HTTPException(403, "Projeto anonimizado.")
    saved = db.scalar(select(DiagramRevision).where(
        DiagramRevision.tenant_id == ctx.integrador_id, DiagramRevision.projeto_id == project.id,
        DiagramRevision.variante == variante, DiagramRevision.revisao == revisao,
        DiagramRevision.schema_version == 1,
    ))
    if saved is None:
        raise HTTPException(404, "Revisão não encontrada.")
    return saved.overrides
