from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.auth import CurrentIntegradorContext, get_current_integrador
from app.core.database import get_db
from app.schemas.sizing import QuickSizingRequest, QuickSizingResponse
from app.services.solar_engine import calculate_quick_sizing

router = APIRouter(prefix="/sizing", tags=["Engine de Dimensionamento FV"])


@router.post("/quick", response_model=QuickSizingResponse)
def quick_sizing(
    payload: QuickSizingRequest,
    db: Session = Depends(get_db),
    ctx: CurrentIntegradorContext = Depends(get_current_integrador),
) -> QuickSizingResponse:
    """Executa o dimensionamento fotovoltaico (Rápido ou Completo com equipamentos selecionados) em tempo real."""
    return calculate_quick_sizing(payload, db=db, integrador_id=ctx.integrador_id)
