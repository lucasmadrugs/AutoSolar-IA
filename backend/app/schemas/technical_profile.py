from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.proposal import ProfileProposalBranding


ProfessionalTitle = Literal[
    "Engenheiro Eletricista",
    "Técnico em Eletrotécnica",
    "Engenheiro de Energia",
    "Engenheiro de Controle e Automação",
]


class TechnicalProfileBase(BaseModel):
    # Dados da Empresa
    company_name: str = Field(..., min_length=2, max_length=200, description="Razão Social da integradora")
    cnpj: str = Field(..., min_length=11, max_length=20, description="CNPJ da empresa")
    logo_url: str | None = Field(default=None, max_length=500)
    phone: str = Field(..., min_length=8, max_length=30)
    address: str = Field(..., min_length=5, max_length=500)

    # Dados do Responsável Técnico
    engineer_name: str = Field(..., min_length=3, max_length=200)
    professional_title: str = Field(default="Engenheiro Eletricista", max_length=120)
    registration_number: str = Field(..., min_length=3, max_length=60, description="Nº Registro CREA/CFT")
    rnp: str = Field(default="", max_length=40, description="Registro Nacional do Profissional")
    signature_url: str | None = Field(default=None, max_length=500)
    proposal_branding: ProfileProposalBranding | None = Field(default=None)


class TechnicalProfileUpsert(TechnicalProfileBase):
    pass


class TechnicalProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    company_name: str
    cnpj: str
    logo_url: str | None
    phone: str
    address: str
    engineer_name: str
    professional_title: str
    registration_number: str
    rnp: str
    signature_url: str | None
    proposal_branding: ProfileProposalBranding = Field(default_factory=ProfileProposalBranding)
    is_complete: bool = False
    created_at: datetime | None = None
    updated_at: datetime | None = None


class AssetUploadResponse(BaseModel):
    asset_type: Literal["logo", "signature"]
    file_url: str
    original_filename: str
    content_type: str
    file_size: int
    has_transparency: bool | None = None
    warning: str | None = None
