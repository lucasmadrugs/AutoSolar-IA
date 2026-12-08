from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.technical_profile import TechnicalProfile
from app.schemas.technical_profile import (
    AssetUploadResponse,
    TechnicalProfileResponse,
    TechnicalProfileUpsert,
)
from app.services.storage_service import save_uploaded_file

router = APIRouter(prefix="/profile", tags=["Meu Perfil Técnico"])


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
        is_complete=_is_profile_complete(profile),
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


def _get_or_create_singleton_profile(db: Session) -> TechnicalProfile:
    profile = db.execute(select(TechnicalProfile).limit(1)).scalar_one_or_none()
    if profile is None:
        profile = TechnicalProfile()
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


@router.get("", response_model=TechnicalProfileResponse)
def get_technical_profile(db: Session = Depends(get_db)) -> TechnicalProfileResponse:
    """Retorna o perfil técnico persistido da integradora."""
    profile = _get_or_create_singleton_profile(db)
    return _to_response(profile)


@router.put("", response_model=TechnicalProfileResponse)
def upsert_technical_profile(
    payload: TechnicalProfileUpsert,
    db: Session = Depends(get_db),
) -> TechnicalProfileResponse:
    """Salva ou atualiza os dados da empresa e do responsável técnico."""
    profile = _get_or_create_singleton_profile(db)

    profile.company_name = payload.company_name.strip()
    profile.cnpj = payload.cnpj.strip()
    profile.phone = payload.phone.strip()
    profile.address = payload.address.strip()
    if payload.logo_url is not None:
        profile.logo_url = payload.logo_url

    profile.engineer_name = payload.engineer_name.strip()
    profile.professional_title = payload.professional_title.strip()
    profile.registration_number = payload.registration_number.strip()
    profile.rnp = payload.rnp.strip()
    if payload.signature_url is not None:
        profile.signature_url = payload.signature_url

    db.commit()
    db.refresh(profile)
    return _to_response(profile)


@router.post("/upload/{asset_type}", response_model=AssetUploadResponse)
async def upload_profile_asset(
    asset_type: Literal["logo", "signature"],
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> AssetUploadResponse:
    """Realiza upload do logotipo da empresa ou da assinatura PNG transparente do responsável técnico."""
    saved = await save_uploaded_file(file, category=asset_type)
    profile = _get_or_create_singleton_profile(db)

    file_url = str(saved["file_url"])
    if asset_type == "logo":
        profile.logo_url = file_url
    else:
        profile.signature_url = file_url

    db.commit()

    return AssetUploadResponse(
        asset_type=asset_type,
        file_url=file_url,
        original_filename=str(saved["original_filename"]),
        content_type=str(saved["content_type"]),
        file_size=int(saved["file_size"] or 0),
        has_transparency=saved["has_transparency"] if isinstance(saved["has_transparency"], bool) else None,
        warning=str(saved["warning"]) if saved["warning"] else None,
    )
