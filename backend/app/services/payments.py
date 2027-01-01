"""MoMo prompts from the till.

1. A prompt prices the basket, checks stock and asks the network. Nothing is sold yet.
2. The till asks for status every few seconds; Paystack also calls the webhook.
3. Whichever learns first that the money landed writes the sale. A guarded UPDATE makes sure only one of
   them can, so a payment never becomes two sales.
"""

import json
import secrets
from datetime import timedelta

from sqlalchemy.orm import Session

from ..config import DEMO_EMAIL, get_settings
from ..errors import BadGateway, Conflict, Invalid, NotFound, TooMany
from ..models import Payment, PaymentMethod, PaymentStatus, Shop, utcnow
from ..repositories import payments as payment_rows
from ..repositories import sales as sale_rows
from ..repositories import shops as shop_rows
from ..schemas import MomoChargeIn, OtpIn, PaymentOut
from .momo import (
    NETWORK_NAMES,
    Outcome,
    Paystack,
    PhoneError,
    ProviderError,
    Simulator,
    ghana_phone,
)
from .sales import take_stock, write_sale

RECHECK_SECONDS = 8  # Paystack asks for at least 10 s between checks; the till polls more often, so space them out
GIVE_UP_AFTER = timedelta(minutes=4)  # networks drop an unanswered prompt after 180 s

# At most this many prompts per shop per window, so a stolen login can't spam strangers' phones.
# Counted in the database, so it holds across serverless instances. The demo's simulated prompts are exempt.
MAX_PROMPTS, PROMPT_WINDOW = 30, timedelta(minutes=10)
# And across all shops together, because sign-up is open and each new account brings its own allowance.
SITE_MAX_PROMPTS = 100

TIMED_OUT = "The customer didn't approve in time"
CHECKING = "Checking whether the prompt went through"
UNCONFIRMED = "Couldn't reach Paystack to confirm. Check the Paystack dashboard before charging again"


def _allow_prompt(db: Session, shop: Shop) -> bool:
    """Whether this shop may send another prompt in the current window."""
    if shop.email == DEMO_EMAIL:
        return True
    since = utcnow() - PROMPT_WINDOW
    recent = payment_rows.count_for_shop_since(db, shop.id, since)
    if recent >= MAX_PROMPTS:
        return False
    if provider_for(shop).name == "simulator":
        return True
    everyone = payment_rows.count_paystack_since(db, since)
    return everyone < SITE_MAX_PROMPTS


def provider_for(shop: Shop | None, name: str | None = None):
    """The demo shop, and any install without a Paystack key, always use the simulator."""
    key = get_settings().paystack_secret_key
    if name == "simulator" or not key or (shop is not None and shop.email == DEMO_EMAIL):
        return Simulator()
    return Paystack(key)


def _out(p: Payment, db: Session) -> PaymentOut:
    """API shape for a prompt, including the sale once it has been written."""
    sale = sale_rows.get(db, p.sale_id) if p.sale_id else None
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
        # Amounts are pesewas. The message shows cedis so the cashier can talk to the customer.
        payment_rows.mark_failed_if_unpaid(
            db,
            payment.id,
            f"Paid {paid_pesewas / 100:.2f}, sale was {payment.amount_pesewas / 100:.2f}. Check with the customer.",
        )
        db.commit()
        return
    # The UPDATE is the lock: only the caller that flips the row to paid goes on to write the sale.
    won = payment_rows.mark_paid_if_unpaid(db, payment.id)
    if not won:
        db.rollback()
        return
    shop = shop_rows.by_id(db, payment.shop_id)
    basket = json.loads(payment.basket)  # [product_id, quantity, price charged]
    wanted, products = take_stock(db, shop, [(int(pid), int(qty)) for pid, qty, _ in basket], allow_short=True)
    short = [products[pid].name for pid, qty in wanted.items() if products[pid].stock < qty]
    keep_phone = payment.phone if payment.provider != "simulator" else None  # the shared demo keeps no numbers
    prices = {int(pid): int(price) for pid, _, price in basket}
    sale = write_sale(db, shop, wanted, products, PaymentMethod.momo, payment.reference, keep_phone, prices=prices)
    note = f"Paid. Stock ran out of {', '.join(short)} while waiting; check your count." if short else "Paid"
    payment_rows.attach_sale(db, payment.id, sale.id, note)
    db.commit()


def _apply(db: Session, payment: Payment, outcome) -> None:
    """Write a provider outcome onto the prompt. A paid outcome goes through complete()."""
    if outcome.status == "paid":
        complete(db, payment, outcome.amount_pesewas)
    else:
        new = {"pending": PaymentStatus.pending, "otp": PaymentStatus.otp, "failed": PaymentStatus.failed}[outcome.status]
        values = {"status": new, "checked_at": utcnow()}
        if outcome.message:
            values["message"] = outcome.message
        payment_rows.apply_status_if_unpaid(db, payment.id, values)
        db.commit()
    db.refresh(payment)


def _mine(db: Session, shop: Shop, reference: str) -> Payment:
    """The prompt if this shop owns it."""
    payment = payment_rows.by_reference_for_shop(db, shop.id, reference)
    if not payment:
        raise NotFound("No such payment")
    return payment


def send_prompt(db: Session, shop: Shop, body: MomoChargeIn) -> PaymentOut:
    """Price the basket, check stock, then send the prompt. Stock is not reduced until the money lands."""
    try:
        phone, network = ghana_phone(body.phone)
    except PhoneError as e:
        raise Invalid(str(e)) from None
    wanted, products = take_stock(db, shop, [(i.product_id, i.quantity) for i in body.items])
    amount = sum(products[pid].price_pesewas * qty for pid, qty in wanted.items())
    db.rollback()  # release the row locks: nothing is sold until the money lands
    if not _allow_prompt(db, shop):
        raise TooMany("Too many prompts in a few minutes. Wait a little and try again.")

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
    payment_rows.add(db, payment)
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


def payment_status(db: Session, shop: Shop, reference: str) -> PaymentOut:
    """Current prompt status. A pending prompt is rechecked with the provider when a check is due."""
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


def submit_otp(db: Session, shop: Shop, reference: str, body: OtpIn) -> PaymentOut:
    """Send the code Telecel asked the customer for."""
    payment = _mine(db, shop, reference)
    if payment.status != PaymentStatus.otp:
        raise Conflict("This payment isn't waiting for a code")
    try:
        outcome = provider_for(shop, payment.provider).submit_otp(payment.reference, body.otp)
    except ProviderError as e:
        raise BadGateway(str(e)) from None
    if outcome.status == "pending":
        payment.created_at = utcnow()  # the customer's approval clock starts now
        db.commit()
    _apply(db, payment, outcome)
    return _out(payment, db)


def cancel(db: Session, shop: Shop, reference: str) -> PaymentOut:
    """Stops waiting at the till. If the customer approves anyway, the webhook still records the sale."""
    payment = _mine(db, shop, reference)
    payment_rows.cancel_if_waiting(db, payment.id)
    db.commit()
    db.refresh(payment)
    return _out(payment, db)


def record_webhook_charge(db: Session, reference: str, amount_pesewas: int) -> None:
    """Paystack says this charge succeeded. Write the sale if the prompt is ours and still unpaid."""
    payment = payment_rows.by_reference(db, reference)
    if payment and payment.provider == "paystack":
        complete(db, payment, amount_pesewas)
