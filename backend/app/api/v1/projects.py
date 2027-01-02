from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from typing import Annotated, Any, Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from pydantic import ValidationError
from sqlalchemy import delete, desc, func, select
from sqlalchemy.orm import Session, contains_eager, joinedload, selectinload

from app.api.v1.profile import _is_profile_complete
from app.core.auth import (
    CurrentIntegradorContext,
    get_current_integrador,
    get_owned_project_or_403,
)
from app.core.database import get_db
from app.services.utility_availability import require_available
from app.core.security_crypto import hash_cpf_cnpj
from app.models.attachment import ProjectAttachment
from app.models.cliente import Cliente
from app.models.project import Project
from app.models.project_review import ProjectReviewEvent
from app.models.projeto_acompanhamento import ProjetoAcompanhamento
from app.models.technical_profile import TechnicalProfile
from app.schemas.bom import Configuration
from app.schemas.project import (
    DashboardSummaryResponse,
    ProjectAttachmentResponse,
    ProjectCreate,
    ProjectDuplicate,
    ProjectCard,
    ProjectListItem,
    ProjectResponse,
    ProjectUpdate,
)
from app.schemas.sizing import MonthlyConsumptionItem, QuickSizingRequest
from app.services.audit_service import record_audit_log
from app.services import irradiation
from app.services.bom_service import apply_configuration, refresh_energy
from app.services.concessionarias_rules import (
    LEGACY_UTILITY_ALIASES,
    resolve_utility_key,
    requires_utility_review,
)
from app.services.financial_engine import monthly_financials, project_price_brl
from app.services.geo_index import context, municipality
from app.services.location import KEY, Point, Preview, invalidate, preview, read_site, save_site
from app.services.guided_flow_service import handle_utility_switch
from app.services.kit_service import get_owned_kit, kit_configuration, preview_revision
from app.services.project_concurrency import (
    check_concurrency_or_replay,
    compute_payload_sha256,
    extract_concurrency_context,
    finalize_project_mutation,
    lookup_updated_by_name,
    precheck_version_only,
    set_version_headers,
)
from app.services.solar_engine import calculate_quick_sizing
from app.core.file_security import validate_tenant_storage_key
from app.schemas.homologation import ENERGISA_ONLY_CONFIG_KEYS
from app.services.draft_promotion import (
    clear_project_draft_promotion,
    release_reservation_in_project,
    reserve_project_draft_promotion,
)
from app.services.storage_service import (
    build_tenant_storage_key,
    delete_private_file,
    extract_storage_key_from_ref,
    promote_draft_storage_key,
    revert_promoted_storage_key,
)

router = APIRouter(prefix="/projects", tags=["Projetos Fotovoltaicos"])
DB = Annotated[Session, Depends(get_db)]
Tenant = Annotated[CurrentIntegradorContext, Depends(get_current_integrador)]


def _generate_project_code(db: Session) -> str:
    year = datetime.now(UTC).year
    if db.get_bind().dialect.name == "postgresql":
        seq = db.scalar(select(func.nextval("public.autosolar_project_code_seq")))
        return f"AS-{year}-{seq:04d}"
    count = db.execute(select(func.count(Project.id))).scalar_one()
    seq = count + 1
    while True:
        candidate = f"AS-{year}-{seq:04d}"
        exists = db.execute(select(Project.id).where(Project.code == candidate)).scalar_one_or_none()
        if not exists:
            return candidate
        seq += 1


def _project_card(project: Project) -> ProjectCard:
    crm = project.acompanhamento
    return ProjectCard(
        status=project.status,
        id=project.id,
        code=project.code,
        crm_etapa=crm.etapa_atual if crm else "Dimensionado",
        data_instalacao=crm.data_instalacao if crm else None,
        client_name=project.client_name,
        client_document=project.client_document,
        installation_address=project.installation_address,
        utility_company=project.utility_company or "",
        connection_type=project.connection_type,
        module_power_wp=project.module_power_wp,
        system_power_kwp=project.system_power_kwp,
        module_count=project.module_count,
        inverter_model=project.inverter_model,
        inverter_power_kw=project.inverter_power_kw,
        estimated_monthly_savings_brl=project.estimated_monthly_savings_brl,
        project_price_brl=project_price_brl(project),
        project_price_is_estimate=bool(
            (project.sizing_details or {}).get("bom", {}).get("totals", {}).get("unpriced")
        )
        or not (project.proposal_config or {}).get("final_price_brl"),
        created_at=project.created_at,
    )


def _serialize_project(project: Project, *, db: Session | None = None) -> ProjectResponse:
    cliente = project.cliente
    updated_by_name: str | None = None
    if db is not None and project.updated_by:
        updated_by_name = lookup_updated_by_name(db, project.integrador_id, project.updated_by)
    return ProjectResponse(
        **_project_card(project).model_dump(),
        integrador_id=project.integrador_id,
        cliente_id=project.cliente_id,
        anonimizado_lgpd=project.anonimizado_lgpd,
        versao=int(getattr(project, "versao", 1) or 1),
        updated_by=project.updated_by,
        updated_by_name=updated_by_name,
        last_saved_section=project.last_saved_section,
        draft_etapa=project.draft_etapa,
        draft_subetapa=project.draft_subetapa,
        technical_profile_id=project.technical_profile_id,
        client_phone=cliente.decrypted_telefone if cliente else "",
        client_email=cliente.decrypted_email if cliente else "",
        revisao_distribuidora_pendente=requires_utility_review(project.utility_company),
        tariff_brl_kwh=project.tariff_brl_kwh,
        consumption_history=project.consumption_history,
        average_consumption_kwh=project.average_consumption_kwh,
        breaker_rating_a=project.breaker_rating_a,
        ac_cable_section_mm2=project.ac_cable_section_mm2,
        dc_cable_section_mm2=project.dc_cable_section_mm2,
        estimated_monthly_generation_kwh=project.estimated_monthly_generation_kwh,
        estimated_annual_savings_brl=project.estimated_annual_savings_brl,
        sizing_details=project.sizing_details,
        proposal_config=project.proposal_config or {},
        art_config={
            k: v
            for k, v in (project.art_config or {}).items()
            if k in ("protocol_number", "latitude", "longitude")
        },
        location=read_site(project),
        homologation_config={
            k: v
            for k, v in (project.homologation_config or {}).items()
            if k not in (KEY, irradiation.KEY, "guided_flow")
            and ("energisa" in (project.utility_company or "").lower() or k not in ENERGISA_ONLY_CONFIG_KEYS)
        },
        notes=project.notes,
        attachments=[ProjectAttachmentResponse.model_validate(a) for a in project.attachments],
        updated_at=project.updated_at,
    )


def _upsert_encrypted_cliente(
    db: Session,
    *,
    integrador_id: str,
    nome: str,
    cpf_cnpj: str,
    telefone: str,
    email: str,
    endereco_completo: str,
) -> Cliente:
    """
    Cria ou reaproveita um registro na tabela `clientes` usando o índice cego HMAC-SHA256
    (cpf_cnpj_hash), gravando todos os campos sensíveis criptografados com Fernet.
    """
    doc_hash = hash_cpf_cnpj(cpf_cnpj)
    cliente: Cliente | None = None
    if doc_hash:
        cliente = db.execute(
            select(Cliente).where(
                Cliente.integrador_id == integrador_id,
                Cliente.cpf_cnpj_hash == doc_hash,
                Cliente.anonimizado_lgpd.is_(False),
            )
        ).scalar_one_or_none()

    if cliente is None:
        cliente = Cliente(
            integrador_id=integrador_id,
            nome=nome.strip(),
        )
        cliente.set_sensitive_data(
            cpf_cnpj=cpf_cnpj,
            telefone=telefone,
            email=email,
            endereco_completo=endereco_completo,
        )
        db.add(cliente)
        db.flush()
    else:
        cliente.nome = nome.strip()
        cliente.set_sensitive_data(
            cpf_cnpj=cpf_cnpj or None,
            telefone=telefone if telefone else None,
            email=email if email else None,
            endereco_completo=endereco_completo or None,
        )
    return cliente


@router.get("/dashboard/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    db: DB,
    ctx: Tenant,
) -> DashboardSummaryResponse:
    """Retorna métricas consolidadas estritamente isoladas ao integrador autenticado."""
    projects = (
        db.execute(
            select(Project)
            .options(
                selectinload(Project.attachments),
                selectinload(Project.cliente),
                joinedload(Project.acompanhamento).load_only(
                    ProjetoAcompanhamento.etapa_atual,
                    ProjetoAcompanhamento.data_instalacao,
                    ProjetoAcompanhamento.pagamento,
                    ProjetoAcompanhamento.data_pagamento,
                ),
            )
            .where(Project.integrador_id == ctx.integrador_id)
            .order_by(desc(Project.created_at))
        )
        .scalars()
        .all()
    )
    profile = db.execute(
        select(TechnicalProfile).where(TechnicalProfile.integrador_id == ctx.integrador_id)
    ).scalar_one_or_none()

    total_projects = len(projects)
    total_power_kwp = round(sum(p.system_power_kwp for p in projects), 2)
    total_modules = sum(p.module_count for p in projects)
    total_monthly_savings = round(sum(p.estimated_monthly_savings_brl for p in projects), 2)
    total_annual_savings = round(sum(p.estimated_annual_savings_brl for p in projects), 2)
    avg_kwp = round(total_power_kwp / total_projects, 2) if total_projects else 0.0

    return DashboardSummaryResponse(
        total_projects=total_projects,
        total_power_kwp=total_power_kwp,
        total_modules=total_modules,
        total_monthly_savings_brl=total_monthly_savings,
        total_annual_savings_brl=total_annual_savings,
        average_system_kwp=avg_kwp,
        profile_complete=_is_profile_complete(profile),
        profile_company_name=profile.company_name if profile and profile.company_name else ctx.integrador_nome,
        profile_engineer_name=profile.engineer_name if profile and profile.engineer_name else ctx.usuario_nome,
        recent_projects=[_serialize_project(p) for p in projects[:6]],
        monthly_financials=monthly_financials(projects, today=date.today()),
    )


@router.get("", response_model=list[ProjectListItem])
def list_projects(
    db: DB,
    ctx: Tenant,
    search: str | None = Query(default=None, description="Filtrar por cliente, CPF/CNPJ, código ou endereço"),
    utility: str | None = Query(default=None, description="Filtrar por concessionária"),
    etapa: str | None = Query(default=None, description="Filtrar pela etapa atual do CRM"),
) -> list[ProjectListItem]:
    """Lista apenas os projetos pertencentes ao integrador_id autenticado."""
    stmt = (
        select(Project)
        .outerjoin(Project.acompanhamento)
        .options(
            selectinload(Project.attachments).load_only(ProjectAttachment.id),
            *([selectinload(Project.cliente)] if search else []),
            contains_eager(Project.acompanhamento).load_only(
                ProjetoAcompanhamento.etapa_atual, ProjetoAcompanhamento.data_instalacao
            ),
        )
        .where(Project.integrador_id == ctx.integrador_id)
        .order_by(desc(Project.created_at))
    )
    if etapa and etapa != "ALL":
        stmt = stmt.where(ProjetoAcompanhamento.etapa_atual == etapa.strip())
    if utility and utility != "ALL":
        canonical_key = resolve_utility_key(utility)
        matching_keys = {utility, canonical_key}
        for alias, target in LEGACY_UTILITY_ALIASES.items():
            if target == canonical_key:
                matching_keys.add(alias)
        stmt = stmt.where(Project.utility_company.in_(matching_keys))

    projects = db.execute(stmt).scalars().all()
    if search:
        term = search.strip().lower()
        doc_hash = hash_cpf_cnpj(search)
        projects = [
            p
            for p in projects
            if term in p.client_name.lower()
            or term in p.code.lower()
            or term in p.installation_address.lower()
            or term in p.client_document.lower()
            or (doc_hash and p.cliente is not None and p.cliente.cpf_cnpj_hash == doc_hash)
        ]
    return [
        ProjectListItem(**_project_card(p).model_dump(), attachment_count=len(p.attachments))
        for p in projects
    ]


@router.post("/location/preview")
def location_preview(payload: Preview, ctx: Tenant, response: Response):
    response.headers["Cache-Control"] = "private, no-store"
    return preview(payload)


def _append_attachment(project: Project, ctx: CurrentIntegradorContext, att, final_key: str) -> None:
    project.attachments.append(
        ProjectAttachment(
            integrador_id=ctx.integrador_id,
            category=att.category,
            original_filename=att.original_filename,
            stored_filename=att.stored_filename,
            content_type=att.content_type,
            file_size=att.file_size,
            storage_provider=att.storage_provider or "local_private",
            storage_key=final_key,
            file_url=f"/api/v1/storage/asset?key={quote(final_key, safe='')}",
        )
    )


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: str,
    response: Response,
    db: DB,
    ctx: Tenant,
) -> ProjectResponse:
    project = get_owned_project_or_403(db, project_id, ctx)
    serialized = _serialize_project(project, db=db)
    set_version_headers(response, project)
    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="VIEW_SENSITIVE_DATA",
        entidade="projeto",
        entidade_id=project.id,
        ip=ctx.client_ip,
        detalhes={"project_code": project.code},
    )
    return serialized


def validated_utility(value: str) -> str:
    from app.services.utility_modules import BY_CODE, REVIEW_REQUIRED
    if requires_utility_review(value):
        raise HTTPException(422, REVIEW_REQUIRED)
    return BY_CODE.get(value.strip().upper(), value.strip())


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    response: Response,
    db: DB,
    ctx: Tenant,
    x_declaracao: Literal["dados-cliente-v1"] = Header(...),
) -> ProjectResponse:
    """Cria um novo projeto isolado ao integrador, criptografando dados LGPD do cliente e promovendo arquivos para o caminho definitivo."""
    return create_in_transaction(payload, response, db, ctx, x_declaracao)


def create_in_transaction(
    payload: ProjectCreate, response: Response, db: Session, ctx: CurrentIntegradorContext,
    x_declaracao: Literal["dados-cliente-v1"], *, restore_client: Cliente | None = None,
) -> ProjectResponse:
    """Na restauração o chamador confirma o lote inteiro, sem alterar o cliente existente."""
    if restore_client is not None and (
        restore_client.integrador_id != ctx.integrador_id or restore_client.anonimizado_lgpd
        or payload.attachments or payload.kit
    ):
        raise HTTPException(422, "Referência inválida para restauração.")
    from app.services.invoice_merge import validate_creation
    validate_creation(payload, ctx)
    from app.services.quota_service import enforce_project_quota, get_plan_quota, sample_denial

    payload.utility_company = validated_utility(payload.utility_company)
    require_available(db, payload.utility_company)
    project_id = str(uuid.uuid4())

    prepared_attachments: list[tuple[object, str, str]] = []
    for att in payload.attachments:
        draft_key = att.storage_key or extract_storage_key_from_ref(att.file_url) or ""
        target_key = build_tenant_storage_key(
            integrador_id=ctx.integrador_id,
            projeto_id=project_id,
            tipo_documento=att.category,
            stored_filename=att.stored_filename,
        )
        if draft_key and draft_key != target_key:
            validate_tenant_storage_key(draft_key, ctx.integrador_id)
        prepared_attachments.append((att, draft_key, target_key))

    promoted_pairs: list[tuple[str, str]] = []
    final_keys_by_idx: dict[int, str] = {}
    if prepared_attachments:
        # Pré-cheque rápido sem segurar lock durante I/O remoto de promoção.
        quota = get_plan_quota(ctx.plano)
        current_projects = int(
            db.scalar(select(func.count(Project.id)).where(Project.integrador_id == ctx.integrador_id)) or 0
        )
        if current_projects >= quota.max_projects:
            try:
                enforce_project_quota(db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id, plano=ctx.plano)
            except HTTPException:
                sample_denial(db, ctx.integrador_id, ctx.usuario_id, "project_create")
                db.commit()
                raise
        if db.in_transaction():
            db.rollback()
        try:
            for idx, (att, draft_key, target_key) in enumerate(prepared_attachments):
                final_key = promote_draft_storage_key(
                    db=None,
                    current_key=draft_key,
                    integrador_id=ctx.integrador_id,
                    projeto_id=project_id,
                    tipo_documento=att.category,
                    stored_filename=att.stored_filename,
                    content_type=att.content_type,
                )
                final_keys_by_idx[idx] = final_key
                if draft_key and final_key != draft_key:
                    promoted_pairs.append((final_key, draft_key))
        except Exception:
            for final_k, draft_k in reversed(promoted_pairs):
                revert_promoted_storage_key(
                    promoted_key=final_k,
                    draft_key=draft_k,
                    integrador_id=ctx.integrador_id,
                )
            raise

    quota_denied_committed = False
    try:
        try:
            enforce_project_quota(db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id, plano=ctx.plano)
        except HTTPException:
            if restore_client is not None:
                raise
            # Só a amostra de bloqueio é persistida.
            sample_denial(db, ctx.integrador_id, ctx.usuario_id, "project_create")
            db.commit()
            quota_denied_committed = True
            raise

        kit = get_owned_kit(db, ctx.integrador_id, payload.kit.id, payload.kit.versao) if payload.kit else None
        sizing = calculate_quick_sizing(
            QuickSizingRequest(
                utility_company=payload.utility_company,
                connection_type=payload.connection_type,
                tariff_brl_kwh=payload.tariff_brl_kwh,
                consumption_history=payload.consumption_history,
                module_power_wp=payload.module_power_wp,
                performance_ratio=payload.performance_ratio,
                cable_distance_m=payload.cable_distance_m,
                dc_cable_distance_m=payload.dc_cable_distance_m,
                min_ambient_temp_c=payload.min_ambient_temp_c,
                structure_type=payload.structure_type,
                module_doc_id=payload.module_doc_id,
                inverter_doc_id=payload.inverter_doc_id,
                module_count_override=payload.module_count_override,
                inverter_quantity=payload.inverter_quantity,
            ),
            db=db,
            integrador_id=ctx.integrador_id,
            daily_hsp=irradiation.reference(payload.installation_address, payload.utility_company)["hsp"],
            for_bom=bool(kit),
        )

        profile = db.execute(
            select(TechnicalProfile).where(TechnicalProfile.integrador_id == ctx.integrador_id)
        ).scalar_one_or_none()

        cliente = restore_client or _upsert_encrypted_cliente(
            db,
            integrador_id=ctx.integrador_id,
            nome=payload.client_name,
            cpf_cnpj=payload.client_document,
            telefone=payload.client_phone,
            email=payload.client_email,
            endereco_completo=(
                payload.location.mailing
                if payload.location and "mailing" in payload.location.model_fields_set
                else None
            )
            or payload.installation_address,
        )

        initial_homologation_cfg: dict = {
            "study_defaults": [
                key for key, source in (("ac_cable_distance_m", "cable_distance_m"),
                                        ("dc_cable_distance_m", "dc_cable_distance_m"),
                                        ("min_ambient_temp_c", "min_ambient_temp_c"))
                if source not in payload.model_fields_set
            ],
            "dc_cable_distance_m": sizing.dc_cable_distance_m,
            "ac_cable_distance_m": sizing.ac_cable_distance_m,
            "min_ambient_temp_c": sizing.min_ambient_temp_c,
        }
        if sizing.selected_module_doc_id:
            initial_homologation_cfg["module_doc_id"] = sizing.selected_module_doc_id
        if sizing.selected_inverter_doc_id:
            initial_homologation_cfg["inverter_doc_id"] = sizing.selected_inverter_doc_id

        project = Project(
            id=project_id,
            integrador_id=ctx.integrador_id,
            cliente_id=cliente.id,
            code=_generate_project_code(db),
            status="dimensionado",
            technical_profile_id=profile.id if profile else None,
            client_name=payload.client_name.strip(),
            client_document=payload.client_document.strip(),
            installation_address=payload.installation_address.strip(),
            utility_company=payload.utility_company,
            connection_type=payload.connection_type,
            tariff_brl_kwh=payload.tariff_brl_kwh,
            consumption_history=[item.model_dump() for item in payload.consumption_history],
            average_consumption_kwh=sizing.average_consumption_kwh,
            module_power_wp=sizing.module_power_wp,
            system_power_kwp=sizing.system_power_kwp,
            module_count=sizing.module_count,
            inverter_model=sizing.inverter_model,
            inverter_power_kw=sizing.inverter_power_kw,
            breaker_rating_a=sizing.breaker_rating_a,
            ac_cable_section_mm2=sizing.ac_cable_section_mm2,
            dc_cable_section_mm2=sizing.dc_cable_section_mm2,
            estimated_monthly_generation_kwh=sizing.estimated_monthly_generation_kwh,
            estimated_monthly_savings_brl=sizing.estimated_monthly_savings_brl,
            estimated_annual_savings_brl=sizing.estimated_annual_savings_brl,
            sizing_details=sizing.model_dump(),
            homologation_config=initial_homologation_cfg,
            notes=payload.notes.strip() if payload.notes else None,
        )

        if kit and payload.kit:
            apply_configuration(db, project, kit_configuration(kit, project, payload.kit.precos))
            if preview_revision(project.sizing_details) != payload.kit.revisao:
                raise HTTPException(409, "O dimensionamento ou os preços mudaram. Confira a prévia atualizada.")

        if payload.location:
            save_site(project, payload.location, ctx.usuario_id)
        from app.services.canonical_source import apply_canonical_update

        cls_prov = (payload.field_provenance or {}).get("consumer_class")
        cls_from_invoice = bool(cls_prov and cls_prov.origem == "fatura")
        apply_canonical_update(
            project,
            {
                "uc_number": payload.uc_number
                or (
                    payload.location.uc
                    if payload.location and "uc" in payload.location.model_fields_set
                    else None
                ),
                "consumer_class": payload.consumer_class,
                "subgroup": payload.subgroup if payload.subgroup is not None else ("" if cls_from_invoice else None),
                "grid_voltage": payload.grid_voltage,
                "reference_month": payload.reference_month,
                "mailing_address": payload.mailing_address
                or (
                    payload.location.mailing
                    if payload.location and "mailing" in payload.location.model_fields_set
                    else None
                ),
                "installation_address_structured": payload.installation_address_structured,
                "mailing_address_structured": payload.mailing_address_structured,
                "contacts": {
                    k: v
                    for k, v in (("phone", payload.client_phone), ("email", payload.client_email))
                    if (v or "").strip()
                } or None,
            },
            allow_legacy_class=not (cls_from_invoice and not (payload.subgroup or "").strip()),
        )
        refresh_energy(project)
        from app.services.engineering_engine import sync_project_engineering_result

        if payload.field_provenance:
            from app.services.invoice_merge import _read_current_values, _values_equal
            current = _read_current_values(project)
            apply_canonical_update(project, {"provenance_v1": {
                k: v for k, v in payload.field_provenance.items()
                if v.estado != "bloqueado" and _values_equal(k, current.get(k), v.valor)
            }})
        sync_project_engineering_result(project, db=db)
        for idx, (att, _draft_key, target_key) in enumerate(prepared_attachments):
            _append_attachment(project, ctx, att, final_keys_by_idx.get(idx, target_key))

        db.add(project)
        project.updated_by = ctx.usuario_id
        project.last_saved_section = "cliente_uc"
        db.flush()
        # O contexto RLS vale até o commit. Leia o projeto e grave a auditoria na mesma transação.
        response_data = _serialize_project(project, db=db)

        record_audit_log(
            db,
            integrador_id=ctx.integrador_id,
            usuario_id=ctx.usuario_id,
            acao="CREATE_PROJECT",
            commit=False,
            entidade="projeto",
            entidade_id=project.id,
            ip=ctx.client_ip,
            detalhes={
                "declaracao": x_declaracao,
                "project_code": project.code,
                "cliente_id": cliente.id,
                "system_power_kwp": project.system_power_kwp,
                "attachments_count": len(project.attachments),
            },
        )
        if restore_client is None:
            db.commit()
        set_version_headers(response, project)
        return response_data
    except Exception:
        if not quota_denied_committed and db.in_transaction():
            db.rollback()
        for final_k, draft_k in reversed(promoted_pairs):
            revert_promoted_storage_key(
                promoted_key=final_k,
                draft_key=draft_k,
                integrador_id=ctx.integrador_id,
            )
        raise


def _read_project_conflict_values(project: Project, fields: list[str]) -> dict[str, Any]:
    site = read_site(project)
    cliente = project.cliente
    hom = project.homologation_config or {}
    mapping: dict[str, Any] = {
        "client_name": project.client_name,
        "client_document": project.client_document,
        "client_phone": cliente.decrypted_telefone if cliente else "",
        "client_email": cliente.decrypted_email if cliente else "",
        "installation_address": project.installation_address,
        "utility_company": project.utility_company or "",
        "connection_type": project.connection_type,
        "tariff_brl_kwh": project.tariff_brl_kwh,
        "module_power_wp": project.module_power_wp,
        "module_count_override": project.module_count,
        "inverter_doc_id": hom.get("inverter_doc_id"),
        "module_doc_id": hom.get("module_doc_id"),
        "uc_number": getattr(project, "uc_number", "") or hom.get("uc_number") or "",
        "consumer_class": getattr(project, "consumer_class", "") or hom.get("consumer_class") or "",
        "subgroup": getattr(project, "subgroup", "") or hom.get("subgroup") or "",
        "grid_voltage": getattr(project, "grid_voltage", "") or hom.get("grid_voltage") or "",
        "status": project.status,
        "notes": project.notes or "",
        "location.mailing": site.get("mailing"),
        "location.uc": site.get("uc") or "",
        "bom": (project.sizing_details or {}).get("bom", {}).get("config") if (project.sizing_details or {}).get("bom") else None,
        "irradiation": hom.get(irradiation.KEY),
    }
    return {f: mapping[f] for f in fields if f in mapping}


def _requested_project_fields(payload: ProjectUpdate) -> list[str]:
    transport = {"versao_base", "mutation_id", "draft_mode"}
    fields: list[str] = []
    for key in payload.model_fields_set:
        if key in transport:
            continue
        if key == "location" and payload.location is not None:
            if "mailing" in payload.location.model_fields_set:
                fields.append("location.mailing")
            if "uc" in payload.location.model_fields_set:
                fields.append("location.uc")
            if payload.location.points:
                fields.append("location.points")
        else:
            fields.append(key)
    return sorted(set(fields))


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: str,
    payload: ProjectUpdate,
    request: Request,
    response: Response,
    db: DB,
    ctx: Tenant,
) -> ProjectResponse:
    cc = extract_concurrency_context(
        request,
        body_versao_base=payload.versao_base,
        body_mutation_id=payload.mutation_id,
        body_draft_mode=payload.draft_mode,
    )
    sizing_override_fields = {
        "bom",
        "module_doc_id",
        "inverter_doc_id",
        "module_power_wp",
        "module_count_override",
        "inverter_quantity",
        "performance_ratio",
        "cable_distance_m",
        "dc_cable_distance_m",
        "min_ambient_temp_c",
        "structure_type",
        "consumption_history",
    }
    requested_fields = _requested_project_fields(payload)
    section = "equipamentos" if any(f in sizing_override_fields for f in requested_fields) else "cliente_uc"
    payload_sha = compute_payload_sha256(
        section,
        payload.model_dump(exclude_unset=True, exclude={"versao_base", "mutation_id"}, mode="json"),
    )

    promo_id: str | None = None
    draft_key = ""
    final_key = ""
    if payload.invoice:
        inv = payload.invoice
        draft_key = inv.storage_key or extract_storage_key_from_ref(inv.file_url) or ""
        target_key = build_tenant_storage_key(
            integrador_id=ctx.integrador_id,
            projeto_id=project_id,
            tipo_documento=inv.category,
            stored_filename=inv.stored_filename,
        )

        def _precheck_invoice(proj: Project) -> None:
            if proj.anonimizado_lgpd or inv.category != "invoice":
                raise HTTPException(422, "Não foi possível anexar esta fatura.")
            expected = build_tenant_storage_key(
                integrador_id=ctx.integrador_id,
                projeto_id="rascunho",
                tipo_documento="invoice",
                stored_filename=inv.stored_filename,
            )
            if inv.storage_key != expected:
                raise HTTPException(403, "Selecione uma fatura enviada por este integrador.")
            if payload.utility_company is not None:
                require_available(db, validated_utility(payload.utility_company))
            replay = precheck_version_only(
                db,
                proj,
                ctx,
                cc=cc,
                section=section,
                requested_fields=requested_fields,
                payload_sha256=payload_sha,
            )
            if replay is not None:
                raise HTTPException(status_code=200, detail="REPLAY")

        # Fase 1: validações e reserva sob lock curto (sem lock_budget e sem I/O remoto).
        try:
            promo_id = reserve_project_draft_promotion(
                db,
                project_id=project_id,
                ctx=ctx,
                draft_key=draft_key,
                target_key=target_key,
                precheck_fn=_precheck_invoice,
            )
        except HTTPException as exc:
            if exc.status_code == 200 and exc.detail == "REPLAY":
                existing = get_owned_project_or_403(db, project_id, ctx)
                set_version_headers(response, existing, replayed=True)
                return _serialize_project(existing, db=db)
            raise
        final_key = target_key
        # Fase 2: promoção física fora de qualquer transação/lock de banco.
        if promo_id:
            try:
                final_key = promote_draft_storage_key(
                    db=None,
                    current_key=draft_key,
                    integrador_id=ctx.integrador_id,
                    projeto_id=project_id,
                    tipo_documento=inv.category,
                    stored_filename=inv.stored_filename,
                    content_type=inv.content_type,
                )
            except Exception:
                clear_project_draft_promotion(db, project_id=project_id, ctx=ctx, promo_id=promo_id)
                raise

    # Fase 3: reconferência e commit sob lock curto.
    utility_changed = False
    try:
        db.expire_all()
        project = get_owned_project_or_403(db, project_id, ctx, lock=True)
        replay = check_concurrency_or_replay(
            db,
            project,
            ctx,
            cc=cc,
            section=section,
            requested_fields=requested_fields,
            payload_sha256=payload_sha,
            current_field_reader=_read_project_conflict_values,
        )
        if replay is not None:
            if promo_id:
                revert_promoted_storage_key(promoted_key=final_key, draft_key=draft_key, integrador_id=ctx.integrador_id)
                clear_project_draft_promotion(db, project_id=project_id, ctx=ctx, promo_id=promo_id)
            set_version_headers(response, project, replayed=True)
            return _serialize_project(project, db=db)

        before_conflict_vals = _read_project_conflict_values(project, requested_fields)
        if promo_id:
            release_reservation_in_project(project, promo_id)
        from app.services.invoice_merge import _read_current_values, record_manual_changes
        before = _read_current_values(project)
        previous_address = project.installation_address

        recalculate = False
        changed_connection = payload.connection_type is not None and payload.connection_type != project.connection_type
        if ((payload.installation_address is not None and payload.installation_address.strip() != project.installation_address)
                or changed_connection
                or (payload.utility_company is not None and validated_utility(payload.utility_company) != project.utility_company)):
            cfg = dict(project.homologation_config or {})
            # Preserva o rascunho. Outra entrada exige nova conferência e vínculo do RT.
            if cfg.get("site_survey"):
                cfg["site_survey"] = dict(cfg["site_survey"], uc="", latitude="", longitude="", overhead=False)
            cfg.pop("ac_spd_side", None)
            if changed_connection:
                cfg.pop("include_trifilar", None)
                cfg.pop("mono_fv_single_pole", None)
                cfg.pop("inverter_phases", None)
            project.homologation_config = cfg
        if payload.client_name is not None:
            project.client_name = payload.client_name.strip()
        if payload.client_document is not None:
            project.client_document = payload.client_document.strip()
        if payload.installation_address is not None:
            project.installation_address = payload.installation_address.strip()
        if payload.location:
            if cc.draft_mode and len(project.installation_address.strip()) < 5:
                invalidate(project)
                cfg_loc = dict(project.homologation_config or {})
                site_cur = read_site(project)
                cfg_loc[KEY] = {
                    **site_cur,
                    "address": project.installation_address.strip(),
                    # Save parcial: ausente preserva, presente (mesmo vazio) vale.
                    "mailing": payload.location.mailing
                    if "mailing" in payload.location.model_fields_set
                    else site_cur.get("mailing"),
                    "uc": payload.location.uc
                    if "uc" in payload.location.model_fields_set
                    else site_cur.get("uc", ""),
                    "points": {},
                }
                project.homologation_config = cfg_loc
            else:
                save_site(project, payload.location, ctx.usuario_id, previous_address)
        elif project.installation_address != previous_address:
            invalidate(project)
        if payload.invoice:
            if project.anonimizado_lgpd or payload.invoice.category != "invoice":
                raise HTTPException(422, "Não foi possível anexar esta fatura.")
            expected = build_tenant_storage_key(
                integrador_id=ctx.integrador_id,
                projeto_id="rascunho",
                tipo_documento="invoice",
                stored_filename=payload.invoice.stored_filename,
            )
            if payload.invoice.storage_key != expected:
                raise HTTPException(403, "Selecione uma fatura enviada por este integrador.")
            existing_keys = {a.storage_key for a in project.attachments}
            if final_key and final_key not in existing_keys and draft_key not in existing_keys:
                _append_attachment(project, ctx, payload.invoice, final_key)
        if payload.status is not None:
            project.status = payload.status.strip()
        if payload.notes is not None:
            project.notes = payload.notes.strip()

        if project.cliente is not None:
            if payload.client_name is not None:
                project.cliente.nome = payload.client_name.strip()
            project.cliente.set_sensitive_data(
                cpf_cnpj=payload.client_document,
                telefone=payload.client_phone,
                email=payload.client_email,
                endereco_completo=(
                    (payload.location.mailing or project.installation_address)
                    if "mailing" in payload.location.model_fields_set
                    else project.installation_address
                )
                if payload.location
                else project.installation_address,
            )
        # UC só entra se enviada de fato: location parcial sem uc (default "")
        # não pode apagar a UC canônica; uc presente e vazia limpa explicitamente.
        location_uc_sent = bool(payload.location and "uc" in payload.location.model_fields_set)
        if any(
            val is not None
            for val in (
                payload.uc_number,
                payload.consumer_class,
                payload.subgroup,
                payload.grid_voltage,
                payload.client_phone,
                payload.client_email,
                payload.location.uc if location_uc_sent else None,
            )
        ):
            from app.services.canonical_source import apply_canonical_update

            apply_canonical_update(
                project,
                {
                    "uc_number": payload.uc_number
                    if payload.uc_number is not None
                    else (payload.location.uc if location_uc_sent else None),
                    "consumer_class": payload.consumer_class,
                    "subgroup": payload.subgroup,
                    "grid_voltage": payload.grid_voltage,
                    "contacts": {"phone": payload.client_phone, "email": payload.client_email},
                },
            )

        old_utility = project.utility_company or ""
        if payload.utility_company is not None:
            utility = validated_utility(payload.utility_company)
            require_available(db, utility)
            if utility != project.utility_company and (project.homologation_config or {}).get("official_forms"):
                # Uma troca de área exige nova conferência de declarações e beneficiárias.
                cfg = dict(project.homologation_config)
                cfg.pop("official_forms")
                cfg["credit_allocations"] = [{k: v for k, v in row.items() if k != "document"}
                                             for row in cfg.get("credit_allocations", [])]
                project.homologation_config = cfg
            project.utility_company = utility
            recalculate = True
        if payload.connection_type is not None:
            project.connection_type = payload.connection_type
            recalculate = True
        if payload.tariff_brl_kwh is not None:
            # Tarifa não é dado de placa. Uma atualização comercial preserva o arranjo e a cotação.
            project.tariff_brl_kwh = payload.tariff_brl_kwh
        if payload.module_power_wp is not None:
            project.module_power_wp = payload.module_power_wp
            recalculate = True
        if payload.consumption_history is not None:
            project.consumption_history = [item.model_dump() for item in payload.consumption_history]
            recalculate = True

        sizing_override_fields = {
            "module_doc_id",
            "inverter_doc_id",
            "module_count_override",
            "inverter_quantity",
            "performance_ratio",
            "cable_distance_m",
            "dc_cable_distance_m",
            "min_ambient_temp_c",
            "structure_type",
        }
        if any(f in payload.model_fields_set for f in sizing_override_fields):
            recalculate = True

        if payload.irradiation:
            if project.anonimizado_lgpd:
                raise HTTPException(422, "Projeto anonimizado.")
            irradiation.select_source(project, payload.irradiation)
        prior = (project.sizing_details or {}).get("bom")
        if payload.bom is not None:
            prior_id = (prior or {}).get("config", {}).get("kit_id")
            if payload.bom.kit_id and payload.bom.kit_id != prior_id:
                get_owned_kit(db, ctx.integrador_id, payload.bom.kit_id)
            apply_configuration(db, project, payload.bom)
        elif recalculate and prior:
            config = Configuration.model_validate(prior["config"])
            for field in ("module_doc_id", "inverter_doc_id"):
                if field in payload.model_fields_set:
                    if getattr(config, field) != getattr(payload, field):
                        config.kit_id = None
                    setattr(config, field, getattr(payload, field))
            for field, name, multiplier in [
                ("module_count_override", "modules", 1), ("inverter_quantity", "units", 1),
                ("performance_ratio", "pr", 100), ("cable_distance_m", "ac_distance", 1),
                ("dc_cable_distance_m", "dc_distance", 2), ("min_ambient_temp_c", "min_temp", 1),
                ("structure_type", "roof", 1),
            ]:
                if field in payload.model_fields_set:
                    value = getattr(payload, field)
                    if value is None:
                        config.values.pop(name, None)
                    else:
                        config.values[name] = value * multiplier
            apply_configuration(db, project, Configuration.model_validate(config.model_dump(exclude_unset=True)))
        elif recalculate:
            prev_sizing = project.sizing_details or {}
            history_items = [MonthlyConsumptionItem(**item) for item in project.consumption_history]

            effective_mod_doc_id = (
                payload.module_doc_id
                if "module_doc_id" in payload.model_fields_set
                else None if payload.module_power_wp is not None and payload.module_power_wp != prev_sizing.get("module_power_wp")
                else prev_sizing.get("selected_module_doc_id")
            )
            effective_inv_doc_id = (
                payload.inverter_doc_id
                if "inverter_doc_id" in payload.model_fields_set
                else prev_sizing.get("selected_inverter_doc_id")
            )
            effective_mod_count = (
                payload.module_count_override
                if "module_count_override" in payload.model_fields_set
                else project.module_count
            )
            effective_inv_qty = (
                payload.inverter_quantity
                if "inverter_quantity" in payload.model_fields_set
                else prev_sizing.get("inverter_quantity")
            )
            effective_pr = (
                payload.performance_ratio
                if payload.performance_ratio is not None
                else float(prev_sizing.get("performance_ratio") or 0.78)
            )
            effective_ac_dist = (
                payload.cable_distance_m
                if payload.cable_distance_m is not None
                else float(prev_sizing.get("ac_cable_distance_m") or 15.0)
            )
            effective_dc_dist = (
                payload.dc_cable_distance_m
                if payload.dc_cable_distance_m is not None
                else float(prev_sizing.get("dc_cable_distance_m") or 12.0)
            )
            effective_min_temp = (
                payload.min_ambient_temp_c
                if payload.min_ambient_temp_c is not None
                else float(prev_sizing.get("min_ambient_temp_c", 5.0))
            )
            effective_structure = (
                payload.structure_type
                if payload.structure_type is not None
                else str(prev_sizing.get("structure_type") or "Telhado Cerâmico")
            )

            sizing = calculate_quick_sizing(
                QuickSizingRequest(
                    utility_company=project.utility_company,  # type: ignore[arg-type]
                    connection_type=project.connection_type,  # type: ignore[arg-type]
                    tariff_brl_kwh=project.tariff_brl_kwh,
                    consumption_history=history_items,
                    module_power_wp=project.module_power_wp,
                    performance_ratio=effective_pr,
                    cable_distance_m=effective_ac_dist,
                    dc_cable_distance_m=effective_dc_dist,
                    min_ambient_temp_c=effective_min_temp,
                    structure_type=effective_structure,
                    module_doc_id=effective_mod_doc_id,
                    inverter_doc_id=effective_inv_doc_id,
                    module_count_override=effective_mod_count,
                    inverter_quantity=effective_inv_qty,
                ),
                db=db,
                integrador_id=ctx.integrador_id,
                daily_hsp=irradiation.project_profile(project)["hsp"],
            )
            project.module_power_wp = sizing.module_power_wp
            project.average_consumption_kwh = sizing.average_consumption_kwh
            project.system_power_kwp = sizing.system_power_kwp
            project.module_count = sizing.module_count
            project.inverter_model = sizing.inverter_model
            project.inverter_power_kw = sizing.inverter_power_kw
            project.breaker_rating_a = sizing.breaker_rating_a
            project.ac_cable_section_mm2 = sizing.ac_cable_section_mm2
            project.dc_cable_section_mm2 = sizing.dc_cable_section_mm2
            project.estimated_monthly_generation_kwh = sizing.estimated_monthly_generation_kwh
            project.estimated_monthly_savings_brl = sizing.estimated_monthly_savings_brl
            project.estimated_annual_savings_brl = sizing.estimated_annual_savings_brl
            project.sizing_details = sizing.model_dump()

            # Mantém Dossiê de Homologação automaticamente sincronizado com os datasheets escolhidos
            hom_cfg = dict(project.homologation_config or {})
            if sizing.selected_module_doc_id:
                hom_cfg["module_doc_id"] = sizing.selected_module_doc_id
            if sizing.selected_inverter_doc_id:
                hom_cfg["inverter_doc_id"] = sizing.selected_inverter_doc_id
            hom_cfg["dc_cable_distance_m"] = sizing.dc_cable_distance_m
            hom_cfg["ac_cable_distance_m"] = sizing.ac_cable_distance_m
            hom_cfg["min_ambient_temp_c"] = sizing.min_ambient_temp_c
            hom_cfg["study_defaults"] = [
                key for key in hom_cfg.get("study_defaults", [])
                if getattr(payload, "cable_distance_m" if key == "ac_cable_distance_m" else key, None) is None
            ]
            project.homologation_config = hom_cfg

        if (recalculate or payload.tariff_brl_kwh is not None or payload.irradiation
                or payload.location or previous_address != project.installation_address):
            refresh_energy(project)
        utility_changed = bool(payload.utility_company is not None and old_utility != (project.utility_company or ""))
        if utility_changed:
            handle_utility_switch(project, old_utility, project.utility_company or "", db=db, ctx=ctx)

        from app.services.engineering_engine import sync_project_engineering_result

        record_manual_changes(project, before, ctx.usuario_id)
        sync_project_engineering_result(project, db=db)
        after_conflict_vals = _read_project_conflict_values(project, requested_fields)
        changed_fields = [
            f
            for f in requested_fields
            if f not in before_conflict_vals or before_conflict_vals.get(f) != after_conflict_vals.get(f)
        ] or requested_fields
        finalize_project_mutation(
            db,
            project,
            ctx,
            cc=cc,
            section=section,
            changed_fields=changed_fields,
            payload_sha256=payload_sha,
            current_field_reader=_read_project_conflict_values,
        )
        serialized = _serialize_project(project, db=db)
        record_audit_log(
            db,
            integrador_id=ctx.integrador_id,
            usuario_id=ctx.usuario_id,
            acao="UPDATE_PROJECT",
            commit=False,
            entidade="projeto",
            entidade_id=project.id,
            ip=ctx.client_ip,
        )
        db.commit()
    except Exception:
        db.rollback()
        if promo_id:
            revert_promoted_storage_key(
                promoted_key=final_key,
                draft_key=draft_key,
                integrador_id=ctx.integrador_id,
            )
            clear_project_draft_promotion(db, project_id=project_id, ctx=ctx, promo_id=promo_id)
        raise
    if utility_changed:
        from app.services.attachment_retention import drain_project_pending_purges
        from app.services.utility_modules.neo_gd import retention

        drain_project_pending_purges(db, ctx, project.id, delete_fn=retention.delete_private_file)
    set_version_headers(response, project)
    return serialized


@router.post("/{project_id}/duplicate", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def duplicate_project(
    project_id: str,
    response: Response,
    db: DB,
    ctx: Tenant,
    payload: ProjectDuplicate | None = None,
    x_declaracao: Literal["dados-cliente-v1"] | None = Header(default=None),
) -> ProjectResponse:
    """Um novo cliente e um rascunho independente. Sem corpo, atende ao fluxo de conflito."""
    from app.services.quota_service import enforce_project_quota

    source = get_owned_project_or_403(db, project_id, ctx)
    if source.anonimizado_lgpd or (source.cliente and source.cliente.anonimizado_lgpd):
        raise HTTPException(422, "Não é possível duplicar um cadastro anonimizado.")
    if payload and not x_declaracao:
        raise HTTPException(422, "Confirme a declaração sobre os dados do novo cliente.")
    mode = payload.mode if payload else "project"
    name = payload.client_name if payload else ""
    consumption = payload.average_consumption_kwh if payload else None
    if mode == "client" and consumption is None:
        raise HTTPException(422, "Informe o consumo médio do novo cliente.")
    enforce_project_quota(db, integrador_id=ctx.integrador_id, usuario_id=ctx.usuario_id, plano=ctx.plano)

    # Reconstrói o estudo a partir de parâmetros explícitos. JSONs da origem podem
    # conter identidade, arquivos assinados, aceite, coordenadas e dados da fatura.
    equipment = {}
    if mode == "project":
        previous = source.sizing_details or {}
        equipment = {
            "module_power_wp": source.module_power_wp,
            "module_count_override": source.module_count or None,
            "module_doc_id": previous.get("selected_module_doc_id"),
            "inverter_doc_id": previous.get("selected_inverter_doc_id"),
            "inverter_quantity": previous.get("inverter_quantity"),
        }
    try:
        request = QuickSizingRequest(
            utility_company=source.utility_company,
            connection_type=source.connection_type,
            tariff_brl_kwh=source.tariff_brl_kwh,
            average_consumption_kwh=consumption or 0,
            **equipment,
        )
    except ValidationError as exc:
        raise HTTPException(422, "Revise os dados elétricos do projeto de origem.") from exc
    sizing = calculate_quick_sizing(request, db=db, integrador_id=ctx.integrador_id)
    cliente = Cliente(integrador_id=ctx.integrador_id, nome=name)
    clone = Project(
        integrador_id=ctx.integrador_id,
        cliente=cliente,
        technical_profile_id=source.technical_profile_id,
        code=_generate_project_code(db),
        status="rascunho",
        versao=1,
        updated_by=ctx.usuario_id,
        last_saved_section="duplicacao",
        last_saved_fields=[],
        client_name=name,
        utility_company=source.utility_company,
        connection_type=source.connection_type,
        consumer_class=source.consumer_class,
        subgroup=source.subgroup,
        grid_voltage=source.grid_voltage,
        tariff_brl_kwh=source.tariff_brl_kwh,
        consumption_history=[{"month": "Estimativa", "kwh": consumption, "origin": "estimado"}] if consumption else [],
        average_consumption_kwh=sizing.average_consumption_kwh,
        module_power_wp=sizing.module_power_wp,
        system_power_kwp=sizing.system_power_kwp,
        module_count=sizing.module_count,
        inverter_model=sizing.inverter_model,
        inverter_power_kw=sizing.inverter_power_kw,
        breaker_rating_a=sizing.breaker_rating_a,
        ac_cable_section_mm2=sizing.ac_cable_section_mm2,
        dc_cable_section_mm2=sizing.dc_cable_section_mm2,
        estimated_monthly_generation_kwh=sizing.estimated_monthly_generation_kwh,
        estimated_monthly_savings_brl=sizing.estimated_monthly_savings_brl,
        estimated_annual_savings_brl=sizing.estimated_annual_savings_brl,
        sizing_details=sizing.model_dump(),
    )
    db.add(clone)
    db.flush()
    serialized = _serialize_project(clone, db=db)
    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="DUPLICATE_PROJECT",
        commit=False,
        entidade="projeto",
        entidade_id=clone.id,
        ip=ctx.client_ip,
        detalhes={"source_project_id": source.id, "clone_code": clone.code, "mode": mode, "declaracao": x_declaracao},
    )
    db.commit()
    set_version_headers(response, clone)
    return serialized


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: str,
    db: DB,
    ctx: Tenant,
) -> None:
    from app.services.attachment_retention import collect_all_project_file_refs, enqueue_pending_purges

    project = get_owned_project_or_403(db, project_id, ctx, lock=False, for_deletion=True)
    code = project.code
    planned_refs = collect_all_project_file_refs(project)
    db.rollback()

    failed: list[dict[str, str]] = []
    for kind, ref in planned_refs:
        try:
            removed = delete_private_file(ref, missing_ok=True)
        except Exception:
            removed = False
        if not removed:
            failed.append({"storage_key": ref, "doc_kind": kind, "reason": "project_delete_failed"})

    project = get_owned_project_or_403(db, project_id, ctx, lock=True, for_deletion=True)
    if failed:
        enqueue_pending_purges(db, ctx, project, failed, reason="project_delete_failed")
        db.commit()
        raise HTTPException(
            503,
            "Não foi possível confirmar a exclusão de todos os arquivos. As referências foram preservadas para nova tentativa.",
        )

    attempted = {ref for _, ref in planned_refs}
    current_refs = collect_all_project_file_refs(project)
    if any(ref not in attempted for _, ref in current_refs):
        db.rollback()
        raise HTTPException(409, "Novos arquivos foram anexados durante a exclusão. Tente novamente.")

    db.execute(delete(ProjectReviewEvent).where(
        ProjectReviewEvent.integrador_id == ctx.integrador_id, ProjectReviewEvent.project_id == project.id,
    ))
    db.delete(project)
    db.commit()
    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="DELETE_PROJECT",
        entidade="projeto",
        entidade_id=project_id,
        ip=ctx.client_ip,
        detalhes={"project_code": code},
    )


@router.post("/location/context")
def location_context(point: Point, ctx: Tenant, response: Response):
    response.headers["Cache-Control"] = "private, no-store"
    return context(municipality(point.lat, point.lon), point.lat, point.lon)
