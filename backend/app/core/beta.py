"""Porta de entrada do beta. Nenhuma chave privada é enviada ao navegador."""

import logging

from fastapi import HTTPException
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.core.config import BACKEND_ROOT, settings


# Separa a coorte de admissão das contas antigas, inclusive se já rotuladas "beta".
BETA_QUOTA_KEY = "beta_convite"


class BetaSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_ROOT / ".env", extra="ignore")

    beta_closed: bool = True
    beta_invite_days: int = Field(14, ge=1, le=365)
    beta_max_projects: int = Field(3, ge=1)
    beta_pdf_daily: int = Field(10, ge=1)
    auth_register_email_limit: int = Field(5, ge=1)
    auth_captcha_site_key: str = ""
    auth_captcha_disabled_local: bool = False


beta = BetaSettings()
if not beta.beta_closed:
    logging.getLogger("autosolar.security").warning(
        "BETA_CLOSED=false cadastro público habilitado env=%s", settings.app_env
    )


def captcha_required() -> bool:
    if (
        settings.app_env in ("development", "test")
        and beta.auth_captcha_disabled_local
        and settings.auth_captcha_provider == "none"
        and not settings.auth_captcha_secret.strip()
    ):
        return False
    if (
        settings.auth_captcha_provider == "none"
        or not settings.auth_captcha_secret.strip()
        or not beta.auth_captcha_site_key.strip()
    ):
        raise HTTPException(503, "Verificação anti-bot indisponível. Avise a administração da plataforma.")
    return True
