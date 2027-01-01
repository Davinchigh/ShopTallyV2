"""Upload a MoMo statement and get matches and flags. Rules live in services.reconciliation."""

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from ..db import get_db
from ..errors import AppError
from ..http import http_error
from ..models import Shop
from ..schemas import ReconciliationOut
from ..security import current_shop
from ..services.reconciliation import MAX_BYTES, reconcile_statement

router = APIRouter(prefix="/api/reconciliation", tags=["reconciliation"])


@router.post("", response_model=ReconciliationOut)
async def reconcile_statement_route(
    file: UploadFile = File(..., description="MoMo statement exported as CSV"),
    shop: Shop = Depends(current_shop),
    db: Session = Depends(get_db),
):
    """Read the uploaded CSV and match it to this shop's wallet MoMo sales."""
    raw = await file.read(MAX_BYTES + 1)
    try:
        return reconcile_statement(db, shop, raw)
    except AppError as err:
        raise http_error(err) from None
