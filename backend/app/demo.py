"""Puts the shared demo shop right for the next visitor.

Anyone can walk in and change it. When someone walks in, the shop differs from the sample day and
nobody has changed it for a while, it is set back, so a shop someone is using is left as it is.
"""

from collections import Counter
from datetime import timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from .models import Payment, Product, Sale, SaleItem, Shop, StockMovement, utcnow
from .seed import SALES, put_sample_day, sample_products

IDLE = timedelta(minutes=30)


def _changed(db: Session, shop: Shop) -> bool:
    products = db.execute(
        select(Product.sku, Product.name, Product.price_pesewas, Product.stock, Product.reorder_level).where(
            Product.shop_id == shop.id
        )
    ).all()
    if {tuple(row) for row in products} != sample_products():
        return True
    # Transaction IDs too: they have to match the sample statement the app ships with.
    sales = db.scalars(select(Sale.momo_reference).where(Sale.shop_id == shop.id)).all()
    prompts = db.scalar(select(func.count(Payment.id)).where(Payment.shop_id == shop.id))
    return Counter(sales) != Counter(ref for _, _, ref, _ in SALES) or prompts > 0


def _in_use(db: Session, shop: Shop) -> bool:
    moved = db.scalar(
        select(func.max(StockMovement.created_at))
        .join(Product, Product.id == StockMovement.product_id)
        .where(Product.shop_id == shop.id)
    )
    prompted = db.scalar(select(func.max(Payment.created_at)).where(Payment.shop_id == shop.id))
    since = utcnow() - IDLE
    return any(when is not None and when > since for when in (moved, prompted))


def restore_if_left_alone(db: Session, shop: Shop) -> None:
    if _in_use(db, shop) or not _changed(db, shop):
        return
    # Lock the shop (two people can walk in at once) and its products (a sale locks them too), then look again.
    # The commit first gives MySQL a fresh snapshot for that second look.
    db.commit()
    db.execute(select(Shop.id).where(Shop.id == shop.id).with_for_update())
    db.execute(select(Product.id).where(Product.shop_id == shop.id).order_by(Product.id).with_for_update())
    if _in_use(db, shop) or not _changed(db, shop):
        db.rollback()
        return
    sale_ids = select(Sale.id).where(Sale.shop_id == shop.id)
    product_ids = select(Product.id).where(Product.shop_id == shop.id)
    db.execute(delete(Payment).where(Payment.shop_id == shop.id))
    db.execute(delete(SaleItem).where(SaleItem.sale_id.in_(sale_ids)))
    db.execute(delete(Sale).where(Sale.shop_id == shop.id))
    db.execute(delete(StockMovement).where(StockMovement.product_id.in_(product_ids)))
    kept = [sku for sku, *_ in sample_products()]
    db.execute(delete(Product).where(Product.shop_id == shop.id, Product.sku.not_in(kept)))
    db.expire_all()
    put_sample_day(db, shop)
    db.commit()
