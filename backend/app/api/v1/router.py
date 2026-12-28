from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.v1 import (
    art,
    auth,
    bom,
    cad,
    catalog,
    concessionarias,
    extraction,
    guided_flow,
    homologation,
    invoice_merge,
    kits,
    platform_admin,
    profile,
    projects,
    proposals,
    security_lgpd,
    sizing,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(platform_admin.router)
api_router.include_router(security_lgpd.router)
api_router.include_router(concessionarias.router)
api_router.include_router(profile.router)
api_router.include_router(extraction.router)
api_router.include_router(sizing.router)
api_router.include_router(projects.router)
api_router.include_router(invoice_merge.router)
api_router.include_router(proposals.router)
api_router.include_router(art.router)
api_router.include_router(cad.router)
api_router.include_router(homologation.router, dependencies=[Depends(catalog.protect_equipment_link)])
api_router.include_router(guided_flow.router)
api_router.include_router(kits.router)
api_router.include_router(bom.router)
