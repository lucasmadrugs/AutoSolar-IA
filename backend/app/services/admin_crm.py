"""Prospecção da plataforma. Nenhum acesso a titulares, documentos ou conteúdo de projetos."""

import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security_crypto import hash_cpf_cnpj, normalize_cpf_cnpj
from app.models.admin_crm import CrmCard, CrmEvent
from app.models.audit_log import AuditLog
from app.models.integrador import Integrador, Usuario
from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.schemas.admin_crm import AddNote, Archive, CardFields, Edit, Grant, Link, Move
from app.services.admin_service import _as_utc_datetime, _company_last_activity_subquery
from app.services.admin_validators import DOSSIER_EXPORT_ACTIONS, mask_cnpj_lgpd
from app.services.audit_service import record_audit_log
from app.services.quota_service import lock_budget


def owners(db):
    rows = db.execute(
        select(Usuario.id, Usuario.nome).where(
            Usuario.platform_role == "platform_admin", Usuario.ativo.is_(True)
        )
    )
    return {row.id: row.nome for row in rows}


def _list_text(value):
    # Pode haver telefone/e-mail colado na ação ou no nome. Só mostrar ao abrir a ficha.
    if "@" in value or re.search(r"(?:[0-9][ .()+-]*){8}", value):
        return "Ver na ficha"
    return value


def summary(card, *, listing=False):
    display = _list_text if listing else str
    return dict(
        id=card.id,
        version=card.version,
        name=display(card.name),
        city=display(card.city),
        uf=card.data["uf"],
        stage=card.stage,
        reason=card.reason,
        owner_id=card.owner_id,
        due_on=card.due_on,
        next_action=display(card.data["next_action"]),
        archived=card.archived,
        linked=bool(card.company_id),
    )


def listing(db, *, search, stage, archived, direction, page, page_size):
    filters = [CrmCard.archived == archived]
    if stage:
        filters.append(CrmCard.stage == stage)
    truncated = False
    if search:
        # Não indexar substrings em claro. Mesmos limites de varredura de empresas do admin.
        cap = max(1, settings.admin_search_max_scan_rows)
        limit = max(1, settings.admin_search_max_matches)
        rows = db.execute(
            select(CrmCard.id, CrmCard.name, CrmCard.city)
            .where(*filters)
            .order_by(CrmCard.updated_at.desc(), CrmCard.id)
            .limit(cap + 1)
        ).all()
        term = search.casefold()
        ids = [row.id for row in rows[:cap] if term in row.name.casefold() or term in row.city.casefold()]
        truncated = len(rows) > cap or len(ids) > limit
        filters.append(CrmCard.id.in_(ids[:limit]))
    counts = dict(
        db.execute(select(CrmCard.stage, func.count()).where(*filters).group_by(CrmCard.stage)).all()
    )
    order = CrmCard.due_on.desc() if direction == "desc" else CrmCard.due_on.asc()
    card_list = list(
        db.scalars(
            select(CrmCard)
            .where(*filters)
            .order_by(order.nulls_last(), CrmCard.updated_at.desc(), CrmCard.id)
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    from app.services.entitlement_service import get_fraud_alert_counts_for_companies

    company_ids = [c.company_id for c in card_list if c.company_id]
    alert_counts = get_fraud_alert_counts_for_companies(db, company_ids)
    return dict(
        items=[
            {**summary(c, listing=True), "fraud_alerts_count": alert_counts.get(c.company_id or "", 0)}
            for c in card_list
        ],
        total=sum(counts.values()),
        counts=counts,
        owners=owners(db),
        search_truncated=truncated,
        today=datetime.now(ZoneInfo("America/Sao_Paulo")).date(),
    )


def load_card(db, card_id, *, lock=False):
    card = db.get(CrmCard, str(card_id), with_for_update=lock)
    if card is None:
        raise HTTPException(404, "Ficha não encontrada.")
    return card


def _identity(db, company):
    profile = db.scalar(select(TechnicalProfile).where(TechnicalProfile.integrador_id == company.id))
    values = {normalize_cpf_cnpj(raw) for raw in (company.cnpj, profile.cnpj if profile else "")}
    values.discard("")
    cnpj = next(iter(values)) if len(values) == 1 else ""
    return profile, cnpj if len(cnpj) == 14 else ""


def _benefit(db, company, cnpj):
    # O CNPJ das empresas já é cifrado. Comparar só IDs e documentos no servidor, em lotes.
    # Não aplicar o teto da busca textual à checagem antifraude.
    ids = {company.id}
    if cnpj:
        for model, id_col in (
            (Integrador, Integrador.id),
            (TechnicalProfile, TechnicalProfile.integrador_id),
        ):
            for key, raw in db.execute(select(id_col, model.cnpj).execution_options(yield_per=200)):
                if normalize_cpf_cnpj(raw) == cnpj:
                    ids.add(key)
    first = dict(
        db.execute(
            select(Project.integrador_id, func.min(Project.created_at))
            .where(Project.integrador_id.in_(ids))
            .group_by(Project.integrador_id)
        ).all()
    )
    # CREATE_PROJECT preserva a data de uso mesmo depois da remoção de um projeto.
    for key, created in db.execute(
        select(AuditLog.integrador_id, func.min(AuditLog.timestamp))
        .where(
            AuditLog.integrador_id.in_(ids), AuditLog.acao == "CREATE_PROJECT", AuditLog.entidade == "projeto"
        )
        .group_by(AuditLog.integrador_id)
    ):
        first[key] = min(first.get(key, created), created)
    grant = (
        db.scalar(select(func.min(CrmEvent.occurred_at)).where(CrmEvent.grant_cnpj == hash_cpf_cnpj(cnpj)))
        if cnpj
        else None
    )
    return dict(
        consumed_at=_as_utc_datetime(first.get(company.id)),
        same_cnpj_consumed_at=_as_utc_datetime(
            min((v for k, v in first.items() if k != company.id), default=None)
        ),
        granted_at=_as_utc_datetime(grant),
        cnpj_verified=bool(cnpj),
    )


def usage(db, cid):
    from app.api.v1.profile import _is_profile_complete

    company = db.get(Integrador, cid)
    profile, cnpj = _identity(db, company)
    activity = _company_last_activity_subquery()
    last = db.scalar(select(activity.c.last_activity_at).where(activity.c.integrador_id == cid))
    projects = db.scalar(select(func.count(Project.id)).where(Project.integrador_id == cid))
    exports = db.scalar(
        select(func.count(AuditLog.id)).where(
            AuditLog.integrador_id == cid,
            AuditLog.acao.in_(DOSSIER_EXPORT_ACTIONS),
            AuditLog.entidade == "dossie",
        )
    )
    from app.core.database import is_entitlements_schema_ready
    from app.services.entitlement_service import (
        get_cnpj_suspension_state,
        get_company_entitlement_summary,
        get_fraud_alerts_for_company,
        resolve_company_cnpj,
    )

    ent_payload = None
    fraud_alerts = []
    if is_entitlements_schema_ready(db):
        resolution = resolve_company_cnpj(db, company)
        ent_summary = get_company_entitlement_summary(
            db, resolution.candidate_hashes, integrador_id=company.id
        )
        fraud_alerts = get_fraud_alerts_for_company(
            db, cid, cnpj_hashes=list(resolution.candidate_hashes)
        )
        cnpj_susp_scope, _, _ = get_cnpj_suspension_state(db, resolution.candidate_hashes)
        ent_payload = dict(
            free_slots_total=ent_summary.free_slots_total,
            free_slots_used=ent_summary.free_slots_used,
            free_slots_remaining=ent_summary.free_slots_remaining,
            has_active_access_window=ent_summary.has_active_access_window,
            active_access_window_expires_at=ent_summary.active_access_window_expires_at,
            suspension_scope=company.suspension_scope or cnpj_susp_scope,
        )
    return dict(
        id=cid,
        name=company.nome_empresa,
        cnpj_masked=mask_cnpj_lgpd(cnpj),
        created_at=_as_utc_datetime(company.created_at),
        profile_complete=_is_profile_complete(profile),
        projects=projects,
        exports=exports,
        last_activity_at=_as_utc_datetime(last),
        fraud_alerts=fraud_alerts,
        fraud_alerts_count=len(fraud_alerts),
        entitlement=ent_payload,
        **_benefit(db, company, cnpj),
    )


def detail(db, card):
    rows = db.execute(
        select(CrmEvent, Usuario.nome)
        .join(Usuario, Usuario.id == CrmEvent.author_id)
        .where(CrmEvent.card_id == card.id)
        .order_by(CrmEvent.version.desc())
    )
    history = [
        dict(
            action=ev.action, author=name, at=_as_utc_datetime(ev.occurred_at), version=ev.version, **ev.data
        )
        for ev, name in rows
    ]
    return {
        **summary(card),
        **card.data,
        "history": history,
        "company": usage(db, card.company_id) if card.company_id else None,
    }


def set_fields(db, card, fields):
    if str(fields.owner_id) not in owners(db):
        raise HTTPException(422, "Selecione um responsável ativo da plataforma.")
    data = fields.model_dump(mode="json", exclude={"name", "city", "owner_id", "due_on"})
    data["utilities"] = list(dict.fromkeys(data["utilities"]))
    old = {
        **(card.data or {}),
        "name": card.name,
        "city": card.city,
        "owner_id": card.owner_id,
        "due_on": card.due_on,
    }
    new = {
        **data,
        "name": fields.name,
        "city": fields.city,
        "owner_id": str(fields.owner_id),
        "due_on": fields.due_on,
    }
    changes = [k for k in new if old.get(k) != new[k]]
    card.name, card.city, card.owner_id, card.due_on, card.data = (
        fields.name,
        fields.city,
        str(fields.owner_id),
        fields.due_on,
        data,
    )
    history = {"fields": changes}
    if "next_action" in changes or "due_on" in changes:
        history.update(
            next_action=fields.next_action, due_on=fields.due_on.isoformat() if fields.due_on else None
        )
    return history


def _check_free(db, card, payload):
    if not card.company_id:
        raise HTTPException(422, "Vincule a empresa antes de registrar o primeiro projeto.")
    company = db.get(Integrador, card.company_id)
    _, cnpj = _identity(db, company)
    if isinstance(payload, Grant):
        if not cnpj:
            raise HTTPException(422, "Confira o CNPJ no cadastro e no perfil da empresa antes de conceder.")
        lock_budget(db, hash_cpf_cnpj(cnpj), "crm_grant")
    benefit = _benefit(db, company, cnpj)
    if isinstance(payload, Grant):
        already_used = any(benefit[k] for k in ("consumed_at", "same_cnpj_consumed_at", "granted_at"))
        if already_used and not payload.exception:
            raise HTTPException(
                409, "Este CNPJ já tem uso ou concessão. Confira e registre uma exceção com justificativa."
            )
        if payload.exception and not already_used:
            raise HTTPException(422, "Não há registro anterior. Use a concessão normal.")
        return hash_cpf_cnpj(cnpj)
    own_grant = (
        db.scalar(
            select(CrmEvent.id)
            .where(CrmEvent.card_id == card.id, CrmEvent.grant_cnpj == hash_cpf_cnpj(cnpj))
            .limit(1)
        )
        if cnpj
        else None
    )
    if not benefit["consumed_at"] and not own_grant:
        raise HTTPException(422, "Ainda não há projeto criado ou concessão registrada nesta ficha.")


def save(db: Session, ctx, payload, card_id=None):
    grant_hash = None
    if isinstance(payload, CardFields):
        card = CrmCard(stage="prospectada", archived=False)
        db.add(card)
        action = "create"
        data = set_fields(db, card, payload)
        data["stage"] = card.stage
    else:
        card = load_card(db, card_id, lock=True)
        if card.version != payload.version or card.archived:
            raise HTTPException(409, "Ficha arquivada ou alterada. Reabra para conferir a versão atual.")
        action = payload.action
        if isinstance(payload, Edit):
            data = set_fields(db, card, payload.fields)
            if not data["fields"]:
                raise HTTPException(422, "Nenhum campo foi alterado.")
        elif isinstance(payload, Move):
            if payload.stage == card.stage:
                raise HTTPException(422, "Escolha outra etapa.")
            if payload.stage == "primeiro_projeto_gratis":
                _check_free(db, card, payload)
            data = dict(previous=card.stage, stage=payload.stage, reason=payload.reason, note=payload.note)
            card.stage, card.reason = payload.stage, payload.reason
        elif isinstance(payload, Link):
            company = db.get(Integrador, str(payload.company_id))
            if not company:
                raise HTTPException(404, "Empresa não encontrada.")
            if card.company_id == company.id:
                raise HTTPException(422, "Essa empresa já está vinculada.")
            if card.stage == "primeiro_projeto_gratis":
                raise HTTPException(422, "Mude a etapa antes de trocar a empresa com projeto grátis.")
            data = dict(
                previous_company_id=card.company_id, company_id=company.id, company_name=company.nome_empresa
            )
            card.company_id = company.id
        elif isinstance(payload, Grant):
            grant_hash = _check_free(db, card, payload)
            action = "exception" if payload.exception else "grant"
            data = dict(note=payload.note, company_id=card.company_id)
        elif isinstance(payload, AddNote):
            data = {"note": payload.note}
        elif isinstance(payload, Archive):
            card.archived = True
            data = {}
        else:
            raise HTTPException(422, "Operação inválida.")
    card.updated_at = datetime.now(timezone.utc)
    db.flush()
    db.add(
        CrmEvent(
            card_id=card.id,
            version=card.version,
            author_id=ctx.usuario_id,
            action=action,
            data=data,
            grant_cnpj=grant_hash,
            occurred_at=card.updated_at,
        )
    )
    metadata = {"crm_stage": card.stage}
    if "previous" in data:
        metadata["crm_previous"] = data["previous"]
    if "fields" in data:
        metadata["crm_fields"] = data["fields"]
    if data.get("company_id"):
        metadata["target_integrador_id"] = card.company_id
    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        entidade="crm_card",
        entidade_id=card.id,
        acao="CRM_" + action.upper(),
        detalhes=metadata,
        ip=ctx.client_ip,
        commit=False,
    )
    db.flush()
    return detail(db, card)
