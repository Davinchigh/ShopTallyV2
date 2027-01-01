"""Sale rows. Listing always filters by shop so one shop cannot read another's receipts."""

from datetime import datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from ..models import Payment, PaymentMethod, Sale, SaleItem


def add(db: Session, sale: Sale) -> Sale:
    """Insert a sale and its items. The caller flushes so the sale gets an id for the stock log."""
    db.add(sale)
    return sale


def get(db: Session, sale_id: int) -> Sale | None:
    """Return a sale by id, or None."""
    return db.get(Sale, sale_id)


def list_for_shop(
    db: Session,
    shop_id: int,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = 100,
) -> list[Sale]:
    """Newest sales first, with items loaded, optionally inside a time range."""
    q = select(Sale).where(Sale.shop_id == shop_id).options(selectinload(Sale.items))
    if start:
        q = q.where(Sale.created_at >= start.replace(tzinfo=None))
    if end:
        q = q.where(Sale.created_at <= end.replace(tzinfo=None))
    return list(db.scalars(q.order_by(Sale.created_at.desc()).limit(limit)).all())


def for_day(db: Session, shop_id: int, start: datetime) -> list[Sale]:
    """Sales from midnight on `start` up to, but not including, the next midnight."""
    return list(
        db.scalars(
            select(Sale).where(Sale.shop_id == shop_id, Sale.created_at >= start, Sale.created_at < start + timedelta(days=1))
        ).all()
    )


def wallet_momo_in_window(db: Session, shop_id: int, start: datetime, end: datetime, pad: timedelta) -> list[Sale]:
    """MoMo sales that should match a wallet statement.

    Prompted sales are left out: Paystack already confirmed them and they settle to the bank,
    not the shop's MoMo wallet. The window is padded so a sale just outside the statement
    days can still match a payment near midnight.
    """
    return list(
        db.scalars(
            select(Sale).where(
                Sale.shop_id == shop_id,
                Sale.payment_method == PaymentMethod.momo,
                Sale.id.not_in(select(Payment.sale_id).where(Payment.sale_id.is_not(None))),
                Sale.created_at >= start - pad,
                Sale.created_at <= end + pad,
            )
        ).all()
    )


def momo_references(db: Session, shop_id: int) -> list[str | None]:
    """MoMo transaction ids recorded on this shop's sales, including blanks."""
    return list(db.scalars(select(Sale.momo_reference).where(Sale.shop_id == shop_id)).all())


def ids_for_shop(db: Session, shop_id: int):
    """A SELECT of sale ids in the shop, for deleting sale items."""
    return select(Sale.id).where(Sale.shop_id == shop_id)


def delete_items_for_sales(db: Session, sale_ids) -> None:
    """Drop line items for these sales."""
    db.execute(delete(SaleItem).where(SaleItem.sale_id.in_(sale_ids)))


def delete_for_shop(db: Session, shop_id: int) -> None:
    """Drop every sale in the shop. Used when the demo shop is reset."""
    db.execute(delete(Sale).where(Sale.shop_id == shop_id))
