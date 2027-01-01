from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import (
    account_backup,
    art,
    auth,
    bom,
    cad,
    concessionarias,
    entitlements,
    extraction,
    guided_flow,
    homologation,
    invoice_merge,
    kits,
    platform_admin,
    profile,
    projects,
    project_review,
    proposals,
    privacy_rights,
    second_factor,
    security_lgpd,
    sizing,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(second_factor.router)
api_router.include_router(platform_admin.router)
api_router.include_router(privacy_rights.router)
api_router.include_router(security_lgpd.router)
api_router.include_router(concessionarias.router)
api_router.include_router(profile.router)
api_router.include_router(account_backup.router)
api_router.include_router(extraction.router)
api_router.include_router(sizing.router)
api_router.include_router(projects.router)
api_router.include_router(project_review.router)
api_router.include_router(entitlements.router)
api_router.include_router(invoice_merge.router)
api_router.include_router(proposals.router)
api_router.include_router(art.router)
api_router.include_router(cad.router)
api_router.include_router(homologation.router)
api_router.include_router(guided_flow.router)
api_router.include_router(kits.router)
api_router.include_router(bom.router)
