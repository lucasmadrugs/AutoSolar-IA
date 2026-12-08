from __future__ import annotations

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Configurações centralizadas da API AutoSolar IA."""

    app_name: str = "AutoSolar IA Engine API"
    app_version: str = "1.0.0-etapa1"
    api_v1_prefix: str = "/api/v1"

    # SQLite por padrão; aceita postgresql+psycopg://... sem alterações de código
    database_url: str = f"sqlite:///{(BACKEND_ROOT / 'autosolar.db').as_posix()}"
    upload_dir: str = str(BACKEND_ROOT / "uploads")
    equipment_assets_dir: str = str(BACKEND_ROOT / "assets" / "equipamentos")
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Chaves opcionais para extração assistida por LLM/Vision
    openai_api_key: str | None = None
    gemini_api_key: str | None = None

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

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
    def equipment_assets_path(self) -> Path:
        path = Path(self.equipment_assets_dir)
        if not path.is_absolute():
            path = (BACKEND_ROOT / path).resolve()
        path.mkdir(parents=True, exist_ok=True)
        return path


settings = Settings()
