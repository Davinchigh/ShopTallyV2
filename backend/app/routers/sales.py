"""Record and list sales, and the daily report. Rules live in services.sales."""

from datetime import datetime

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from ..db import get_db
from ..errors import AppError
from ..http import http_error
from ..models import Shop
from ..schemas import DailySummary, SaleIn, SaleOut
from ..security import current_shop
from ..services import sales as sale_service

router = APIRouter(prefix="/api", tags=["sales"])


@router.post("/sales", response_model=SaleOut, status_code=status.HTTP_201_CREATED)
def record_sale(body: SaleIn, shop: Shop = Depends(current_shop), db: Session = Depends(get_db)):
    """Record a cash sale or a MoMo payment the customer already sent."""
    try:
        return sale_service.record_sale(db, shop, body)
    except AppError as err:
        raise http_error(err) from None


@router.get("/sales", response_model=list[SaleOut])
def list_sales(
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = Query(100, ge=1, le=500),
    shop: Shop = Depends(current_shop),
    db: Session = Depends(get_db),
):
    """Sales for this shop, newest first."""
    return sale_service.list_sales(db, shop, start, end, limit)


@router.get("/reports/daily", response_model=DailySummary)
def daily_summary(day: str | None = None, shop: Shop = Depends(current_shop), db: Session = Depends(get_db)):
    """Totals and low stock for one day."""
    try:
        return sale_service.daily_summary(db, shop, day)
    except AppError as err:
        raise http_error(err) from None
