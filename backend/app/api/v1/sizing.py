from __future__ import annotations

from fastapi import APIRouter

from app.schemas.sizing import QuickSizingRequest, QuickSizingResponse
from app.services.solar_engine import calculate_quick_sizing

router = APIRouter(prefix="/sizing", tags=["Engine de Dimensionamento FV"])


@router.post("/quick", response_model=QuickSizingResponse)
def quick_sizing(payload: QuickSizingRequest) -> QuickSizingResponse:
    """Executa o dimensionamento fotovoltaico determinístico em tempo real."""
    return calculate_quick_sizing(payload)
