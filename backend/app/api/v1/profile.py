from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import CurrentIntegradorContext, get_current_integrador
from app.core.database import get_db
from app.models.technical_profile import TechnicalProfile
from app.schemas.proposal import ProfileProposalBranding
from app.schemas.technical_profile import (
    AssetUploadResponse,
    TechnicalProfileResponse,
    TechnicalProfileUpsert,
)
from app.services.audit_service import record_audit_log
from app.services.storage_service import save_uploaded_file

router = APIRouter(prefix="/profile", tags=["Meu Perfil Técnico"])


def _parse_profile_branding(raw: dict | None) -> ProfileProposalBranding:
    if not isinstance(raw, dict) or not raw:
        return ProfileProposalBranding()
    try:
        return ProfileProposalBranding(**raw)
    except Exception:
        return ProfileProposalBranding()


def _is_profile_complete(profile: TechnicalProfile | None) -> bool:
    if not profile:
        return False
    required_fields = [
        profile.company_name,
        profile.cnpj,
        profile.phone,
        profile.address,
        profile.engineer_name,
        profile.professional_title,
        profile.registration_number,
    ]
    return all(bool(value and value.strip()) for value in required_fields)


def _to_response(profile: TechnicalProfile) -> TechnicalProfileResponse:
    return TechnicalProfileResponse(
        id=profile.id,
        company_name=profile.company_name,
        cnpj=profile.cnpj,
        logo_url=profile.logo_url,
        phone=profile.phone,
        address=profile.address,
        engineer_name=profile.engineer_name,
        professional_title=profile.professional_title,
        registration_number=profile.registration_number,
        rnp=profile.rnp,
        signature_url=profile.signature_url,
        proposal_branding=_parse_profile_branding(profile.proposal_branding),
        is_complete=_is_profile_complete(profile),
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


def get_or_create_tenant_profile(db: Session, integrador_id: str) -> TechnicalProfile:
    profile = db.execute(
        select(TechnicalProfile).where(TechnicalProfile.integrador_id == integrador_id)
    ).scalar_one_or_none()
    if profile is None:
        profile = TechnicalProfile(integrador_id=integrador_id)
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


@router.get("", response_model=TechnicalProfileResponse)
def get_technical_profile(
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> TechnicalProfileResponse:
    """Retorna o perfil técnico persistido exclusivo do integrador autenticado."""
    profile = get_or_create_tenant_profile(db, ctx.integrador_id)
    return _to_response(profile)


def _save_branding(profile: TechnicalProfile, branding: ProfileProposalBranding) -> None:
    # Clientes antigos só enviam as cores. Não apagar as condições nesse caso.
    values = branding.model_dump()
    if "default_terms" not in branding.model_fields_set:
        values["default_terms"] = (profile.proposal_branding or {}).get("default_terms")
    profile.proposal_branding = values


@router.put("", response_model=TechnicalProfileResponse)
def upsert_technical_profile(
    payload: TechnicalProfileUpsert,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> TechnicalProfileResponse:
    """Salva ou atualiza os dados da empresa e do responsável técnico do integrador."""
    profile = get_or_create_tenant_profile(db, ctx.integrador_id)

    from app.core.file_security import validate_tenant_asset_ref
    from app.services.entitlement_service import ensure_company_cnpj_editable

    ensure_company_cnpj_editable(db, integrador_id=ctx.integrador_id, new_cnpj=payload.cnpj)
    profile.company_name = payload.company_name.strip()
    profile.cnpj = payload.cnpj.strip()
    profile.phone = payload.phone.strip()
    profile.address = payload.address.strip()
    if payload.logo_url is not None:
        profile.logo_url = validate_tenant_asset_ref(payload.logo_url, ctx.integrador_id)

    profile.engineer_name = payload.engineer_name.strip()
    profile.professional_title = payload.professional_title.strip()
    profile.registration_number = payload.registration_number.strip()
    profile.rnp = payload.rnp.strip()
    if payload.signature_url is not None:
        profile.signature_url = validate_tenant_asset_ref(payload.signature_url, ctx.integrador_id)
    if payload.proposal_branding is not None:
        _save_branding(profile, payload.proposal_branding)

    db.commit()
    db.refresh(profile)

    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="UPDATE_TECHNICAL_PROFILE",
        entidade="technical_profile",
        entidade_id=profile.id,
        ip=ctx.client_ip,
    )
    return _to_response(profile)


@router.put("/proposal-branding", response_model=TechnicalProfileResponse)
def update_proposal_branding_default(
    payload: ProfileProposalBranding,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> TechnicalProfileResponse:
    """Salva a identidade visual padrão das propostas comerciais (cores, design e tipo) para o integrador."""
    profile = get_or_create_tenant_profile(db, ctx.integrador_id)
    _save_branding(profile, payload)
    db.commit()
    db.refresh(profile)

    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="UPDATE_PROPOSAL_BRANDING",
        entidade="technical_profile",
        entidade_id=profile.id,
        ip=ctx.client_ip,
        detalhes=payload.model_dump(exclude={"default_terms"}),
    )
    return _to_response(profile)


@router.post("/upload/{asset_type}", response_model=AssetUploadResponse)
async def upload_profile_asset(
    asset_type: Literal["logo", "signature"],
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> AssetUploadResponse:
    """Faz upload privado do logotipo ou assinatura PNG transparente sob tenants/{integrador_id}/perfil/."""
    saved = await save_uploaded_file(
        file,
        db=db,
        category=asset_type,
        integrador_id=ctx.integrador_id,
    )
    profile = get_or_create_tenant_profile(db, ctx.integrador_id)

    file_url = str(saved["file_url"])
    if asset_type == "logo":
        profile.logo_url = file_url
    else:
        profile.signature_url = file_url

    db.commit()
    record_audit_log(
        db,
        integrador_id=ctx.integrador_id,
        usuario_id=ctx.usuario_id,
        acao="UPLOAD_PROFILE_ASSET",
        entidade="technical_profile",
        entidade_id=profile.id,
        ip=ctx.client_ip,
        detalhes={"asset_type": asset_type, "storage_key": saved["storage_key"]},
    )

    return AssetUploadResponse(
        asset_type=asset_type,
        file_url=file_url,
        original_filename=str(saved["original_filename"]),
        content_type=str(saved["content_type"]),
        file_size=int(saved["file_size"] or 0),
        has_transparency=saved["has_transparency"] if isinstance(saved["has_transparency"], bool) else None,
        warning=str(saved["warning"]) if saved["warning"] else None,
    )
