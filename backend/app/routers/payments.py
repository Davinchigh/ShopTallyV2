"""MoMo prompts from the till. Rules live in services.payments.

The webhook stays here only long enough to read the raw body and check Paystack's signature.
"""

import json

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..errors import AppError, Unauthorized
from ..http import http_error
from ..models import Shop
from ..schemas import MomoChargeIn, OtpIn, PaymentOut
from ..security import current_shop
from ..services import payments as payment_service
from ..services.momo import signed_by_paystack

router = APIRouter(prefix="/api/payments", tags=["payments"])


@router.post("/momo", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def send_prompt(body: MomoChargeIn, shop: Shop = Depends(current_shop), db: Session = Depends(get_db)):
    """Send a MoMo prompt for this basket. Nothing is sold until the money is confirmed."""
    try:
        return payment_service.send_prompt(db, shop, body)
    except AppError as err:
        raise http_error(err) from None


@router.get("/{reference}", response_model=PaymentOut)
def payment_status(reference: str, shop: Shop = Depends(current_shop), db: Session = Depends(get_db)):
    """Prompt status. Writes the sale once the payment is confirmed."""
    try:
        return payment_service.payment_status(db, shop, reference)
    except AppError as err:
        raise http_error(err) from None


@router.post("/{reference}/otp", response_model=PaymentOut)
def submit_otp(reference: str, body: OtpIn, shop: Shop = Depends(current_shop), db: Session = Depends(get_db)):
    """Send the code Telecel asked for."""
    try:
        return payment_service.submit_otp(db, shop, reference, body)
    except AppError as err:
        raise http_error(err) from None


@router.post("/{reference}/cancel", response_model=PaymentOut)
def cancel(reference: str, shop: Shop = Depends(current_shop), db: Session = Depends(get_db)):
    """Stop waiting at the till. A later approval can still record the sale."""
    try:
        return payment_service.cancel(db, shop, reference)
    except AppError as err:
        raise http_error(err) from None


@router.post("/paystack/webhook", include_in_schema=False)
async def paystack_webhook(request: Request, db: Session = Depends(get_db)):
    """Paystack's signed charge.success events. A bad signature is refused; a bad body is ignored."""
    settings = get_settings()
    raw = await request.body()
    if not signed_by_paystack(raw, request.headers, settings.paystack_secret_key, settings.paystack_webhook_secret):
        raise http_error(Unauthorized("Bad signature"))
    try:
        event = json.loads(raw)
    except ValueError:
        return {"ok": True}
    data = event.get("data") or {}
    if event.get("event") == "charge.success" and data.get("currency", "GHS") == "GHS":
        payment_service.record_webhook_charge(db, str(data.get("reference", "")), int(data.get("amount", 0)))
    return {"ok": True}
