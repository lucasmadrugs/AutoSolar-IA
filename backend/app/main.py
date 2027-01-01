from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.types import ASGIApp

from app.api.v1 import admin, admin_utilities, admin_crm, admin_entitlements, crm, diagram_editor, normas_biblioteca, security_lgpd
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.upload_limit import MultipartLimit
from app.core.csrf import CookieOriginGuard
from app.core.observability import RequestTelemetry, configure_production_logs, internal_failure
from app.core.database import check_readiness, engine, get_db, verify_postgres_runtime
from app.core.security_headers import SecurityHeaders, receive_csp_report


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.private_storage_path.mkdir(parents=True, exist_ok=True)
    settings.equipment_assets_path.mkdir(parents=True, exist_ok=True)
    if settings.app_env == "production":
        from app.services.entitlement_service import validate_entitlement_hmac_config

        validate_entitlement_hmac_config()
    if engine.dialect.name == "postgresql":
        with engine.connect() as connection:
            verify_postgres_runtime(connection)
    yield


production = settings.app_env == "production"
if production:
    configure_production_logs()


class AutoSolarAPI(FastAPI):
    def build_middleware_stack(self) -> ASGIApp:
        # A camada externa também cobre os 500 gerados pelo ServerErrorMiddleware.
        return RequestTelemetry(SecurityHeaders(super().build_middleware_stack(), production=production))


app = AutoSolarAPI(
    openapi_url=None if production else "/openapi.json",
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Engine determinística de engenharia fotovoltaica (Brasil) com isolamento Multi-Tenant, "
        "criptografia LGPD (Fernet), storage privado com URLs assinadas e trilha de auditoria."
    ),
    lifespan=lifespan,
)


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    internal_failure(exc)
    return JSONResponse(
        status_code=500,
        content={"code": "internal_error", "detail": "Não foi possível concluir a solicitação. Tente novamente."},
        headers={"Cache-Control": "no-store"},
    )


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 500:
        # Reconstrói o contrato de geração sem repassar detalhes ou cabeçalhos arbitrários.
        if (exc.headers or {}).get("X-Generation-State") == "failed":
            internal_failure(exc)
            return JSONResponse(
                status_code=500,
                content={"detail": {"code": "generation_failed", "message": "Falha na geração. Tente novamente."}},
                headers={"Cache-Control": "no-store", "X-Generation-State": "failed"},
            )
        return await unexpected_error(request, exc)
    # Preserva erros de domínio, desafios de autenticação e Retry-After.
    return await http_exception_handler(request, exc)


app.add_middleware(MultipartLimit)
app.add_middleware(CookieOriginGuard, origins=settings.cors_origins_list)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=[
        "Content-Type",
        "Authorization",
        "X-Declaracao",
        "X-Requested-With",
        "X-Admin-Search",
        "X-Admin-Cnpj",
        "X-Confirm-Free-Project",
        "If-Match",
        "X-Project-Version",
        "X-Mutation-Id",
        "X-Idempotency-Key",
        "X-Autosave-Draft",
        "X-Draft-Etapa",
        "X-Draft-Subetapa",
    ],
    expose_headers=["X-Project-Version", "ETag", "X-Idempotent-Replay", "X-Correlation-ID", "X-Generation-State", "X-Upload-Error", "X-Upload-Scan"],
)

app.add_api_route(
    "/api/csp-report", receive_csp_report, methods=["POST"], include_in_schema=False
)

# Catálogo público de datasheets/INMETRO de referência (documentos de clientes ficam em storage 100% privado!)
app.mount(
    "/equipment-assets",
    StaticFiles(directory=str(settings.equipment_assets_path)),
    name="equipment-assets",
)

app.include_router(api_router, prefix=settings.api_v1_prefix)
# Rotas expostas diretamente sob /api
app.include_router(crm.router, prefix="/api")
app.include_router(diagram_editor.router, prefix="/api")
app.include_router(security_lgpd.router, prefix="/api")
app.include_router(normas_biblioteca.router, prefix="/api")
app.include_router(admin_utilities.router, prefix="/api")
app.include_router(admin.router, prefix="/api")
app.include_router(admin_crm.router, prefix="/api")
app.include_router(admin_entitlements.router, prefix="/api")


@app.get("/live", tags=["Sistema"])
def liveness():
    return JSONResponse({"status": "ok"}, headers={"Cache-Control": "no-store"})


@app.get("/health", tags=["Sistema"])
@app.get("/ready", tags=["Sistema"])
def readiness(db: Session = Depends(get_db)):
    try:
        if check_readiness(db):
            return liveness()
    except Exception:
        # Falhas de conexão podem conter credenciais ou detalhes internos.
        pass
    return JSONResponse({"status": "unavailable"}, status_code=503, headers={"Cache-Control": "no-store"})
