"""Product rows and the stock movement log. Locking lives here so two tills cannot oversell."""

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..models import MovementKind, Product, StockMovement


def list_for_shop(db: Session, shop_id: int) -> list[Product]:
    """Every product in the shop, A to Z by name."""
    return list(db.scalars(select(Product).where(Product.shop_id == shop_id).order_by(Product.name)).all())


def get(db: Session, product_id: int) -> Product | None:
    """Return a product by id, without checking which shop owns it."""
    return db.get(Product, product_id)


def add(db: Session, product: Product) -> Product:
    """Insert a product. The caller flushes so a duplicate SKU fails before commit."""
    db.add(product)
    return product


def lock_for_sale(db: Session, shop_id: int, product_ids: list[int]) -> dict[int, Product]:
    """Lock the named products that belong to this shop, keyed by id.

    The lock is held until the caller commits or rolls back, so a second till waits
    rather than reading a stale stock count.
    """
    rows = db.scalars(select(Product).where(Product.id.in_(product_ids), Product.shop_id == shop_id).with_for_update())
    return {p.id: p for p in rows}


def low_stock(db: Session, shop_id: int) -> list[Product]:
    """Products at or below their warning level, lowest stock first."""
    return list(
        db.scalars(
            select(Product).where(Product.shop_id == shop_id, Product.stock <= Product.reorder_level).order_by(Product.stock)
        ).all()
    )


def add_movement(db: Session, product_id: int, kind: MovementKind, change: int, note: str | None = None) -> StockMovement:
    """Append one line to the stock log. Positive change is stock in, negative is stock out."""
    movement = StockMovement(product_id=product_id, kind=kind, change=change, note=note)
    db.add(movement)
    return movement


def snapshot_for_shop(db: Session, shop_id: int) -> list[tuple]:
    """SKU, name, price, stock and warning level for every product, used to spot demo edits."""
    return list(
        db.execute(
            select(Product.sku, Product.name, Product.price_pesewas, Product.stock, Product.reorder_level).where(
                Product.shop_id == shop_id
            )
        ).all()
    )


def lock_all_for_shop(db: Session, shop_id: int) -> None:
    """Lock every product in the shop, in id order, so a restore and a sale cannot deadlock."""
    db.execute(select(Product.id).where(Product.shop_id == shop_id).order_by(Product.id).with_for_update())


def ids_for_shop(db: Session, shop_id: int):
    """A SELECT of product ids in the shop, for deleting related stock movements."""
    return select(Product.id).where(Product.shop_id == shop_id)


def delete_movements_for_products(db: Session, product_ids) -> None:
    """Drop the stock log for these products. Used when the demo shop is reset."""
    db.execute(delete(StockMovement).where(StockMovement.product_id.in_(product_ids)))


def delete_except_skus(db: Session, shop_id: int, kept_skus: list[str]) -> None:
    """Remove products the sample day does not include."""
    db.execute(delete(Product).where(Product.shop_id == shop_id, Product.sku.not_in(kept_skus)))


def latest_movement_at(db: Session, shop_id: int):
    """When stock last moved in this shop, or None if it never has."""
    return db.scalar(
        select(func.max(StockMovement.created_at))
        .join(Product, Product.id == StockMovement.product_id)
        .where(Product.shop_id == shop_id)
    )
