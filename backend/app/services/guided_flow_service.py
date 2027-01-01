"""Motor transversal do Fluxo Guiado Universal (etapas 1–7, aplicabilidade, stale e revisão final)."""
from __future__ import annotations

import hashlib
import html
import json
from uuid import uuid4
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException
from sqlalchemy.orm import Session
from weasyprint import HTML

from app.services.utility_modules import code_for, cpfl
from app.api.v1.profile import _is_profile_complete
from app.services import ess_review
from app.models.project import Project
from app.models.technical_profile import TechnicalProfile
from app.schemas.guided_flow import (
    AvisoTrocaConcessionaria,
    CampoResolvido,
    CoordenadasSirgasPayload,
    DocumentoAvaliado,
    EstadoFluxo,
    EtapaResumo,
    GuidedFlowResponse,
    GuidedFlowStateUpdate,
    InvalidationStatus,
    PendenciaItem,
    ProximaAcaoPayload,
    RevisaoFinalPayload,
    SubetapaAvaliada,
    UploadStatusItem,
)
from app.schemas.homologation import ENERGISA_ONLY_CONFIG_KEYS
from app.services.art_service import build_art_draft
from app.services.bt_entry import review_entry
from app.services.canonical_source import resolve_applicant_is_holder
from app.services.concessionarias_rules import get_concessionaria_rule, requires_utility_review
from app.services.homologation_service import evaluate_homologation_dossier
from app.services.location import Confirmation, SiteUpdate, confirmed, read_site, save_site
from app.services.normas_seed import utility_key_to_slug
from app.services.utility_modules import BY_SLUG, manifest_for, module_for
from app.services.utility_modules.cpfl_gd import CPFL_UPLOADS
from app.services.utility_modules.neo_gd import evidence as neo
from app.services.utility_modules.coordinates import format_sirgas_bundle
from app.services.utility_modules.manifest import (
    ManifestoModulo,
    avaliar_aplicabilidade,
    explicar_nao_aplicabilidade,
)

STEP_ORDER: tuple[tuple[str, int, str, str], ...] = (
    ("cliente_uc", 1, "Cliente e UC", "Fatura, titular, endereço, pino SIRGAS2000, distribuidora e padrão de entrada"),
    ("equipamentos", 2, "Equipamentos", "Módulos, inversor(es), strings/MPPT, proteções e dimensionamento"),
    ("rt_art", 3, "RT e ART/TRT", "Responsável técnico, dados para emissão no conselho e conferência do PDF"),
    ("documentos_concessionaria", 4, "Documentos da concessionária", "Subetapas, formulários e anexos específicos da distribuidora"),
    ("diagramas", 5, "Diagramas", "Prancha unifilar/blocos, placa de advertência e conferência gráfica"),
    ("revisao_final", 6, "Revisão final", "Conferência única de pendências, erros graves e estado de prontidão"),
    ("dossie", 7, "Dossiê", "Empacotamento e exportação na ordem exigida pela concessionária"),
)

STEP_NUMBER_BY_ID: dict[str, int] = {sid: num for sid, num, _, _ in STEP_ORDER}
STEP_ID_BY_NUMBER: dict[int, str] = {num: sid for sid, num, _, _ in STEP_ORDER}
STEP_TITLE_BY_ID: dict[str, str] = {sid: title for sid, _, title, _ in STEP_ORDER}

UPLOAD_LABELS: dict[str, str] = {
    **neo.UPLOADS,
    **CPFL_UPLOADS,
    "procuracao_assinada": "Procuração assinada pelo titular",
    "art_assinada": "PDF da ART/TRT emitida (CREA/CFT)",
    "identificacao_titular": "Documento de identificação do titular (RG/CNH ou Contrato Social PJ)",
    "vista_frontal_padrao": "Vista frontal / levantamento real do padrão",
    "planta_situacao": "Planta de situação georreferenciada (UTM)",
    "ess_ensaio": "Relatório de ensaio",
    "ess_certificado": "Certificado do inversor",
    "ess_prancha": "Prancha A1 com planta UTM e vista",
    "ess_assinatura": "PDF assinado pelo RT",
}


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _guided_state_raw(project: Project) -> dict[str, Any]:
    hom_cfg = project.homologation_config or {}
    raw = hom_cfg.get("guided_flow")
    return dict(raw) if isinstance(raw, dict) else {}


def _set_guided_state_raw(project: Project, state: dict[str, Any]) -> None:
    hom_cfg = dict(project.homologation_config or {})
    hom_cfg["guided_flow"] = dict(state)
    project.homologation_config = hom_cfg


def compute_base_fingerprint(project: Project, profile: TechnicalProfile | None) -> str:
    """Hash determinístico dos dados-base canônicos do projeto para detecção de artefatos desatualizados (stale)."""
    hom_cfg = project.homologation_config or {}
    art_cfg = project.art_config or {}
    sizing = project.sizing_details or {}
    state = _guided_state_raw(project)

    payload = {
        "utility_company": project.utility_company or "",
        "connection_type": project.connection_type or "",
        "client_name": project.client_name or "",
        "client_document": project.client_document or "",
        "installation_address": project.installation_address or "",
        "uc_number": str(getattr(project, "uc_number", None) or hom_cfg.get("uc_number") or ""),
        "consumer_class": str(getattr(project, "consumer_class", None) or hom_cfg.get("consumer_class") or ""),
        "subgroup": str(getattr(project, "subgroup", None) or hom_cfg.get("subgroup") or ""),
        "entrance_breaker_a": hom_cfg.get("entrance_breaker_a"),
        "grid_voltage": getattr(project, "grid_voltage", None) or hom_cfg.get("grid_voltage"),
        "inverter_phases": hom_cfg.get("inverter_phases"),
        **(
            {
                "entrance_environment": hom_cfg.get("entrance_environment"),
                "generation_installed": hom_cfg.get("generation_installed"),
            }
            if "energisa" in (project.utility_company or "").lower()
            else {}
        ),
        "remote_self_consumption": bool(hom_cfg.get("remote_self_consumption", False)),
        "credit_allocations": hom_cfg.get("credit_allocations") or [],
        "module_doc_id": hom_cfg.get("module_doc_id"),
        "inverter_doc_id": hom_cfg.get("inverter_doc_id"),
        "system_power_kwp": round(float(project.system_power_kwp or 0.0), 4),
        "module_count": int(project.module_count or 0),
        "module_power_wp": int(project.module_power_wp or 0),
        "inverter_model": project.inverter_model or "",
        "inverter_power_kw": round(float(project.inverter_power_kw or 0.0), 4),
        "inverter_type": sizing.get("inverter_type"),
        "inverter_phase": sizing.get("inverter_phase"),
        "breaker_rating_a": int(project.breaker_rating_a or 0),
        "ac_cable_section_mm2": float(project.ac_cable_section_mm2 or 0.0),
        "dc_cable_section_mm2": float(project.dc_cable_section_mm2 or 0.0),
        "art_sha256": ((state.get("uploads") or {}).get("art_assinada") or {}).get("sha256"),
        "art_protocol": str(art_cfg.get("protocol_number") or ""),
        "art_review": (art_cfg.get("review") or {}).get("at"),
        "latitude": str(art_cfg.get("latitude") or ""),
        "longitude": str(art_cfg.get("longitude") or ""),
        "localizacao_confirmada": {
            role: {
                "lat": (confirmed(project, role) or {}).get("lat"),
                "lon": (confirmed(project, role) or {}).get("lon"),
                "warnings": (confirmed(project, role) or {}).get("warnings") or [],
            }
            for role in ("entrada", "centroide")
        },
        "rt_name": profile.engineer_name if profile else "",
        "rt_reg": profile.registration_number if profile else "",
        "rt_rnp": profile.rnp if profile else "",
        "applicant_is_holder": resolve_applicant_is_holder(project, state, project.homologation_config or {}),
        "module_fields": state.get("module_fields") or {},
        "engineering_fingerprint": _safe_engineering_fingerprint(project),
    }
    if cpfl.is_sp_automatic(cpfl.CODES.get(project.utility_company)):
        from app.services.canonical_source import read_canonical_source
        source = read_canonical_source(project)
        payload["cpfl"] = {
            "change": state.get("credit_change_requested") is True,
            "source": source.model_dump(exclude={"provenance_v1"}),
            "loads": (getattr(project, "canonical_data", None) or {}).get("loads"),
            "templates": cpfl.HASHES,
            "equipment": [sizing.get(key) for key in ("module_brand", "module_model", "inverter_brand",
                                                        "inverter_quantity", "nominal_voltage_v")],
        }
    if ess_review.is_ess(project.utility_company):
        payload["ess_revision"] = ess_review.revision()
        payload["ess_profile"] = ess_review.profile_digest(profile)
        payload["ess_evidence"] = {k: ((state.get("uploads") or {}).get(k) or {}).get("sha256")
                                   for k in ess_review.EVIDENCE.values()}
    if project.utility_company == "Neoenergia Elektro":
        payload["module_fields"] = neo.technical_fields(neo.fields(project))
        payload["anexos"] = state.get("uploads") or {}
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _safe_engineering_fingerprint(project: Project) -> str:
    from app.services.engineering_engine import compute_engineering_result

    return compute_engineering_result(project).input_fingerprint


def record_artifact_generation(
    project: Project,
    profile: TechnicalProfile | None,
    artifact_key: str,
    *,
    db: Session | None = None,
) -> str:
    """Registra o snapshot em que um artefato ('dossie', 'diagramas', etc.) foi gerado sem incrementar project.versao."""
    fp = compute_base_fingerprint(project, profile)
    hom_cfg = dict(project.homologation_config or {})
    state = dict(hom_cfg.get("guided_flow") or {})
    generated = dict(state.get("generated_fingerprints") or {})
    needs_ess = ess_review.is_ess(project.utility_company) and state.get("ess_revision") != ess_review.revision()
    if generated.get(artifact_key) == fp and not needs_ess:
        return fp
    generated[artifact_key] = fp
    state["generated_fingerprints"] = generated
    if ess_review.is_ess(project.utility_company):
        state["ess_revision"] = ess_review.revision()
    hom_cfg["guided_flow"] = state
    if db is not None:
        from app.services.project_concurrency import persist_artifact_fingerprint_without_bump

        persist_artifact_fingerprint_without_bump(db, project, hom_cfg)
    else:
        project.homologation_config = hom_cfg
    return fp


def handle_utility_switch(project: Project, old_utility: str, new_utility: str, *, db=None, ctx=None) -> dict[str, Any] | None:
    """
    Ao trocar a concessionária do projeto:
    - preserva integralmente todos os dados canônicos (cliente, UC, equipamentos, RT, coordenadas);
    - arquiva e descarta apenas o delta específico do módulo anterior (`module_fields`);
    - grava aviso explícito do que foi arquivado/descartado.
    """
    if not old_utility or old_utility == new_utility:
        return None
    old_mod = module_for(old_utility)
    new_mod = module_for(new_utility)
    old_group = old_mod.ID if old_mod else f"generico/{old_utility}"
    new_group = new_mod.ID if new_mod else f"generico/{new_utility}"

    from app.services.storage_service import extract_storage_key_from_ref

    hom_cfg = dict(project.homologation_config or {})
    live_photo_keys = {
        extract_storage_key_from_ref(str(hom_cfg.get(f)))
        for f in ("entrance_photo_url", "breaker_photo_url")
        if hom_cfg.get(f)
    }
    prior_neo_photos = hom_cfg.pop("neo_photos", None)
    for foreign_key in ENERGISA_ONLY_CONFIG_KEYS:
        hom_cfg.pop(foreign_key, None)
    if hom_cfg.get("credit_allocations"):
        hom_cfg["credit_allocations"] = [
            {k: v for k, v in row.items() if k != "document"}
            for row in hom_cfg["credit_allocations"]
            if isinstance(row, dict)
        ]
    project.homologation_config = hom_cfg

    state = dict(hom_cfg.get("guided_flow") or {})
    state.pop("ess_confirmations", None)
    state.pop("ess_revision", None)
    state.pop("neo_review", None)
    state.pop("neo_events", None)
    state.pop("credit_change_requested", None)
    all_fields = dict(state.get("module_fields") or {})
    discarded_fields: list[str] = []

    if old_group == neo.GROUP:
        old_group = manifest_for(old_utility).identidade.id
    if new_group == neo.GROUP:
        new_group = manifest_for(new_utility).identidade.id

    files = dict(state.get("uploads") or {})
    neo_previous = [v for k, v in files.items() if k in neo.UPLOADS]
    if isinstance(prior_neo_photos, dict):
        for kind, entry in prior_neo_photos.items():
            if isinstance(entry, dict) and entry.get("storage_key") and entry["storage_key"] not in live_photo_keys:
                neo_previous.append({"doc_kind": kind, **entry})
    ess_previous = [v for k, v in files.items() if k in ess_review.EVIDENCE.values()]
    cpfl_previous = [v for k, v in files.items() if k in CPFL_UPLOADS]
    if neo_previous:
        from .utility_modules.neo_gd.retention import archive
        state["uploads"] = {k: v for k, v in files.items() if k not in neo.UPLOADS}
        archive(db, ctx, project, state, neo_previous)
        files = dict(state.get("uploads") or {})
    if ess_previous:
        from app.services.attachment_retention import archive_replaced_version
        state["uploads"] = {k: v for k, v in files.items() if k not in ess_review.EVIDENCE.values()}
        archive_replaced_version(
            db, ctx, project, state, ess_previous,
            history_key="attachment_history",
            audit_action="ATTACHMENT_HISTORY_PURGED",
            allowed_kinds=frozenset(ess_review.EVIDENCE.values()),
        )
        files = dict(state.get("uploads") or {})
    if cpfl_previous:
        from app.services.attachment_retention import archive_replaced_version
        state["uploads"] = {k: v for k, v in files.items() if k not in CPFL_UPLOADS}
        archive_replaced_version(
            db, ctx, project, state, cpfl_previous,
            history_key="attachment_history",
            audit_action="ATTACHMENT_HISTORY_PURGED",
            allowed_kinds=frozenset(CPFL_UPLOADS.keys()),
        )

    archived = list(state.get("archived_module_deltas") or [])
    for group_key, group_val in list(all_fields.items()):
        if isinstance(group_val, dict) and group_val:
            discarded_fields.extend(sorted(str(k) for k, v in group_val.items() if v not in (None, "", [])))
            archived.append({
                "utility": old_utility,
                "module_id": str(group_key),
                "archived_at": _utcnow_iso(),
                "fields": group_val,
            })
        elif group_val not in (None, "", []):
            discarded_fields.append(str(group_key))
    if archived:
        state["archived_module_deltas"] = archived[-10:]
    # Nunca ressuscitar rascunho de outra distribuidora ao alternar.
    state["module_fields"] = {}

    notice = {
        "anterior": old_utility,
        "atual": new_utility,
        "campos_descartados": sorted(set(discarded_fields)),
        "mensagem": (
            f"Concessionária alterada de {old_utility} para {new_utility}. "
            "Dados canônicos (cliente, UC, equipamentos, RT e coordenadas) foram preservados. "
            + (
                f"Campos específicos do módulo anterior arquivados: {', '.join(sorted(set(discarded_fields)))}."
                if discarded_fields
                else "Nenhum campo específico do módulo anterior precisou ser descartado."
            )
            + " Documentos e diagramas gerados anteriormente precisam ser regerados."
        ),
        "ocorrido_em": _utcnow_iso(),
    }
    state["utility_switch_notice"] = notice
    state["revisao_concluida"] = False
    state["subetapa_atual"] = None
    _set_guided_state_raw(project, state)
    return notice


def _infer_legacy_unlocked_step(project: Project) -> int:
    """Calcula até qual etapa um projeto legado (sem `guided_flow` salvo) deve abrir desbloqueado."""
    hom_cfg = project.homologation_config or {}
    art_cfg = project.art_config or {}
    has_uc = bool(str(hom_cfg.get("uc_number") or "").strip())
    has_breaker = bool(hom_cfg.get("entrance_breaker_a"))
    has_art = bool(str(art_cfg.get("protocol_number") or "").strip() or (art_cfg.get("latitude") and art_cfg.get("longitude")))
    has_protocol = bool(str(hom_cfg.get("delivery_protocol_number") or "").strip())
    if has_protocol:
        return 7
    if has_art and (has_uc or has_breaker):
        return 5
    if has_art:
        return 4
    if has_uc or has_breaker:
        return 3
    return 1


def _active_module_fields(state: dict[str, Any], manifest: ManifestoModulo) -> dict[str, Any]:
    raw_fields = state.get("module_fields") or {}
    group_id = manifest.identidade.id
    scoped = raw_fields.get(group_id)
    # O formato plano continua legível. Cópias antigas de campos canônicos
    # nunca participam do formulário, mesmo ao trocar a concessionária.
    fields = scoped if isinstance(scoped, dict) else {k: v for k, v in raw_fields.items() if not isinstance(v, dict)}
    return _module_extras(fields, manifest, writing=False)


def _module_extras(fields: dict[str, Any], manifest: ManifestoModulo, *, writing: bool) -> dict[str, Any]:
    extras = dict(fields)
    for field in manifest.campos:
        if field.canonico or not field.editavel:
            extras.pop(field.id, None)
        elif field.tipo == "select" and extras.get(field.id) not in (None, ""):
            if not any(option.valor == extras[field.id] for option in field.opcoes):
                if writing:
                    raise HTTPException(422, f"Escolha uma opção válida para {field.rotulo}.")
                # Opção legada removida do manifesto volta a ficar pendente.
                extras.pop(field.id)
    if writing and manifest.identidade.id.startswith(neo.GROUP):
        neo.validate_inputs(extras, manifest)
    return extras


def _build_applicability_context(
    project: Project,
    hom_cfg: dict[str, Any],
    state: dict[str, Any],
    extra_fields: dict[str, Any],
) -> dict[str, Any]:
    sizing = project.sizing_details or {}
    allocations = hom_cfg.get("credit_allocations") or []
    return {
        "inverter_power_kw": float(project.inverter_power_kw or 0.0),
        "system_power_kwp": float(project.system_power_kwp or 0.0),
        "connection_type": project.connection_type or "",
        "inverter_phase": str(sizing.get("inverter_phase") or ""),
        "inverter_phases": str(hom_cfg.get("inverter_phases") or ""),
        "subgroup": str(hom_cfg.get("subgroup") or ""),
        "remote_self_consumption": bool(hom_cfg.get("remote_self_consumption", False)),
        "beneficiaries_count": len(allocations),
        "credit_change_requested": bool(state.get("credit_change_requested", False)),
        "applicant_is_holder": resolve_applicant_is_holder(project, state, hom_cfg),
        "entrance_breaker_a": int(hom_cfg.get("entrance_breaker_a") or 0),
        "zero_grid": bool(hom_cfg.get("zero_grid") or hom_cfg.get("scrpi")),
        "scrpi": bool(hom_cfg.get("scrpi")),
        "bess": bool(hom_cfg.get("bess")),
        "emuc": bool(hom_cfg.get("emuc") or hom_cfg.get("multiple_units")),
        "multiple_units": bool(hom_cfg.get("multiple_units")),
        "indirect_metering": bool(hom_cfg.get("indirect_metering")),
        "sem_inversor": bool(extra_fields.get("sem_inversor")),
        "two_unidirectional_meters": bool(extra_fields.get("two_unidirectional_meters")),
    }


def _resolve_canonical_field_value(
    field_id: str,
    project: Project,
    hom_cfg: dict[str, Any],
    state: dict[str, Any],
    coords_bundle: dict[str, Any],
) -> Any:
    if field_id in ("uc_number", "consumer_class", "subgroup"):
        return hom_cfg[field_id]
    if field_id == "entrance_breaker_a":
        return hom_cfg.get("entrance_breaker_a")
    if field_id == "grid_voltage":
        return hom_cfg.get("grid_voltage")
    if field_id == "inverter_phases":
        return hom_cfg.get("inverter_phases")
    if field_id == "entrance_environment":
        return hom_cfg.get("entrance_environment")
    if field_id == "generation_installed":
        return hom_cfg.get("generation_installed")
    if field_id == "remote_self_consumption":
        return bool(hom_cfg.get("remote_self_consumption", False))
    if field_id == "credit_allocations":
        return hom_cfg.get("credit_allocations") or []
    if field_id == "applicant_is_holder":
        return resolve_applicant_is_holder(project, state, hom_cfg)
    if field_id == "coordenadas_gms_sirgas":
        gms = coords_bundle.get("gms")
        return f"{gms['latitude']} / {gms['longitude']}" if gms else ""
    if field_id == "coordenadas_utm_sirgas":
        utm = coords_bundle.get("utm")
        return f"Fuso {utm['fuso']}S · E {utm['easting']:.2f} · N {utm['northing']:.2f}" if utm else ""
    if field_id == "client_name":
        return project.client_name
    if field_id == "client_document":
        return project.client_document
    if field_id == "installation_address":
        return project.installation_address
    return hom_cfg.get(field_id)


def _step_completion_neutral(
    step_id: str,
    project: Project,
    profile: TechnicalProfile | None,
    hom_cfg: dict[str, Any],
    art_cfg: dict[str, Any],
    coords_bundle: dict[str, Any],
    subetapas_avaliadas: list[SubetapaAvaliada],
    stale_keys: list[str],
    revisao_concluida: bool,
    has_blocking: bool,
) -> bool:
    """Retorna apenas se a etapa está 'completa' (estado neutro, nunca enumerando faltas)."""
    if step_id == "cliente_uc":
        return bool(
            len((project.client_name or "").strip()) >= 2
            and len((project.installation_address or "").strip()) >= 5
            and not requires_utility_review(project.utility_company)
            and str(hom_cfg.get("uc_number") or "").strip()
            and hom_cfg.get("entrance_breaker_a")
            and coords_bundle.get("confirmada")
        )
    if step_id == "equipamentos":
        return bool(project.module_count > 0 and project.inverter_power_kw > 0 and project.inverter_model)
    if step_id == "rt_art":
        return bool(_is_profile_complete(profile) and art_cfg.get("review_ready"))
    if step_id == "documentos_concessionaria":
        for sub in subetapas_avaliadas:
            if not sub.aplicavel:
                continue
            for campo in sub.campos:
                if campo.obrigatorio and not campo.preenchido:
                    return False
        return True
    if step_id == "diagramas":
        return "diagramas" not in stale_keys and bool(project.diagram_revisions or project.module_count > 0)
    if step_id == "revisao_final":
        return revisao_concluida and not has_blocking and not stale_keys
    if step_id == "dossie":
        return "dossie" not in stale_keys and bool((_guided_state_raw(project).get("generated_fingerprints") or {}).get("dossie"))
    return False


def build_guided_flow_response(
    db: Session,
    project: Project,
    profile: TechnicalProfile | None,
) -> GuidedFlowResponse:
    """Avalia todo o estado do fluxo guiado universal + manifesto + Revisão final para o projeto."""
    hom_cfg = dict(project.homologation_config or {})
    art_cfg = dict(project.art_config or {})
    state = _guided_state_raw(project)

    pending_utility = requires_utility_review(project.utility_company)
    rule = get_concessionaria_rule(project.utility_company, preserve_legacy_key=False)
    module = module_for(rule.utility_key) if not pending_utility else None
    manifest = manifest_for(rule.utility_key, fallback_rule=rule)
    assert manifest is not None

    dossier = evaluate_homologation_dossier(db, project, profile)
    # O dossiê já resolveu a fonte canônica e os projetos legados.
    hom_cfg.update(uc_number=dossier.uc_number, consumer_class=dossier.consumer_class, subgroup=dossier.subgroup)
    art_cfg["review_ready"] = not dossier.art_review["blocked"]
    art_draft = build_art_draft(project, profile)

    # Fonte única: ponto confirmado no mapa (localizacao_v1). art_config é
    # apenas legado/rascunho manual enquanto não há confirmação no mapa.
    site_point = confirmed(project)
    if site_point:
        coords_bundle = format_sirgas_bundle(
            site_point["lat"],
            site_point["lon"],
            confirmada=True,
            source=str(site_point.get("source") or "confirmada"),
        )
    else:
        raw_lat = art_cfg.get("latitude") or ""
        raw_lon = art_cfg.get("longitude") or ""
        coord_confirmed = bool(state.get("coordenada_confirmada", False))
        coords_bundle = format_sirgas_bundle(
            raw_lat,
            raw_lon,
            confirmada=coord_confirmed,
            source="manual" if (raw_lat and raw_lon) else art_draft.client_site.coordinates_source,
        )
    coords_payload = CoordenadasSirgasPayload(**coords_bundle)

    extra_fields = _active_module_fields(state, manifest)
    app_ctx = _build_applicability_context(project, hom_cfg, state, extra_fields)
    if ess_review.is_ess(project.utility_company):
        holder, modality = ess_review.applicability(project)
        app_ctx["applicant_is_holder"] = holder
        app_ctx["remote_self_consumption"] |= modality != "local"
        state["applicant_is_holder"] = holder

    # Fingerprints e detecção de artefatos desatualizados (stale)
    base_fp = compute_base_fingerprint(project, profile)
    generated_fps: dict[str, str] = dict(state.get("generated_fingerprints") or {})
    stale_keys = sorted(k for k, v in generated_fps.items() if v != base_fp)

    # Uploads do fluxo guiado
    raw_uploads = dict(state.get("uploads") or {})
    uploads_map: dict[str, UploadStatusItem] = {}
    for doc_kind, label in UPLOAD_LABELS.items():
        if doc_kind == "neo_registro_modulo":
            continue  # Anexo legado, fora da revisão e do pacote de conexão.
        if doc_kind in ess_review.EVIDENCE.values():
            continue  # A revisão ESS exibe somente os itens aplicáveis e o hash conferido.
        if doc_kind in neo.UPLOADS and manifest.identidade.id != neo.GROUP:
            continue
        if doc_kind in CPFL_UPLOADS and manifest.identidade.id != cpfl.ID:
            continue
        aplicavel = True
        motivo_nao_aplicavel: str | None = None
        if doc_kind == "procuracao_assinada":
            aplicavel = not app_ctx["applicant_is_holder"]
            motivo_nao_aplicavel = None if aplicavel else "Solicitante é o próprio titular da UC."
        elif doc_kind == "cpfl_contrato_social_pj":
            from app.services.utility_modules.cpfl_gd.validation import is_company_holder

            aplicavel = is_company_holder(project) is not False
            motivo_nao_aplicavel = None if aplicavel else "Obrigatório somente quando titular for PJ (CNPJ)."
        info = raw_uploads.get(doc_kind) or {}
        uploads_map[doc_kind] = UploadStatusItem(
            doc_kind=doc_kind,
            rotulo=label,
            enviado=bool(info.get("file_url")),
            aplicavel=aplicavel,
            motivo_nao_aplicavel=motivo_nao_aplicavel,
            original_filename=info.get("original_filename"),
            file_url=info.get("file_url"),
            uploaded_at=info.get("uploaded_at"),
        )

    # Avalia subetapas de documentos da Etapa 4 a partir do manifesto
    hidden = set()
    if manifest.identidade.id == cpfl.ID:
        from app.services.utility_modules.cpfl_gd.native import hidden_inputs
        hidden = hidden_inputs(project, extra_fields)
    campos_by_id = {c.id: c for c in manifest.campos}
    docs_by_id = {d.id: d for d in manifest.documentos}
    subetapas_avaliadas: list[SubetapaAvaliada] = []
    for sub in sorted(manifest.subetapas, key=lambda s: s.ordem):
        is_app = avaliar_aplicabilidade(sub.aplicabilidade, app_ctx)
        motivo = None if is_app else explicar_nao_aplicabilidade(sub.aplicabilidade)

        resolved_fields: list[CampoResolvido] = []
        for cid in sub.campos_ids:
            if cid in hidden:
                continue
            c = campos_by_id[cid]
            val = (
                _resolve_canonical_field_value(c.id, project, hom_cfg, state, coords_bundle)
                if c.canonico
                else extra_fields.get(c.id)
            )
            obr = avaliar_aplicabilidade(c.obrigatorio_quando, app_ctx) if c.obrigatorio_quando else False
            if isinstance(val, bool):
                preenchido = True
            elif isinstance(val, list):
                preenchido = len(val) > 0
            else:
                preenchido = val is not None and str(val).strip() != ""
            resolved_fields.append(
                CampoResolvido(
                    id=c.id,
                    canonico=c.canonico,
                    rotulo=c.rotulo,
                    tipo=c.tipo,
                    origem=c.origem,
                    editavel=c.editavel,
                    valor=val,
                    preenchido=preenchido,
                    obrigatorio=obr,
                    opcoes=[o.model_dump() for o in c.opcoes],
                    validacao_formato=c.validacao_formato,
                    norma_ref=c.norma_ref,
                    etapa_origem=c.etapa_origem,
                    dica=c.dica,
                )
            )

        evaluated_docs: list[DocumentoAvaliado] = []
        for did in sub.documentos_ids:
            d = docs_by_id[did]
            doc_app = is_app and avaliar_aplicabilidade(d.aplicabilidade, app_ctx)
            doc_motivo = None if doc_app else explicar_nao_aplicabilidade(d.aplicabilidade if is_app else sub.aplicabilidade)
            evaluated_docs.append(
                DocumentoAvaliado(
                    documento=d,
                    aplicavel=doc_app,
                    motivo_nao_aplicavel=doc_motivo,
                    desatualizado="dossie" in stale_keys or ("diagramas" in stale_keys and d.adapter_gerador == "unifilar_cad"),
                    pode_gerar_previa=doc_app and d.status_template != "ausente",
                )
            )

        sub_uploads = [uploads_map[uid] for uid in sub.uploads_ids if uid in uploads_map]
        subetapas_avaliadas.append(
            SubetapaAvaliada(
                id=sub.id,
                ordem=sub.ordem,
                codigo=sub.codigo,
                titulo=sub.titulo,
                descricao=sub.descricao,
                quando_se_aplica=sub.quando_se_aplica,
                aplicavel=is_app,
                motivo_nao_aplicavel=motivo,
                campos=resolved_fields,
                documentos=evaluated_docs,
                uploads=sub_uploads,
                observacoes_norma=list(sub.observacoes_norma),
            )
        )

    # ===== MONTAGEM DA REVISÃO FINAL (ÚNICO LUGAR DE PENDÊNCIAS) =====
    pendencias: list[PendenciaItem] = []

    def add_pendencia(
        *,
        codigo: str,
        titulo: str,
        o_que_falta: str,
        por_que_exigido: str,
        norma_ref: str,
        severidade: str,
        etapa_destino: str,
        subetapa_destino: str | None = None,
        campo_destino: str | None = None,
    ) -> None:
        if any(p.codigo == codigo and p.o_que_falta == o_que_falta for p in pendencias):
            return
        pendencias.append(
            PendenciaItem(
                codigo=codigo,
                titulo=titulo,
                o_que_falta=o_que_falta,
                por_que_exigido=por_que_exigido,
                norma_ref=norma_ref,
                severidade=severidade,  # type: ignore[arg-type]
                etapa_destino=etapa_destino,  # type: ignore[arg-type]
                subetapa_destino=subetapa_destino,
                campo_destino=campo_destino,
                grupo_etapa=STEP_TITLE_BY_ID.get(etapa_destino, "Revisão final"),
            )
        )

    # 1. Concessionária pendente de revisão
    if pending_utility:
        add_pendencia(
            codigo="DISTRIBUIDORA_PENDENTE",
            titulo="Distribuidora não confirmada ou legado removido",
            o_que_falta="Selecione explicitamente a distribuidora atual da unidade consumidora.",
            por_que_exigido="Cada distribuidora tem tabela de tensão, anexos e limites próprios; aliases ambíguos são bloqueados.",
            norma_ref="Governança normativa AutoSolar",
            severidade="erro_grave",
            etapa_destino="cliente_uc",
            campo_destino="utility_company",
        )

    # 2. Dados canônicos obrigatórios da Etapa 1 (Cliente e UC)
    if len((project.client_name or "").strip()) < 2:
        add_pendencia(
            codigo="TITULAR_AUSENTE",
            titulo="Nome do titular/cliente não informado ou incompleto",
            o_que_falta="Informe o nome completo do titular conforme a fatura de energia (mínimo de 2 caracteres).",
            por_que_exigido="Identificação obrigatória do titular em formulários, procuração, ART/TRT e diagramas.",
            norma_ref=f"{rule.norm_code} · REN ANEEL 1.000/2021",
            severidade="pendencia",
            etapa_destino="cliente_uc",
            campo_destino="client_name",
        )
    if len((project.installation_address or "").strip()) < 5:
        add_pendencia(
            codigo="ENDERECO_AUSENTE",
            titulo="Endereço da instalação não informado ou incompleto",
            o_que_falta="Informe o endereço completo da unidade consumidora (mínimo de 5 caracteres).",
            por_que_exigido="Necessário para localização da UC, memorial descritivo, formulários e prancha elétrica.",
            norma_ref=f"{rule.norm_code} · REN ANEEL 1.000/2021",
            severidade="pendencia",
            etapa_destino="cliente_uc",
            campo_destino="installation_address",
        )
    if not str(hom_cfg.get("uc_number") or "").strip():
        add_pendencia(
            codigo="UC_AUSENTE",
            titulo="Número da Unidade Consumidora (UC) não informado",
            o_que_falta="Informe o número da UC conforme consta na fatura de energia.",
            por_que_exigido="Identificação obrigatória em todos os formulários, anexos e carimbo do diagrama.",
            norma_ref=f"{rule.norm_code} · REN ANEEL 1.000/2021",
            severidade="pendencia",
            etapa_destino="cliente_uc",
            campo_destino="uc_number",
        )
    if not hom_cfg.get("entrance_breaker_a"):
        add_pendencia(
            codigo="DISJUNTOR_GERAL_AUSENTE",
            titulo="Corrente do disjuntor geral do padrão não informada",
            o_que_falta="Informe a corrente nominal (A) real do disjuntor geral levantada no padrão de entrada.",
            por_que_exigido="Não assumimos disjuntor silenciosamente; ele define a potência disponibilizada da UC.",
            norma_ref=f"{rule.norm_code} · REN ANEEL 1.000/2021",
            severidade="pendencia",
            etapa_destino="cliente_uc",
            campo_destino="entrance_breaker_a",
        )
    if not (hom_cfg.get("entrance_photo_url") and hom_cfg.get("breaker_photo_url")):
        add_pendencia(
            codigo="FOTOS_PADRAO_PENDENTES",
            titulo="Fotos do padrão de entrada / disjuntor geral pendentes",
            o_que_falta="Anexe a foto do padrão de entrada e a foto do disjuntor geral.",
            por_que_exigido="Comprova em campo a categoria do padrão e a corrente do disjuntor geral.",
            norma_ref=f"{rule.norm_code}",
            severidade="pendencia",
            etapa_destino="cliente_uc",
            campo_destino="entrance_photo",
        )
    if not coords_payload.confirmada:
        add_pendencia(
            codigo="COORDENADA_SIRGAS_PENDENTE",
            titulo="Pino SIRGAS 2000 não confirmado",
            o_que_falta="Posicione e confirme a coordenada geográfica real da UC no mapa SIRGAS 2000.",
            por_que_exigido="Coordenada única alimenta memorial, espelho para emissão, anexos e conversão UTM/GMS sem estimativa de centro de cidade.",
            norma_ref=f"{rule.norm_code} · SIRGAS 2000",
            severidade="pendencia",
            etapa_destino="cliente_uc",
            campo_destino="latitude",
        )

    # 3. Erros e avisos do checklist técnico de homologação
    check_dest_map: dict[str, tuple[str, str | None]] = {
        "POWER_LIMIT": ("cliente_uc", "entrance_breaker_a"),
        "CROSS_DOC_CONSISTENCY": ("rt_art", None),
        "TECHNICAL_PROFILE": ("rt_art", None),
        "ELECTRICAL_NORMS": ("equipamentos", None),
        "MPPT_CURRENT": ("equipamentos", None),
        "INMETRO_DOCS": ("equipamentos", None),
        "CREDIT_ALLOCATION": ("documentos_concessionaria", "credit_allocations"),
        "BT_ENTRY": ("cliente_uc", "grid_voltage"),
    }
    for chk in dossier.checklist:
        if chk.code in ("PROTOCOL", "SITE_PHOTOS") or chk.status == "ok":
            continue
        fallback_etapa, fallback_campo = check_dest_map.get(chk.code, ("equipamentos", None))
        etapa_dest = chk.target_etapa or fallback_etapa
        subetapa_dest = chk.target_subetapa
        campo_dest = chk.target_field or fallback_campo
        add_pendencia(
            codigo=f"CHK_{chk.code}",
            titulo=chk.title,
            o_que_falta=chk.detail,
            por_que_exigido=chk.recommendation or "Requisito técnico normativo verificado pelo motor de cálculo.",
            norma_ref="Conferência interna do anexo"
            if chk.code == "CROSS_DOC_CONSISTENCY"
            else f"{rule.norm_code} · ABNT NBR 16690 / NBR 5410",
            severidade="erro_grave" if chk.status == "error" else "pendencia",
            etapa_destino=etapa_dest,
            subetapa_destino=subetapa_dest,
            campo_destino=campo_dest,
        )

    # 4. Campos obrigatórios faltantes nas subetapas aplicáveis do manifesto
    for sub in subetapas_avaliadas:
        if not sub.aplicavel:
            continue
        for campo in sub.campos:
            if campo.obrigatorio and not campo.preenchido:
                add_pendencia(
                    codigo=f"CAMPO_{campo.id.upper()}",
                    titulo=f"Campo obrigatório não preenchido: {campo.rotulo}",
                    o_que_falta=(
                        f"Preencha '{campo.rotulo}' em Cliente/UC."
                        if campo.etapa_origem == "cliente_uc"
                        else f"Preencha '{campo.rotulo}' na subetapa {sub.codigo} ({sub.titulo})."
                    ),
                    por_que_exigido=campo.dica or f"Exigido pelo módulo {manifest.identidade.grupo}.",
                    norma_ref=campo.norma_ref,
                    severidade="pendencia",
                    etapa_destino=campo.etapa_origem,
                    subetapa_destino=sub.id if campo.etapa_origem == "documentos_concessionaria" else None,
                    campo_destino=campo.id,
                )

    # 5. Procuração condicional quando solicitante ≠ titular
    if not app_ctx["applicant_is_holder"] and not uploads_map["procuracao_assinada"].enviado:
        add_pendencia(
            codigo="PROCURACAO_TERCEIRO_PENDENTE",
            titulo="Procuração assinada do titular pendente",
            o_que_falta="Colha a assinatura do titular na procuração e anexe o documento assinado.",
            por_que_exigido=manifest.protocolo.procuracao_exige_cartorio_ou_icp,
            norma_ref=f"{rule.norm_code} · Procuração",
            severidade="pendencia",
            etapa_destino="documentos_concessionaria",
            subetapa_destino=next((s.id for s in subetapas_avaliadas if "procuracao_assinada" in [u.doc_kind for u in s.uploads]), None),
            campo_destino="procuracao_assinada",
        )

    for idx, reason in enumerate(dossier.neo_pending):
        add_pendencia(
            codigo=f"NEO_REVISAO_{idx}", titulo=reason, o_que_falta=reason,
            por_que_exigido="Conferência documental e técnica do projeto.",
            norma_ref=rule.norm_code, severidade="pendencia", etapa_destino="documentos_concessionaria",
        )
    readiness = []
    report = None
    # 6. Validações estruturadas específicas do módulo registrado
    if module and hasattr(module, "evaluate_findings"):
        slug = utility_key_to_slug(rule.utility_key)
        code = code_for(module, slug)
        sizing = project.sizing_details or {}
        entry_obj = None
        if sizing.get("breaker_specification") and sizing.get("nominal_voltage_v"):
            try:
                entry_obj = review_entry(project, slug, hom_cfg)
            except Exception:
                entry_obj = None
        for item in module.evaluate_findings(project, code, hom_cfg, art_draft.client_site, extra_fields, entry_obj, dossier.checklist):
            # A ESS apresenta uma única pendência de continuação, resolvida pelo recibo abaixo.
            if code == "ESS" and item["codigo"] == "ENERGISA_ANEXO_III_CONTINUACAO":
                continue
            add_pendencia(**item)
        if getattr(module, "STRICT_STUDY_BLOCKING", False) or code == neo.ELEKTRO:
            from app.services.engineering_engine import compute_engineering_result

            eng_findings = compute_engineering_result(project, db=db)
            report = ess_review.build_ess_review(project, profile, eng_findings)
            for item in report["items"] if report else []:
                if item["id"] == "compensacao" and report["allocation_errors"]:
                    continue
                if not item["confirmed"]:
                    add_pendencia(
                        codigo=item["code"], titulo=item["title"],
                        o_que_falta="Anexe o PDF na revisão final." if item["evidence"] and not item["evidence"]["sha256"]
                        else "Registre a conferência na revisão final.",
                        por_que_exigido=item["level"], norma_ref=ess_review.POLICY,
                        severidade="pendencia", etapa_destino="revisao_final",
                    )
            for pf in ess_review.effective_pronto(eng_findings, report):
                add_pendencia(
                    codigo=f"ENG_{pf.code}",
                    titulo=pf.title,
                    o_que_falta=pf.detail,
                    por_que_exigido=pf.uncertainty or "Requisito necessário para exportação 'pronto para protocolo'.",
                    norma_ref=pf.norm_ref,
                    severidade="pendencia",
                    etapa_destino="equipamentos",
                )
            from app.services.dossier_crosscheck import run_dossier_crosscheck
            from app.services.financial_engine import build_commercial_proposal_analysis

            proposal_cc = build_commercial_proposal_analysis(project)
            crosscheck = run_dossier_crosscheck(project, dossier, eng_findings, art_draft, proposal_cc)
            from app.services.dossier_manifest import readiness_reasons
            readiness = readiness_reasons(project, profile, dossier, eng_findings, crosscheck, stale_keys, ess_report=report)
            for div in crosscheck.divergences:
                if div.field.startswith("art_"):
                    continue  # pendência de protocolo já direcionada ao RT
                add_pendencia(
                    codigo=f"CROSSCHECK_{div.field.upper()}",
                    titulo=f"Divergência cruzada: {div.field}",
                    o_que_falta=f"{div.source_a}={div.value_a} vs {div.source_b}={div.value_b}. {div.detail}",
                    por_que_exigido="Todos os documentos do dossiê devem refletir a mesma fonte canônica e EngineeringResult.",
                    norma_ref="Consistência documental AutoSolar",
                    severidade="erro_grave",
                    etapa_destino="revisao_final",
                )

    # 6b. Classe lida/informada sem subgrupo confirmado (nunca inferir B1–B4)
    if dossier.consumer_class and not dossier.subgroup:
        add_pendencia(
            codigo="SUBGRUPO_NAO_CONFIRMADO",
            titulo="Subgrupo tarifário pendente de confirmação",
            o_que_falta=(
                f"A classe '{dossier.consumer_class}' não possui subgrupo tarifário confirmado "
                "(ex.: B1, B2, B3, B4 ou Grupo A)."
            ),
            por_que_exigido="A classe sem subgrupo na fatura não pode ser convertida automaticamente em B1–B4.",
            norma_ref="REN ANEEL 1.000/2021",
            severidade="pendencia",
            etapa_destino="cliente_uc",
            campo_destino="subgroup",
        )

    # 6c. Layout universal nunca silencioso: prancha específica esperada que caiu
    # para a base universal vira pendência grave nomeando a condição que falhou.
    from app.services.cad_service import layout_fallback_motivo

    motivo_layout = layout_fallback_motivo(project, hom_cfg)
    if motivo_layout:
        add_pendencia(
            codigo="LAYOUT_BASE_UNIVERSAL",
            titulo="Diagrama em base universal — prancha específica não aplicada",
            o_que_falta=motivo_layout,
            por_que_exigido=(
                "A prancha universal é só estudo; o protocolo exige o desenho da "
                "distribuidora ou a correção da condição nomeada."
            ),
            norma_ref=rule.norm_code,
            severidade="erro_grave",
            etapa_destino="diagramas",
        )

    # 7. Artefatos desatualizados (stale)
    for stale_key in stale_keys:
        add_pendencia(
            codigo=f"STALE_{stale_key.upper()}",
            titulo=f"Artefato desatualizado: {stale_key}",
            o_que_falta=f"Dados-base foram alterados após a última geração de '{stale_key}'. É obrigatório regerar antes de exportar.",
            por_que_exigido="O dossiê nunca pode misturar dados novos com documentos ou diagramas antigos.",
            norma_ref="Consistência documental AutoSolar",
            severidade="pendencia",
            etapa_destino="diagramas" if stale_key == "diagramas" else "revisao_final",
        )

    total_erros_graves = sum(1 for p in pendencias if p.severidade == "erro_grave")
    total_pendencias = sum(1 for p in pendencias if p.severidade == "pendencia")
    fora_do_escopo = (
        manifest.identidade.status_modulo == "generico"
        or dossier.status_desenho == "fora do escopo declarado"
        or any("fora do escopo" in b.lower() for b in dossier.bloqueios_exportacao)
        or any("fora do escopo" in p.titulo.lower() for p in pendencias)
    )
    bloqueado_estudo = bool(dossier.bloqueios_exportacao)
    bloqueado_pronto = bool(readiness or bloqueado_estudo or total_erros_graves > 0 or total_pendencias > 0 or not dossier.apto_para_protocolo or stale_keys)

    if bloqueado_estudo or total_erros_graves > 0:
        estado_prontidao = "bloqueado_erro_grave"
        rotulo_prontidao = "Bloqueado por erro grave de norma"
    elif fora_do_escopo:
        estado_prontidao = "fora_do_escopo"
        rotulo_prontidao = "Fora do escopo declarado"
    elif not bloqueado_pronto and not pendencias:
        estado_prontidao = "apto_para_protocolo"
        rotulo_prontidao = "Apto para protocolo"
    elif total_pendencias > 0:
        estado_prontidao = "estudo_com_pendencias"
        rotulo_prontidao = "Pacote de estudo · pendências antes do protocolo"
    else:
        estado_prontidao = "pendente_revisao"
        rotulo_prontidao = "Aguardando revisão técnica do RT"

    # ===== MONTA ESTADO NEUTRO DAS ETAPAS (1..7 + VISÃO GERAL + PROPOSTA) =====
    maior_desbloqueada = int(state.get("maior_etapa_desbloqueada") or _infer_legacy_unlocked_step(project))
    maior_desbloqueada = max(1, min(7, maior_desbloqueada))
    etapa_atual = str(project.draft_etapa or state.get("etapa_atual") or "visao_geral")
    visitadas = set(state.get("visitadas") or [])
    if maior_desbloqueada > 1:
        for num in range(1, maior_desbloqueada + 1):
            visitadas.add(STEP_ID_BY_NUMBER[num])
    revisao_concluida = bool(state.get("revisao_concluida", False)) and not stale_keys

    etapas: list[EtapaResumo] = [
        EtapaResumo(
            id="visao_geral",
            numero=None,
            titulo="Visão geral",
            descricao_curta="Resumo do projeto e acesso rápido",
            estado="em_andamento" if etapa_atual == "visao_geral" else "disponivel",
            desbloqueada=True,
            visitada=True,
        )
    ]
    for sid, num, titulo, desc in STEP_ORDER:
        desbloqueada = num <= maior_desbloqueada
        visitada = sid in visitadas or num < maior_desbloqueada
        completa = _step_completion_neutral(
            sid,
            project,
            profile,
            hom_cfg,
            art_cfg,
            coords_bundle,
            subetapas_avaliadas,
            stale_keys,
            revisao_concluida,
            bloqueado_estudo,
        )
        if not desbloqueada:
            estado = "bloqueada"
        elif (sid == "diagramas" and "diagramas" in stale_keys) or (sid == "dossie" and "dossie" in stale_keys):
            estado = "desatualizada"
        elif etapa_atual == sid:
            estado = "em_andamento"
        elif visitada and completa:
            estado = "concluida"
        elif visitada:
            estado = "incompleta"
        else:
            estado = "disponivel"
        etapas.append(
            EtapaResumo(
                id=sid,  # type: ignore[arg-type]
                numero=num,
                titulo=titulo,
                descricao_curta=desc,
                estado=estado,  # type: ignore[arg-type]
                desbloqueada=desbloqueada,
                visitada=visitada,
                concluida=desbloqueada and visitada and completa and estado != "desatualizada",
            )
        )
    etapas.append(
        EtapaResumo(
            id="proposta",
            numero=None,
            titulo="Proposta",
            descricao_curta="Trilha comercial paralela e opcional",
            estado="em_andamento" if etapa_atual == "proposta" else "disponivel",
            desbloqueada=True,
            visitada="proposta" in visitadas,
            opcional=True,
        )
    )

    notice_raw = state.get("utility_switch_notice")
    aviso_troca = AvisoTrocaConcessionaria(**notice_raw) if isinstance(notice_raw, dict) else None

    pendencias_por_etapa: dict[str, list[PendenciaItem]] = {}
    for p in pendencias:
        pendencias_por_etapa.setdefault(p.etapa_destino, []).append(p)

    apto_final = not bloqueado_pronto
    has_uc_or_entry = bool(
        str(getattr(project, "uc_number", None) or hom_cfg.get("uc_number") or "").strip()
        or hom_cfg.get("entrance_breaker_a")
        or hom_cfg.get("grid_voltage")
    )
    if generated_fps.get("dossie") == base_fp and not stale_keys and apto_final:
        estado_fluxo: EstadoFluxo = "exportado_assinatura_protocolo"
        rotulo_estado_fluxo = "Exportado para assinatura e protocolo"
        consequencia_estado = (
            "Dossiê conferido foi exportado. Assine os documentos do projeto externamente quando exigido e confira o protocolo na distribuidora."
        )
    elif revisao_concluida and apto_final and not fora_do_escopo and total_erros_graves == 0:
        estado_fluxo = "conferido_escopo_validado"
        rotulo_estado_fluxo = "Conferido no escopo validado"
        consequencia_estado = (
            "Escopo validado sem erros bloqueantes. Pronto para gerar os arquivos finais de assinatura e protocolo."
        )
    elif total_erros_graves == 0 and not fora_do_escopo and total_pendencias == 0:
        estado_fluxo = "pronto_para_conferencia"
        rotulo_estado_fluxo = "Pronto para conferência"
        consequencia_estado = (
            "Dados obrigatórios preenchidos sem erros elétricos graves. Revise e confirme na Revisão final."
        )
    elif has_uc_or_entry or total_erros_graves > 0 or fora_do_escopo or total_pendencias > 0:
        estado_fluxo = "estudo_com_pendencias"
        rotulo_estado_fluxo = "Estudo com pendências"
        consequencia_estado = (
            "Exportação oficial 'pronto para protocolo' permanece bloqueada até resolver erros graves, escopo e pendências."
        )
    else:
        estado_fluxo = "rascunho"
        rotulo_estado_fluxo = "Rascunho"
        consequencia_estado = (
            "Envie a fatura ou preencha a UC e o padrão de entrada para iniciar a validação técnica."
        )

    first_blocker = next((p for p in pendencias if p.severidade == "erro_grave"), None)
    first_item = first_blocker or (pendencias[0] if pendencias else None)
    if estado_fluxo == "exportado_assinatura_protocolo":
        proxima_acao = ProximaAcaoPayload(
            titulo="Concluir assinaturas e protocolo externo",
            descricao="Abra o dossiê exportado, assine via ICP-Brasil/CREA-CFT e envie no portal da concessionária.",
            etapa_destino="dossie",
        )
    elif estado_fluxo == "conferido_escopo_validado":
        proxima_acao = ProximaAcaoPayload(
            titulo="Exportar pacote final",
            descricao="Gere o ZIP/PDF unificado para assinatura externa e protocolo.",
            etapa_destino="dossie",
        )
    elif estado_fluxo == "pronto_para_conferencia":
        proxima_acao = ProximaAcaoPayload(
            titulo="Concluir Revisão final",
            descricao="Revise o checklist completo e confirme a conferência técnica.",
            etapa_destino="revisao_final",
        )
    elif first_item:
        proxima_acao = ProximaAcaoPayload(
            titulo=first_item.titulo,
            descricao=first_item.o_que_falta,
            etapa_destino=first_item.etapa_destino,
            subetapa_destino=first_item.subetapa_destino,
            campo_destino=first_item.campo_destino,
        )
    else:
        proxima_acao = ProximaAcaoPayload(
            titulo="Completar dados do Cliente e UC",
            descricao="Informe UC, tensão e disjuntor geral na Etapa 1.",
            etapa_destino="cliente_uc",
        )

    neo_portal = None
    if dossier.sigla_distribuidora == neo.ELEKTRO:
        from app.services.engineering_engine import compute_engineering_result
        from app.services.utility_modules.neo_gd.portal import build_elektro_portal_sheet

        neo_portal = build_elektro_portal_sheet(
            project, profile, dossier, compute_engineering_result(project, db=db), coords_bundle
        )

    cpfl_portal = None
    if dossier.sigla_distribuidora in ("CPFL-P", "CPFL-PIR", "CPFL-SC"):
        from app.services.engineering_engine import compute_engineering_result
        from app.core.database import is_entitlements_schema_ready
        from app.models.integrador import Integrador
        from app.services.entitlement_service import get_project_entitlement_status
        from app.services.utility_modules.cpfl_gd.portal import build_cpfl_portal_sheet

        integrador = db.get(Integrador, project.integrador_id)
        can_export_editables = (
            integrador is not None
            and is_entitlements_schema_ready(db)
            and get_project_entitlement_status(db, project=project, integrador=integrador)["can_extract_dxf"]
        )
        cpfl_portal = build_cpfl_portal_sheet(
            project, profile, dossier, compute_engineering_result(project, db=db), coords_bundle, extra_fields,
            can_export_editables=can_export_editables,
        )

    from app.services.homologation_service import compute_honest_status

    unified_honest = dict(dossier.honest_status or compute_honest_status(
        bloqueios_exportacao=dossier.bloqueios_exportacao,
        apto_para_protocolo=apto_final,
        art_blocked=bool(dossier.art_review.get("blocked", True)),
    ))
    rotulo_estado_fluxo = unified_honest["rotulo"]
    if not bloqueado_estudo and not apto_final and total_erros_graves == 0 and not fora_do_escopo:
        rotulo_prontidao = unified_honest["rotulo"]
    elif bloqueado_estudo or total_erros_graves > 0:
        rotulo_prontidao = unified_honest["rotulo"]
    elif apto_final and not pendencias:
        rotulo_prontidao = unified_honest["rotulo"]

    return GuidedFlowResponse(
        project_id=project.id,
        project_versao=int(getattr(project, "versao", 1) or 1),
        project_code=project.code,
        utility_company=project.utility_company or "",
        ess_review=report,
        revisao_distribuidora_pendente=pending_utility,
        etapa_atual=etapa_atual,  # type: ignore[arg-type]
        subetapa_atual=project.draft_subetapa if project.draft_subetapa is not None else state.get("subetapa_atual"),
        maior_etapa_desbloqueada=maior_desbloqueada,
        etapas=etapas,
        manifesto=manifest,
        subetapas_avaliadas=subetapas_avaliadas,
        coordenadas_sirgas=coords_payload,
        applicant_is_holder=app_ctx["applicant_is_holder"],
        credit_change_requested=app_ctx["credit_change_requested"],
        neo_review=dossier.neo_review,
        neo_portal=neo_portal,
        cpfl_portal=cpfl_portal,
        module_fields=extra_fields,
        uploads=uploads_map,
        invalidation=InvalidationStatus(
            base_fingerprint=base_fp,
            generated_fingerprints=generated_fps,
            desatualizados=stale_keys,
        ),
        aviso_troca_concessionaria=aviso_troca,
        revisao_final=RevisaoFinalPayload(
            avisos_equipamentos=dossier.avisos_equipamentos,
            estado_prontidao=estado_prontidao,  # type: ignore[arg-type]
            rotulo_prontidao=rotulo_prontidao,
            apto_para_protocolo=apto_final,
            fora_do_escopo=fora_do_escopo,
            bloqueado_exportacao_estudo=bloqueado_estudo,
            motivos_pronto=readiness,
            bloqueado_exportacao_pronto=bloqueado_pronto,
            bloqueios_exportacao=list(dossier.bloqueios_exportacao),
            total_erros_graves=total_erros_graves,
            total_pendencias=total_pendencias,
            pendencias=pendencias,
            artefatos_desatualizados=stale_keys,
            revisao_concluida=revisao_concluida,
        ),
        estado_fluxo=estado_fluxo,
        rotulo_estado_fluxo=rotulo_estado_fluxo,
        honest_status=unified_honest,
        proxima_acao=proxima_acao,
        consequencia_estado=consequencia_estado,
        pendencias_por_etapa=pendencias_por_etapa,
    )


def update_guided_flow_state(
    db: Session,
    project: Project,
    profile: TechnicalProfile | None,
    payload: GuidedFlowStateUpdate,
    *,
    actor: str | None = None,
    actor_name: str | None = None,
    commit: bool = True,
    draft_mode: bool = False,
) -> GuidedFlowResponse:
    """Atualiza etapa/subetapa respeitando o desbloqueio sequencial, campos extras do manifesto e pino SIRGAS2000."""
    state = _guided_state_raw(project)
    if ess_review.is_ess(project.utility_company):
        state.setdefault("ess_revision", ess_review.revision())
    maior = int(state.get("maior_etapa_desbloqueada") or _infer_legacy_unlocked_step(project))
    maior = max(1, min(7, maior))
    visitadas = set(state.get("visitadas") or [])

    rule = get_concessionaria_rule(project.utility_company, preserve_legacy_key=False)
    manifest = manifest_for(rule.utility_key, fallback_rule=rule)
    assert manifest is not None
    effective_avancar = False if draft_mode else payload.avancar

    if payload.etapa_atual is not None:
        target = payload.etapa_atual
        if target in STEP_NUMBER_BY_ID:
            target_num = STEP_NUMBER_BY_ID[target]
            if target_num > maior:
                raise HTTPException(
                    status_code=422,
                    detail=f"Etapa {target_num} ({STEP_TITLE_BY_ID[target]}) ainda não foi desbloqueada. Avance pela etapa anterior usando Continuar.",
                )
            visitadas.add(target)
            if effective_avancar:
                next_num = min(7, target_num + 1)
                maior = max(maior, next_num)
                next_id = STEP_ID_BY_NUMBER[next_num]
                visitadas.add(next_id)
                state["etapa_atual"] = next_id
            else:
                state["etapa_atual"] = target
        else:
            # visao_geral ou proposta são sempre livres
            state["etapa_atual"] = target
            visitadas.add(target)
    elif effective_avancar:
        current_id = str(project.draft_etapa or state.get("etapa_atual") or "cliente_uc")
        current_num = STEP_NUMBER_BY_ID.get(current_id, 1)
        next_num = min(7, current_num + 1)
        maior = max(maior, next_num)
        next_id = STEP_ID_BY_NUMBER[next_num]
        visitadas.add(current_id)
        visitadas.add(next_id)
        state["etapa_atual"] = next_id

    if payload.subetapa_atual is not None:
        state["subetapa_atual"] = payload.subetapa_atual
    if payload.marcar_revisao_concluida is not None and not draft_mode:
        state["revisao_concluida"] = payload.marcar_revisao_concluida
    if payload.applicant_is_holder is not None:
        state["applicant_is_holder"] = payload.applicant_is_holder
    if payload.credit_change_requested is not None:
        state["credit_change_requested"] = payload.credit_change_requested
    if payload.dispensar_aviso_troca:
        state.pop("utility_switch_notice", None)

    previous = neo.fields(project)
    if payload.module_fields is not None:
        all_fields = dict(state.get("module_fields") or {})
        group_id = manifest.identidade.id
        scoped = _active_module_fields(state, manifest)
        scoped.update(_module_extras(payload.module_fields, manifest, writing=not draft_mode))
        all_fields[group_id] = scoped
        state["module_fields"] = all_fields

    # Coordenada manual confirmada no fluxo vira o ponto canônico do mapa;
    # sem confirmação, art_config guarda apenas o rascunho legado.
    if payload.latitude is not None or payload.longitude is not None or payload.coordenada_confirmada is not None:
        art_cfg = dict(project.art_config or {})
        if payload.latitude is not None:
            art_cfg["latitude"] = payload.latitude.strip()
        if payload.longitude is not None:
            art_cfg["longitude"] = payload.longitude.strip()
        project.art_config = art_cfg
        if payload.coordenada_confirmada is not None:
            bundle = format_sirgas_bundle(
                art_cfg.get("latitude"),
                art_cfg.get("longitude"),
                confirmada=payload.coordenada_confirmada,
            )
            if payload.coordenada_confirmada and bundle["erro"]:
                if draft_mode:
                    state["coordenada_confirmada"] = False
                else:
                    raise HTTPException(status_code=422, detail=f"Coordenada inválida para confirmação SIRGAS 2000: {bundle['erro']}")
            else:
                state["coordenada_confirmada"] = bool(payload.coordenada_confirmada and bundle["decimal"] is not None)
                site = read_site(project)
                existing = confirmed(project)
                if payload.coordenada_confirmada and bundle["decimal"] is not None:
                    same_point = bool(
                        existing
                        and abs(float(existing["lat"]) - bundle["decimal"]["latitude"]) < 1e-6
                        and abs(float(existing["lon"]) - bundle["decimal"]["longitude"]) < 1e-6
                    )
                    if not same_point:
                        save_site(
                            project,
                            SiteUpdate(
                                version=site["version"],
                                mailing=site["mailing"],
                                uc=site["uc"],
                                points={
                                    "entrada": Confirmation(
                                        lat=bundle["decimal"]["latitude"],
                                        lon=bundle["decimal"]["longitude"],
                                        source="manual",
                                        confirm=True,
                                        justification="Coordenada manual confirmada na Etapa 1 do fluxo guiado.",
                                    )
                                },
                            ),
                            user_id="fluxo-guiado",
                        )
                elif not payload.coordenada_confirmada and existing:
                    save_site(
                        project,
                        SiteUpdate(
                            version=site["version"],
                            mailing=site["mailing"],
                            uc=site["uc"],
                            points={"entrada": None},
                        ),
                        user_id="fluxo-guiado",
                    )

    state["maior_etapa_desbloqueada"] = maior
    state["visitadas"] = sorted(visitadas)
    if state.get("etapa_atual"):
        project.draft_etapa = str(state["etapa_atual"])
    if payload.subetapa_atual is not None:
        project.draft_subetapa = payload.subetapa_atual
    _set_guided_state_raw(project, state)
    if payload.neo_confirm_hash:
        current = evaluate_homologation_dossier(db, project, profile).neo_review
        if not actor or not current or payload.neo_confirm_hash != current["digest"]:
            raise HTTPException(409, "A versão mudou. Salve e confira os dados atuais.")
        state["neo_review"] = {"digest": payload.neo_confirm_hash, "at": _utcnow_iso(), "actor": actor, "name": actor_name}
        _set_guided_state_raw(project, dict(state))
    if manifest.identidade.id == neo.GROUP and not draft_mode:
        event = neo.new_event(previous, neo.fields(project))
        if event:
            if event["neo_etapa"] == "Pronto para portal":
                result = build_guided_flow_response(db, project, profile)
                if result.revisao_final.bloqueado_exportacao_pronto:
                    raise HTTPException(422, "Resolva as pendências antes de marcar como pronto.")
            state["neo_events"] = [*state.get("neo_events", []), dict(event, id=uuid4().hex, at=_utcnow_iso(), actor=actor)]
            _set_guided_state_raw(project, dict(state))
    db.add(project)
    if commit:
        db.commit()
        db.refresh(project)
    return build_guided_flow_response(db, project, profile)


def generate_module_conference_pdf(
    project: Project,
    profile: TechnicalProfile | None,
    flow: GuidedFlowResponse,
    doc_id: str,
) -> tuple[bytes, str]:
    """
    Gera PDF de conferência/transcrição para subetapas sem template oficial no repositório.
    Sempre rotulado explicitamente como CONFERÊNCIA / ESTUDO — NÃO SUBSTITUI MODELO OFICIAL.
    """
    doc = next((d for d in flow.manifesto.documentos if d.id == doc_id), None)
    if doc is None:
        raise HTTPException(status_code=404, detail=f"Documento '{doc_id}' não encontrado no manifesto da concessionária.")

    sub = next((s for s in flow.subetapas_avaliadas if any(x.documento.id == doc_id for x in s.documentos)), None)
    rows_html = ""
    if sub:
        for campo in sub.campos:
            val_display = campo.valor
            if isinstance(val_display, bool):
                val_display = "Sim" if val_display else "Não"
            elif isinstance(val_display, list):
                val_display = f"{len(val_display)} item(ns)"
            elif val_display in (None, ""):
                val_display = "Não informado"
            rows_html += (
                f"<tr><td><strong>{html.escape(campo.rotulo)}</strong><br/>"
                f"<span style='color:#64748B;font-size:7.5pt'>{html.escape(campo.norma_ref)} · origem: {html.escape(campo.origem)}</span></td>"
                f"<td style='font-family:monospace'>{html.escape(str(val_display))}</td></tr>"
            )

    if flow.neo_review:
        from app.services.canonical_source import read_canonical_source
        source = read_canonical_source(project)
        saved = project.homologation_config or {}
        mb = flow.neo_review.get("meter_breaker_evidence") or {}
        summary = {
            "Classe e subgrupo": f"{source.consumer_class} · {source.subgroup}",
            "E-mail e telefone": f"{source.contacts.email} · {source.contacts.phone or source.contacts.mobile}",
            "Potência instalada (kW)": f"{flow.neo_review['installed_kw']} · {flow.neo_review['band']}",
            "Categoria de entrada": flow.module_fields.get("neo_categoria"),
            "Área estimada (m²)": (project.sizing_details or {}).get("estimated_roof_area_m2"),
            "UCs incluindo a geradora": 1 + len(saved.get("credit_allocations") or []),
            "Ordem medidor × disjuntor": (
                f"Confirmada ({mb.get('canal')}, {mb.get('data')})" if mb.get("confirmed") else "Pendente de confirmação escrita"
            ),
        }
        rows_html += "".join(f"<tr><td>{label}</td><td>{html.escape(str(value or 'Pendente'))}</td></tr>"
                             for label, value in summary.items())
    coords = flow.coordenadas_sirgas
    gms_text = f"{coords.gms['latitude']} / {coords.gms['longitude']}" if coords.gms else "Não confirmada"
    utm_text = (
        f"SIRGAS 2000 · Fuso {coords.utm['fuso']}S · E {coords.utm['easting']:.2f} m · N {coords.utm['northing']:.2f} m"
        if coords.utm
        else "Não calculada"
    )
    now_br = datetime.now(timezone.utc).strftime("%d/%m/%Y")
    rt_name = profile.engineer_name if profile and profile.engineer_name else "Responsável Técnico não informado"
    rt_reg = profile.registration_number if profile and profile.registration_number else "CREA/CFT não informado"

    html_doc = f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"/>
<title>{html.escape(doc.nome_oficial)} — Conferência</title>
<style>
  @page {{ size: A4 portrait; margin: 16mm; }}
  body {{ font-family: "Liberation Sans", "DejaVu Sans", sans-serif; color: #0F172A; font-size: 9pt; line-height: 1.45; }}
  .banner {{ background: #FFFBEB; border: 1.2pt solid #F59E0B; color: #78350F; padding: 8pt 10pt; border-radius: 5pt; margin-bottom: 12pt; font-weight: bold; font-size: 8.5pt; }}
  .hdr {{ background: #11182B; color: #FFFFFF; padding: 10pt 12pt; border-radius: 5pt; border-bottom: 3pt solid #F5A114; margin-bottom: 12pt; }}
  .hdr h1 {{ margin: 0 0 3pt 0; font-size: 12pt; }}
  .hdr p {{ margin: 0; font-size: 8pt; color: #CBD5E1; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 8pt; }}
  th {{ background: #F1F5F9; text-align: left; padding: 6pt; border-bottom: 1pt solid #CBD5E1; font-size: 8pt; text-transform: uppercase; }}
  td {{ padding: 6pt; border-bottom: 0.6pt solid #E2E8F0; vertical-align: top; }}
  .meta {{ margin-top: 12pt; padding: 8pt 10pt; background: #F8FAFC; border: 0.8pt solid #E2E8F0; border-radius: 4pt; font-size: 8pt; }}
</style></head><body>
  <div class="banner">
    FOLHA DE CONFERÊNCIA / ESTUDO — NÃO SUBSTITUI MODELO OFICIAL DA CONCESSIONÁRIA<br/>
    {html.escape(doc.declaracao_ausencia or flow.manifesto.identidade.promessa_honesta)}
  </div>
  <div class="hdr">
    <h1>{html.escape(doc.nome_oficial)}</h1>
    <p>{html.escape(flow.utility_company)} · {html.escape(doc.norma_ref)} · Projeto {html.escape(project.code)} · {now_br}</p>
  </div>
  <table>
    <thead><tr><th style="width:52%">Campo / Requisito</th><th>Valor para transcrição / conferência</th></tr></thead>
    <tbody>
      <tr><td><strong>Titular / CPF-CNPJ</strong></td><td>{html.escape(project.client_name)} · {html.escape(project.client_document or "Não informado")}</td></tr>
      <tr><td><strong>Endereço da instalação</strong></td><td>{html.escape(project.installation_address or "Não informado")}</td></tr>
      <tr><td><strong>Coordenadas SIRGAS 2000 (GMS)</strong></td><td style="font-family:monospace">{html.escape(gms_text)}</td></tr>
      <tr><td><strong>Coordenadas SIRGAS 2000 (UTM)</strong></td><td style="font-family:monospace">{html.escape(utm_text)}</td></tr>
      <tr><td><strong>Sistema FV</strong></td><td style="font-family:monospace">{project.system_power_kwp:.2f} kWp ({project.module_count}x {project.module_power_wp} Wp) / Inversor {project.inverter_power_kw:.2f} kW ({html.escape(project.inverter_model)})</td></tr>
      <tr><td><strong>Ligação / Responsável Técnico</strong></td><td>{html.escape(project.connection_type)} · {html.escape(rt_name)} ({html.escape(rt_reg)})</td></tr>
      {rows_html}
    </tbody>
  </table>
  <div class="meta">
    <strong>Assinatura exigida:</strong> {html.escape(doc.assinatura_exigida)}<br/>
    <strong>Canal de protocolo:</strong> {html.escape(flow.manifesto.protocolo.canal_portal)}
  </div>
</body></html>"""
    from app.core.pdf_security import safe_weasyprint_url_fetcher

    pdf_bytes = HTML(string=html_doc, url_fetcher=safe_weasyprint_url_fetcher).write_pdf()
    assert pdf_bytes is not None
    safe_code = project.code.replace("/", "-")
    filename = f"Conferencia_{doc_id}_{safe_code}.pdf"
    return pdf_bytes, filename
