"""Puts the shared demo shop right for the next visitor.

Anyone can walk in and change it. When someone walks in, the shop differs from the sample day and
nobody has changed it for a while, it is set back, so a shop someone is using is left as it is.
"""

from collections import Counter
from datetime import timedelta

from sqlalchemy.orm import Session

from ..models import Shop, utcnow
from ..repositories import payments as payment_rows
from ..repositories import products as product_rows
from ..repositories import sales as sale_rows
from ..repositories import shops as shop_rows
from ..seed import SALES, put_sample_day, sample_products

IDLE = timedelta(minutes=30)


def _changed(db: Session, shop: Shop) -> bool:
    """True when products, sale references or leftover prompts no longer match the sample day."""
    products = product_rows.snapshot_for_shop(db, shop.id)
    if {tuple(row) for row in products} != sample_products():
        return True
    # Transaction IDs too: they have to match the sample statement the app ships with.
    sales = sale_rows.momo_references(db, shop.id)
    prompts = payment_rows.count_for_shop(db, shop.id)
    return Counter(sales) != Counter(ref for _, _, ref, _ in SALES) or prompts > 0


def _in_use(db: Session, shop: Shop) -> bool:
    """True when stock moved or a prompt was sent in the last half hour."""
    moved = product_rows.latest_movement_at(db, shop.id)
    prompted = payment_rows.latest_created_at(db, shop.id)
    since = utcnow() - IDLE
    return any(when is not None and when > since for when in (moved, prompted))


def restore_if_left_alone(db: Session, shop: Shop) -> None:
    """Reset the demo shop when it was changed and then left idle. A shop in use is left as it is."""
    if _in_use(db, shop) or not _changed(db, shop):
        return
    # Lock the shop (two people can walk in at once) and its products (a sale locks them too), then look again.
    # The commit first gives MySQL a fresh snapshot for that second look.
    db.commit()
    shop_rows.lock(db, shop.id)
    product_rows.lock_all_for_shop(db, shop.id)
    if _in_use(db, shop) or not _changed(db, shop):
        db.rollback()
        return
    sale_ids = sale_rows.ids_for_shop(db, shop.id)
    product_ids = product_rows.ids_for_shop(db, shop.id)
    payment_rows.delete_for_shop(db, shop.id)
    sale_rows.delete_items_for_sales(db, sale_ids)
    sale_rows.delete_for_shop(db, shop.id)
    product_rows.delete_movements_for_products(db, product_ids)
    kept = [sku for sku, *_ in sample_products()]
    product_rows.delete_except_skus(db, shop.id, kept)
    db.expire_all()
    put_sample_day(db, shop)
    db.commit()
