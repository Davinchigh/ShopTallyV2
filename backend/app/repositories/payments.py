"""MoMo prompt rows. Status changes that must happen once use a guarded UPDATE."""

from datetime import datetime

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from ..models import Payment, PaymentStatus


def add(db: Session, payment: Payment) -> Payment:
    """Insert a prompt. The caller commits before talking to Paystack."""
    db.add(payment)
    return payment


def by_reference_for_shop(db: Session, shop_id: int, reference: str) -> Payment | None:
    """A prompt that belongs to this shop, or None."""
    return db.scalar(select(Payment).where(Payment.reference == reference, Payment.shop_id == shop_id))


def by_reference(db: Session, reference: str) -> Payment | None:
    """A prompt by its Paystack reference. The webhook has no shop token, so it looks up this way."""
    return db.scalar(select(Payment).where(Payment.reference == reference))


def count_for_shop_since(db: Session, shop_id: int, since: datetime) -> int:
    """How many prompts this shop sent since `since`."""
    return db.scalar(select(func.count(Payment.id)).where(Payment.shop_id == shop_id, Payment.created_at >= since)) or 0


def count_paystack_since(db: Session, since: datetime) -> int:
    """How many Paystack prompts every shop sent since `since`."""
    return db.scalar(select(func.count(Payment.id)).where(Payment.provider == "paystack", Payment.created_at >= since)) or 0


def count_for_shop(db: Session, shop_id: int) -> int:
    """How many prompts this shop has ever sent."""
    return db.scalar(select(func.count(Payment.id)).where(Payment.shop_id == shop_id)) or 0


def latest_created_at(db: Session, shop_id: int):
    """When this shop last sent a prompt, or None."""
    return db.scalar(select(func.max(Payment.created_at)).where(Payment.shop_id == shop_id))


def mark_failed_if_unpaid(db: Session, payment_id: int, message: str) -> None:
    """Fail a prompt that is not already paid, for example when the amount does not match."""
    db.execute(
        update(Payment)
        .where(Payment.id == payment_id, Payment.status != PaymentStatus.paid)
        .values(status=PaymentStatus.failed, message=message)
    )


def mark_paid_if_unpaid(db: Session, payment_id: int) -> int:
    """Flip the prompt to paid only if it is not already paid.

    Returns the number of rows changed. 1 means this caller won and must write the sale.
    0 means another caller (the webhook or the till poll) already did.
    """
    return db.execute(
        update(Payment).where(Payment.id == payment_id, Payment.status != PaymentStatus.paid).values(status=PaymentStatus.paid)
    ).rowcount


def attach_sale(db: Session, payment_id: int, sale_id: int, message: str) -> None:
    """Record which sale this paid prompt produced."""
    db.execute(update(Payment).where(Payment.id == payment_id).values(sale_id=sale_id, message=message))


def apply_status_if_unpaid(db: Session, payment_id: int, values: dict) -> None:
    """Update status fields unless the prompt is already paid, so a late poll cannot undo a sale."""
    db.execute(update(Payment).where(Payment.id == payment_id, Payment.status != PaymentStatus.paid).values(**values))


def cancel_if_waiting(db: Session, payment_id: int) -> None:
    """Stop the till waiting. A later webhook can still mark the prompt paid."""
    db.execute(
        update(Payment)
        .where(Payment.id == payment_id, Payment.status.in_([PaymentStatus.pending, PaymentStatus.otp]))
        .values(status=PaymentStatus.cancelled, message="Cancelled at the till")
    )


def delete_for_shop(db: Session, shop_id: int) -> None:
    """Drop every prompt in the shop. Used when the demo shop is reset."""
    db.execute(delete(Payment).where(Payment.shop_id == shop_id))
