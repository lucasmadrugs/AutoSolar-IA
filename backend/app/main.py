from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.database import SessionLocal, init_db
from app.services.equipment_library import ensure_default_equipment_library


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    settings.upload_path.mkdir(parents=True, exist_ok=True)
    settings.equipment_assets_path.mkdir(parents=True, exist_ok=True)
    db = SessionLocal()
    try:
        ensure_default_equipment_library(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Engine determinística de engenharia fotovoltaica (Brasil), extração inteligente de faturas "
        "e gestão técnica da plataforma SaaS AutoSolar IA."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/uploads", StaticFiles(directory=str(settings.upload_path)), name="uploads")
app.mount(
    "/equipment-assets",
    StaticFiles(directory=str(settings.equipment_assets_path)),
    name="equipment-assets",
)
app.include_router(api_router, prefix=settings.api_v1_prefix)


@app.get("/health", tags=["Sistema"])
def healthcheck() -> dict[str, str]:
    db_dialect = "sqlite" if settings.database_url.startswith("sqlite") else "postgresql"
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": settings.app_version,
        "database_dialect": db_dialect,
    }
