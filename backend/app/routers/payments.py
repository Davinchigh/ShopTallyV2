"""MoMo prompts from the till.

1. POST /api/payments/momo prices the basket, checks stock and sends the prompt. Nothing is sold yet.
2. The till asks GET /api/payments/{reference} every few seconds; Paystack also calls the webhook.
3. Whichever learns first that the money landed writes the sale. A guarded UPDATE makes sure only one of
   them can, so a payment never becomes two sales.
"""

import json
import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ..config import DEMO_EMAIL, get_settings
from ..db import get_db
from ..models import Payment, PaymentMethod, PaymentStatus, Sale, Shop, utcnow
from ..schemas import MomoChargeIn, OtpIn, PaymentOut
from ..security import current_shop
from ..services.momo import (
    NETWORK_NAMES,
    Outcome,
    Paystack,
    PhoneError,
    ProviderError,
    Simulator,
    ghana_phone,
    signed_by_paystack,
)
from .sales import take_stock, write_sale

router = APIRouter(prefix="/api/payments", tags=["payments"])

RECHECK_SECONDS = 8  # Paystack asks for at least 10 s between checks; the till polls more often, so space them out
GIVE_UP_AFTER = timedelta(minutes=4)  # networks drop an unanswered prompt after 180 s

# At most this many prompts per shop per window, so a stolen login can't spam strangers' phones.
# Counted in the database, so it holds across serverless instances. The demo's simulated prompts are exempt.
MAX_PROMPTS, PROMPT_WINDOW = 30, timedelta(minutes=10)
# And across all shops together, because sign-up is open and each new account brings its own allowance.
SITE_MAX_PROMPTS = 100


def _allow_prompt(db: Session, shop: Shop) -> bool:
    if shop.email == DEMO_EMAIL:
        return True
    since = utcnow() - PROMPT_WINDOW
    recent = db.scalar(select(func.count(Payment.id)).where(Payment.shop_id == shop.id, Payment.created_at >= since))
    if (recent or 0) >= MAX_PROMPTS:
        return False
    if provider_for(shop).name == "simulator":
        return True
    everyone = db.scalar(select(func.count(Payment.id)).where(Payment.provider == "paystack", Payment.created_at >= since))
    return (everyone or 0) < SITE_MAX_PROMPTS


def provider_for(shop: Shop | None, name: str | None = None):
    """The demo shop, and any install without a Paystack key, always use the simulator."""
    key = get_settings().paystack_secret_key
    if name == "simulator" or not key or (shop is not None and shop.email == DEMO_EMAIL):
        return Simulator()
    return Paystack(key)


TIMED_OUT = "The customer didn't approve in time"
CHECKING = "Checking whether the prompt went through"
UNCONFIRMED = "Couldn't reach Paystack to confirm. Check the Paystack dashboard before charging again"


def _out(p: Payment, db: Session) -> PaymentOut:
    sale = db.get(Sale, p.sale_id) if p.sale_id else None
    return PaymentOut(
        reference=p.reference,
        status=p.status,
        message=p.message,
        network=NETWORK_NAMES.get(p.network, p.network),
        phone=p.phone,
        amount_pesewas=p.amount_pesewas,
        test_mode=p.provider == "simulator" or get_settings().paystack_secret_key.startswith("sk_test_"),
        simulated=p.provider == "simulator",
        # Only a prompt the till stopped watching can still be approved on the phone (Paystack allows 180 s).
        may_still_pay=p.provider != "simulator"
        and (p.status == PaymentStatus.cancelled or (p.status == PaymentStatus.failed and p.message in (TIMED_OUT, UNCONFIRMED))),
        sale_id=sale.id if sale else None,
        sale_total_pesewas=sale.total_pesewas if sale else None,
    )


def complete(db: Session, payment: Payment, paid_pesewas: int | None) -> None:
    """Writes the sale for a confirmed payment, once. Safe to call from the webhook and the poll at the same time."""
    if paid_pesewas is not None and paid_pesewas != payment.amount_pesewas:
        db.execute(
            update(Payment)
            .where(Payment.id == payment.id, Payment.status != PaymentStatus.paid)
            .values(
                status=PaymentStatus.failed,
                message=f"Paid {paid_pesewas / 100:.2f}, sale was {payment.amount_pesewas / 100:.2f}. Check with the customer.",
            )
        )
        db.commit()
        return
    # The UPDATE is the lock: only the caller that flips the row to paid goes on to write the sale.
    won = db.execute(
        update(Payment).where(Payment.id == payment.id, Payment.status != PaymentStatus.paid).values(status=PaymentStatus.paid)
    ).rowcount
    if not won:
        db.rollback()
        return
    shop = db.get(Shop, payment.shop_id)
    basket = json.loads(payment.basket)  # [product_id, quantity, price charged]
    wanted, products = take_stock(db, shop, [(int(pid), int(qty)) for pid, qty, _ in basket], allow_short=True)
    short = [products[pid].name for pid, qty in wanted.items() if products[pid].stock < qty]
    keep_phone = payment.phone if payment.provider != "simulator" else None  # the shared demo keeps no numbers
    prices = {int(pid): int(price) for pid, _, price in basket}
    sale = write_sale(db, shop, wanted, products, PaymentMethod.momo, payment.reference, keep_phone, prices=prices)
    note = f"Paid. Stock ran out of {', '.join(short)} while waiting; check your count." if short else "Paid"
    db.execute(update(Payment).where(Payment.id == payment.id).values(sale_id=sale.id, message=note))
    db.commit()


def _apply(db: Session, payment: Payment, outcome) -> None:
    if outcome.status == "paid":
        complete(db, payment, outcome.amount_pesewas)
    else:
        new = {"pending": PaymentStatus.pending, "otp": PaymentStatus.otp, "failed": PaymentStatus.failed}[outcome.status]
        values = {"status": new, "checked_at": utcnow()}
        if outcome.message:
            values["message"] = outcome.message
        db.execute(update(Payment).where(Payment.id == payment.id, Payment.status != PaymentStatus.paid).values(**values))
        db.commit()
    db.refresh(payment)


def _mine(db: Session, shop: Shop, reference: str) -> Payment:
    payment = db.scalar(select(Payment).where(Payment.reference == reference, Payment.shop_id == shop.id))
    if not payment:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No such payment")
    return payment


@router.post("/momo", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def send_prompt(body: MomoChargeIn, shop: Shop = Depends(current_shop), db: Session = Depends(get_db)):
    try:
        phone, network = ghana_phone(body.phone)
    except PhoneError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(e)) from None
    wanted, products = take_stock(db, shop, [(i.product_id, i.quantity) for i in body.items])
    amount = sum(products[pid].price_pesewas * qty for pid, qty in wanted.items())
    db.rollback()  # release the row locks: nothing is sold until the money lands
    if not _allow_prompt(db, shop):
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many prompts in a few minutes. Wait a little and try again.")

    provider = provider_for(shop)
    # The simulator never needs the real number, so the shared demo stores only its shape.
    stored = phone if provider.name != "simulator" else phone[:3] + "xxx" + phone[6:]
    payment = Payment(
        shop_id=shop.id,
        reference=f"st{shop.id}-{secrets.token_hex(8)}",
        provider=provider.name,
        network=network,
        phone=stored,
        amount_pesewas=amount,
        basket=json.dumps([[pid, qty, products[pid].price_pesewas] for pid, qty in sorted(wanted.items())]),
    )
    db.add(payment)
    db.commit()
    try:
        outcome = provider.charge(payment.reference, amount, phone, network, shop.email)
    except ProviderError:
        # A call that timed out may still have reached the phone, so keep waiting and let the checks decide.
        payment.message, payment.checked_at = CHECKING, utcnow()
        db.commit()
        return _out(payment, db)
    _apply(db, payment, outcome)
    return _out(payment, db)


@router.get("/{reference}", response_model=PaymentOut)
def payment_status(reference: str, shop: Shop = Depends(current_shop), db: Session = Depends(get_db)):
    payment = _mine(db, shop, reference)
    now = utcnow()
    if payment.status == PaymentStatus.pending:
        provider = provider_for(shop, payment.provider)
        last = payment.checked_at
        due = provider.name == "simulator" or not last or (now - last).total_seconds() >= RECHECK_SECONDS
        if due:
            try:
                outcome = provider.check(payment.reference, payment.amount_pesewas, payment.phone, payment.created_at, now)
            except ProviderError:
                outcome = None
            if now - payment.created_at > GIVE_UP_AFTER:
                if outcome is None:  # Paystack still unreachable: stop the till waiting, but don't call it a decline
                    outcome = Outcome("failed", UNCONFIRMED)
                elif outcome.status == "pending":
                    outcome.status, outcome.message = "failed", TIMED_OUT
            if outcome:
                _apply(db, payment, outcome)
    return _out(payment, db)


@router.post("/{reference}/otp", response_model=PaymentOut)
def submit_otp(reference: str, body: OtpIn, shop: Shop = Depends(current_shop), db: Session = Depends(get_db)):
    payment = _mine(db, shop, reference)
    if payment.status != PaymentStatus.otp:
        raise HTTPException(status.HTTP_409_CONFLICT, "This payment isn't waiting for a code")
    try:
        outcome = provider_for(shop, payment.provider).submit_otp(payment.reference, body.otp)
    except ProviderError as e:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(e)) from None
    if outcome.status == "pending":
        payment.created_at = utcnow()  # the customer's approval clock starts now
        db.commit()
    _apply(db, payment, outcome)
    return _out(payment, db)


@router.post("/{reference}/cancel", response_model=PaymentOut)
def cancel(reference: str, shop: Shop = Depends(current_shop), db: Session = Depends(get_db)):
    """Stops waiting at the till. If the customer approves anyway, the webhook still records the sale."""
    payment = _mine(db, shop, reference)
    db.execute(
        update(Payment)
        .where(Payment.id == payment.id, Payment.status.in_([PaymentStatus.pending, PaymentStatus.otp]))
        .values(status=PaymentStatus.cancelled, message="Cancelled at the till")
    )
    db.commit()
    db.refresh(payment)
    return _out(payment, db)


@router.post("/paystack/webhook", include_in_schema=False)
async def paystack_webhook(request: Request, db: Session = Depends(get_db)):
    settings = get_settings()
    raw = await request.body()
    if not signed_by_paystack(raw, request.headers, settings.paystack_secret_key, settings.paystack_webhook_secret):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Bad signature")
    try:
        event = json.loads(raw)
    except ValueError:
        return {"ok": True}
    data = event.get("data") or {}
    if event.get("event") == "charge.success" and data.get("currency", "GHS") == "GHS":
        payment = db.scalar(select(Payment).where(Payment.reference == str(data.get("reference", ""))))
        if payment and payment.provider == "paystack":
            complete(db, payment, int(data.get("amount", 0)))
    return {"ok": True}
