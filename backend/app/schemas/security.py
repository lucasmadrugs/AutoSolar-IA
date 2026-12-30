from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any

from fastapi import Depends, Request
from pydantic import BaseModel, ConfigDict, Field, SecretStr, StrictBool
from sqlalchemy.orm import Session

from app.core.auth import extract_client_ip
from app.core.database import get_db
from app.services.beta_access import guard_registration
from app.services import legal_acceptance


class MarketingPreference(BaseModel):
    marketing_email: StrictBool


class RegistrationBody(BaseModel):
    acceptances: list[legal_acceptance.Confirmation] = Field(min_length=3, max_length=3)
    invite_code: str = Field(default="", max_length=128, repr=False)
    marketing_email: StrictBool = False
    nome_empresa: str = Field(..., min_length=2, max_length=200)
    cnpj: str = Field(default="", max_length=24)
    nome_usuario: str = Field(..., min_length=2, max_length=200)
    email: str = Field(..., min_length=5, max_length=200)
    password: str = Field(..., min_length=8, max_length=128)
    captcha_token: str | None = Field(default=None, max_length=4096)


def checked_registration(payload: RegistrationBody, request: Request, db: Session = Depends(get_db)) -> RegistrationBody:
    legal_acceptance.validate(payload.acceptances, list(legal_acceptance.CURRENT))
    guard_registration(db, payload, extract_client_ip(request))
    return payload


# A rota original recebe o corpo validado e a mesma sessão (cache de Depends).
RegisterIntegradorRequest = Annotated[RegistrationBody, Depends(checked_registration)]


class LoginRequest(BaseModel):
    code: SecretStr = Field(default=SecretStr(""), max_length=64)
    email: str = Field(..., min_length=5, max_length=200)
    password: str = Field(..., min_length=1, max_length=128)
    captcha_token: str | None = Field(default=None, max_length=4096)


class AuthUserInfo(BaseModel):
    admin_mfa_pending: bool = False
    pending_legal: list[str] | None = None
    usuario_id: str
    nome: str
    email: str
    role: str
    platform_role: str | None = None
    platform_permissions: list[str] = Field(default_factory=list)
    integrador_id: str
    nome_empresa: str
    cnpj: str
    plano: str
    profile_complete: bool = False


class PlatformRoleUpdateRequest(BaseModel):
    current_password: SecretStr = Field(default=SecretStr(""), max_length=128)
    confirmation: str = Field(default="", max_length=16)
    code: SecretStr = Field(default=SecretStr(""), max_length=64)
    platform_role: str | None = Field(default=None, max_length=32)


class PlatformRoleUpdateResponse(BaseModel):
    usuario_id: str
    integrador_id: str
    old_platform_role: str | None
    new_platform_role: str | None
    platform_permissions: list[str] = Field(default_factory=list)


class AuthSessionResponse(BaseModel):
    authenticated: bool = True
    user: AuthUserInfo


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


class ActiveSessionResponse(BaseModel):
    session_id: str
    created_at: datetime
    last_used_at: datetime
    expires_at: datetime
    user_agent: str
    is_current: bool = False


class ClienteResponse(BaseModel):
    id: str
    integrador_id: str
    nome: str
    cpf_cnpj: str
    telefone: str
    email: str
    endereco_completo: str
    anonimizado_lgpd: bool
    anonimizado_em: datetime | None
    created_at: datetime


class ClienteAnonymizeResponse(BaseModel):
    cliente_id: str
    anonimizado_lgpd: bool
    anonimizado_em: datetime
    projetos_afetados: int
    arquivos_excluidos: int
    mensagem: str


class DocumentDownloadUrlResponse(BaseModel):
    document_id: str
    original_filename: str
    content_type: str
    storage_provider: str
    storage_key: str
    download_url: str
    expires_in_seconds: int
    expires_at: datetime


class AuditLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    integrador_id: str
    usuario_id: str | None
    acao: str
    entidade: str
    entidade_id: str | None
    timestamp: datetime
    ip: str
    detalhes: dict[str, Any] = Field(default_factory=dict)
