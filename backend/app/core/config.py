from __future__ import annotations

import os
import secrets
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Configurações centralizadas da API AutoSolar IA (Multi-Tenant + LGPD + Nuvem)."""

    app_env: Literal["development", "test", "staging", "production"] = "development"
    app_name: str = "AutoSolar IA Engine API"
    app_version: str = "2.0.0-multitenant-lgpd"
    api_v1_prefix: str = "/api/v1"

    # Banco de dados: SQLite local gratuito por padrão; PostgreSQL (Supabase/Neon/RDS) via DATABASE_URL
    database_url: str = Field(default=f"sqlite:///{(BACKEND_ROOT / 'autosolar.db').as_posix()}", repr=False, exclude=True)
    db_pool_size: int = Field(10, ge=1, le=100)
    db_max_overflow: int = Field(20, ge=0, le=100)
    db_pool_timeout_seconds: int = Field(30, ge=1, le=120)
    db_connect_timeout_seconds: int = Field(10, ge=2, le=120)
    db_tenant_statement_timeout_ms: int = Field(30000, ge=1, le=300000)
    upload_dir: str = str(BACKEND_ROOT / "uploads")
    private_storage_dir: str = str(BACKEND_ROOT / "private_storage")
    equipment_assets_dir: str = str(BACKEND_ROOT / "assets" / "equipamentos")
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Autenticação JWT HttpOnly com emissor/audiência validados e cookies seguros
    jwt_secret_key: str = Field(default="", repr=False, exclude=True)
    jwt_issuer: str = "autosolar-ia"
    jwt_audience: str = "autosolar-api"
    resend_api_key: str = Field(default="", repr=False, exclude=True)
    password_reset_from: str = ""
    transactional_email_provider: Literal["disabled", "recovery_only", "resend"] = "recovery_only"
    transactional_email_from: str = ""
    public_web_url: str = ""
    jwt_access_token_minutes: int = 30
    jwt_refresh_token_days: int = 14
    session_max_days: int = Field(default=30, ge=1)
    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    # Descontinuado na P1.2 (fallback JWT Supabase removido por segurança; mantido apenas para evitar vazamento se definido no ambiente)
    supabase_jwt_secret: str | None = Field(default=None, repr=False, exclude=True)

    # Criptografia LGPD (Fernet) — em produção informar LGPD_ENCRYPTION_KEY no ambiente
    lgpd_encryption_key: str | None = Field(default=None, repr=False, exclude=True)

    # Chave HMAC independente e versionada para hashes do livro de concessões (rotação sem perder direitos)
    entitlement_hmac_key: str | None = Field(default=None, repr=False, exclude=True)
    entitlement_hmac_key_version: str = "v1"
    entitlement_hmac_legacy_keys: str = Field(default="", repr=False, exclude=True)

    # Storage Privado com URLs Assinadas (local_private gratuito | supabase | s3 / Cloudflare R2)
    storage_backend: Literal["local_private", "supabase", "s3"] = "local_private"
    signed_url_ttl_seconds: int = 600  # 10 minutos

    # Supabase Storage (opcional — camada gratuita 1 GB -> Pro)
    supabase_url: str | None = None
    supabase_service_role_key: str | None = Field(default=None, repr=False, exclude=True)
    supabase_storage_bucket: str = "autosolar-private"

    # S3 / Cloudflare R2 (opcional — R2 oferece 10 GB grátis sem egress)
    s3_endpoint_url: str | None = None
    s3_access_key_id: str | None = Field(default=None, repr=False, exclude=True)
    s3_secret_access_key: str | None = Field(default=None, repr=False, exclude=True)
    s3_bucket_name: str = "autosolar-private"
    s3_region: str = "sa-east-1"

    # Chaves opcionais para extração assistida por LLM/Vision
    openai_api_key: str | None = Field(default=None, repr=False, exclude=True)
    gemini_api_key: str | None = Field(default=None, repr=False, exclude=True)

    # Proxies reversos confiáveis (Render Edge -> Next.js 127.0.0.1 -> FastAPI 127.0.0.1)
    trusted_proxies: str = "127.0.0.1/32,::1/128"
    trusted_proxy_hops: int = 0

    # Proteção contra abuso em autenticação (rate limit persistente + backoff + anti-bot opcional)
    auth_rate_limit_window_seconds: int = 900
    auth_login_ip_limit: int = 30
    auth_login_account_max_failures: int = 5
    auth_login_challenge_threshold: int = 5
    auth_register_ip_limit: int = 10
    auth_refresh_ip_limit: int = 60
    auth_recovery_ip_limit: int = 20
    auth_recovery_email_limit: int = 3
    auth_reset_ip_limit: int = 20
    auth_register_uniform_response: bool = False
    auth_captcha_provider: Literal["none", "turnstile", "hcaptcha"] = "none"
    auth_captcha_secret: str = Field(default="", repr=False, exclude=True)

    # Quotas por tenant/usuário, limites de concorrência e sincronização global (P1.1)
    quota_free_max_projects: int = 50
    quota_free_max_files: int = 300
    quota_free_max_storage_bytes: int = 500 * 1024 * 1024  # 500 MB
    quota_free_ocr_daily: int = 60
    quota_free_pdf_daily: int = 200
    quota_free_zip_daily: int = 50
    quota_free_cad_daily: int = 300
    quota_free_libreoffice_daily: int = 40
    quota_free_external_daily: int = 100
    quota_user_hourly_limit: int = 60
    guard_max_concurrency_libreoffice: int = 1
    invoice_ocr_enabled: bool = False
    project_upload_max_files: int = Field(100, ge=1)
    project_upload_max_bytes: int = Field(150 * 1024 * 1024, ge=1)
    upload_scan_required: bool = False  # obrigatório em produção e staging, mesmo com false
    # String para que uma data inválida bloqueie o upload sem impedir o boot.
    upload_scan_exception_until: str = ""
    upload_scan_timeout_seconds: float = Field(15, gt=0, le=120)
    # Custos operacionais, independentes de plano. Zero mantém IA paga fechada.
    ai_call_max_cents: int = Field(0, ge=0, le=2_147_483_647)
    ai_tenant_daily_cents: int = Field(0, ge=0)
    ai_tenant_monthly_cents: int = Field(0, ge=0)
    ai_user_daily_cents: int = Field(0, ge=0)
    ai_user_monthly_cents: int = Field(0, ge=0)
    ai_tenant_daily_calls: int = Field(60, ge=0)
    ai_tenant_monthly_calls: int = Field(1800, ge=0)
    ai_user_daily_calls: int = Field(60, ge=0)
    ai_user_monthly_calls: int = Field(1800, ge=0)
    generation_timeout_seconds: float = Field(120, gt=0, le=3600)
    guard_max_concurrency_ocr: int = 2
    guard_max_concurrency_pdf: int = 2
    guard_max_concurrency_zip: int = 2
    guard_max_concurrency_cad: int = 4
    guard_max_concurrency_external: int = 4
    guard_acquire_timeout_seconds: float = 1.0
    guard_libreoffice_timeout_seconds: int = 60
    global_sync_cooldown_seconds: int = 300
    global_sync_lock_ttl_seconds: int = 300

    # Rate limit e tetos duros do painel administrativo somente leitura (/api/admin/*)
    admin_rate_limit_window_seconds: int = 60
    admin_read_rate_limit: int = 120
    admin_search_rate_limit: int = 30
    admin_search_max_scan_rows: int = 500
    admin_search_max_matches: int = 200
    admin_2fa_required: bool = False
    admin_max_page: int = 500
    admin_max_offset: int = 10_000

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )

    @model_validator(mode="after")
    def _require_private_jwt_key(self) -> "Settings":
        if self.jwt_secret_key.strip():
            return self
        if not self.database_url.startswith("sqlite") or self.cookie_secure:
            raise ValueError("Configure JWT_SECRET_KEY no ambiente privado do backend.")
        # Persistir entre reinícios locais, pois a chave também pode proteger dados em disco.
        path = BACKEND_ROOT / ".env.jwt"
        try:
            with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as stream:
                stream.write(secrets.token_urlsafe(48))
        except FileExistsError:
            pass
        self.jwt_secret_key = path.read_text(encoding="utf-8").strip()
        if not self.jwt_secret_key:
            raise ValueError("Configuração JWT local vazia.")
        return self

    @model_validator(mode="after")
    def _auto_activate_cloud_storage(self) -> "Settings":
        # Se STORAGE_BACKEND não foi fixado explicitamente, ativa Supabase Storage automaticamente quando configurado
        explicit_backend = "storage_backend" in self.model_fields_set or bool(os.environ.get("STORAGE_BACKEND"))
        if not explicit_backend and self.supabase_url and self.supabase_service_role_key:
            self.storage_backend = "supabase"
        return self

    @model_validator(mode="after")
    def _validate_production_security(self) -> "Settings":
        from urllib.parse import urlsplit

        if self.app_env == "production":
            if (self.auth_captcha_provider != "none") != bool(self.auth_captcha_secret.strip()):
                raise ValueError("AUTH_CAPTCHA_PROVIDER e AUTH_CAPTCHA_SECRET devem ser configurados juntos.")
            explicit_cookie_secure = (
                "cookie_secure" in self.model_fields_set or bool(os.environ.get("COOKIE_SECURE"))
            )
            if not explicit_cookie_secure:
                self.cookie_secure = True
            if not self.cookie_secure:
                raise ValueError("APP_ENV=production exige COOKIE_SECURE=true.")
        schemes = {"https"} if self.app_env in ("production", "staging") else {"http", "https"}
        if not self.cors_origins_list:
            raise ValueError("CORS_ORIGINS deve incluir a origem da aplicação.")
        for origin in self.cors_origins_list:
            if "*" in origin:
                raise ValueError("CORS_ORIGINS não permite wildcard com credenciais.")
            try:
                parsed = urlsplit(origin)
                port = parsed.port
                host = parsed.hostname or ""
            except ValueError:
                raise ValueError("CORS_ORIGINS contém uma origem inválida.") from None
            authority = f"[{host}]" if ":" in host else host
            if port is not None:
                authority += f":{port}"
            if (parsed.scheme not in schemes or not host or port == 0
                    or not all(c.isascii() and (c.isalnum() or c in ".-:") for c in host)
                    or origin != f"{parsed.scheme}://{authority}"):
                raise ValueError("CORS_ORIGINS exige origens exatas, sem caminho ou credenciais.")
        if self.cookie_samesite == "none" and not self.cookie_secure:
            raise ValueError("COOKIE_SAMESITE=none exige COOKIE_SECURE=true.")
        return self

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def upload_path(self) -> Path:
        path = Path(self.upload_dir)
        if not path.is_absolute():
            path = (BACKEND_ROOT / path).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def private_storage_path(self) -> Path:
        path = Path(self.private_storage_dir)
        if not path.is_absolute():
            path = (BACKEND_ROOT / path).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def supabase_base_url(self) -> str | None:
        """Normaliza SUPABASE_URL para a origem limpa (`https://<ref>.supabase.co`), removendo sufixos como `/rest/v1/`."""
        if not self.supabase_url:
            return None
        from urllib.parse import urlparse

        raw = self.supabase_url.strip()
        if not raw:
            return None
        parsed = urlparse(raw)
        if parsed.scheme and parsed.netloc:
            return f"{parsed.scheme}://{parsed.netloc}"
        return raw.rstrip("/")

    @property
    def equipment_assets_path(self) -> Path:
        path = Path(self.equipment_assets_dir)
        if not path.is_absolute():
            path = (BACKEND_ROOT / path).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path


settings = Settings()
