"""Look up and create shops. Every other shop query is scoped by the shop id returned here."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Shop


def by_email(db: Session, email: str) -> Shop | None:
    """Return the shop with this email, or None. Emails are stored in lower case."""
    return db.scalar(select(Shop).where(Shop.email == email))


def by_id(db: Session, shop_id: int) -> Shop | None:
    """Return the shop with this id, or None."""
    return db.get(Shop, shop_id)


def add(db: Session, shop: Shop) -> Shop:
    """Insert a new shop. The caller commits."""
    db.add(shop)
    return shop


def lock(db: Session, shop_id: int) -> None:
    """Lock the shop row so two demo restores cannot run at once."""
    db.execute(select(Shop.id).where(Shop.id == shop_id).with_for_update())
