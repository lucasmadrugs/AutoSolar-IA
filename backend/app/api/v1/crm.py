from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.api.v1.projects import list_projects
from app.core.auth import CurrentIntegradorContext, get_current_integrador, get_owned_project_or_403
from app.core.database import get_db
from app.models.project import Project
from app.models.projeto_acompanhamento import ProjetoAcompanhamento
from app.schemas.project import CrmResponse, CrmTableRow, CrmUpdate
from app.services.audit_service import record_audit_log
from app.services.project_concurrency import (
    check_concurrency_or_replay,
    compute_payload_sha256,
    extract_concurrency_context,
    finalize_project_mutation,
    set_version_headers,
)

router = APIRouter(prefix="/projetos", tags=["Acompanhamento do Cliente"])
router.add_api_route("", list_projects, methods=["GET"])


@router.get("/crm")
def list_crm(
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> list[CrmTableRow]:
    """Visão de todos os projetos em uma consulta, sem anexos ou anotações."""
    stmt = (
        select(
            Project.id, Project.code, Project.client_name,
            ProjetoAcompanhamento.data_contato, ProjetoAcompanhamento.data_aceite,
            ProjetoAcompanhamento.data_contrato, ProjetoAcompanhamento.data_pagamento,
            ProjetoAcompanhamento.data_instalacao, ProjetoAcompanhamento.data_concluido,
            func.coalesce(ProjetoAcompanhamento.instalado, False).label("instalado"),
        )
        .outerjoin(Project.acompanhamento)
        .where(Project.integrador_id == ctx.integrador_id)
        .order_by(Project.created_at.desc())
    )
    return [CrmTableRow.model_validate(row) for row in db.execute(stmt).mappings()]


@router.get("/{projeto_id}/crm")
def get_crm(
    projeto_id: str,
    response: Response,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> CrmResponse:
    project = get_owned_project_or_403(db, projeto_id, ctx)
    set_version_headers(response, project)
    if project.acompanhamento is None:
        return CrmResponse(projeto_id=project.id, project_versao=int(project.versao), tenant_id=ctx.integrador_id)
    res = CrmResponse.model_validate(project.acompanhamento)
    res.project_versao = int(project.versao)
    return res


@router.put("/{projeto_id}/crm")
def save_crm(
    projeto_id: str,
    payload: CrmUpdate,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> CrmResponse:
    cc = extract_concurrency_context(request)
    changes = payload.model_dump(exclude_unset=True)
    requested_fields = sorted(f"crm.{k}" for k in changes.keys()) or ["crm"]
    payload_sha = compute_payload_sha256("visao_geral", payload.model_dump(exclude_unset=True, mode="json"))

    def _read_crm_fields(proj: Project, fields: list[str]) -> dict:
        ac = proj.acompanhamento
        if ac is None:
            return {f: None for f in fields}
        return {f: getattr(ac, f.removeprefix("crm."), None) for f in fields if f.startswith("crm.")}

    project = get_owned_project_or_403(db, projeto_id, ctx, lock=True)
    replay = check_concurrency_or_replay(
        db,
        project,
        ctx,
        cc=cc,
        section="visao_geral",
        requested_fields=requested_fields,
        payload_sha256=payload_sha,
        current_field_reader=_read_crm_fields,
    )
    if replay is not None:
        set_version_headers(response, project, replayed=True)
        if project.acompanhamento is None:
            return CrmResponse(projeto_id=project.id, project_versao=int(project.versao), tenant_id=ctx.integrador_id)
        res_rep = CrmResponse.model_validate(project.acompanhamento)
        res_rep.project_versao = int(project.versao)
        return res_rep

    today = date.today()
    for flag in ("aceite", "contrato", "pagamento", "concluido"):
        field = f"data_{flag}"
        if changes.get(field):
            changes[flag] = True
        elif flag in changes and not changes[flag]:
            changes[field] = None
        elif field in changes and flag not in changes:
            changes[flag] = False

    # No primeiro PUT, preenche a data. Nos seguintes, preserva a data já
    # informada (inclusive um agendamento) se o usuário só marcou a caixa.
    updates = dict(changes)
    for flag in ("aceite", "contrato", "pagamento", "instalado", "concluido"):
        field = "data_instalacao" if flag == "instalado" else f"data_{flag}"
        if changes.get(flag) and not changes.get(field):
            changes[field] = today
            updates[field] = (
                today if field in updates else func.coalesce(getattr(ProjetoAcompanhamento, field), today)
            )

    insert = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    stmt = insert(ProjetoAcompanhamento).values(
        projeto_id=project.id, tenant_id=ctx.integrador_id, **changes
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=[ProjetoAcompanhamento.projeto_id],
        set_={**updates, "updated_at": func.now()},
        where=ProjetoAcompanhamento.tenant_id == ctx.integrador_id,
    ).returning(ProjetoAcompanhamento.__table__, ProjetoAcompanhamento.etapa_atual.label("etapa_atual"))
    row = db.execute(stmt).mappings().one_or_none()
    if row is None:
        raise HTTPException(status_code=409, detail="Acompanhamento incompatível com o projeto.")
    result = CrmResponse.model_validate(row)
    finalize_project_mutation(
        db,
        project,
        ctx,
        cc=cc,
        section="visao_geral",
        changed_fields=requested_fields,
        payload_sha256=payload_sha,
        current_field_reader=_read_crm_fields,
    )
    result.project_versao = int(project.versao)
    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        ip=ctx.client_ip,
        acao="UPDATE_PROJECT_CRM",
        entidade="projeto",
        entidade_id=project.id,
        commit=False,
    )
    db.commit()
    set_version_headers(response, project)
    return result
