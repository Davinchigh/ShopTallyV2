"""Stock on the shelf: list, add, edit and restock products for one shop."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import DEMO_EMAIL
from ..errors import Conflict, NotFound
from ..models import MovementKind, Product, Shop
from ..repositories import products as product_rows
from ..schemas import ProductIn, ProductOut, ProductUpdate, Restock


def to_out(p: Product) -> ProductOut:
    """API shape for a product, including whether it is at or below the warning level."""
    out = ProductOut.model_validate(p)
    out.low_stock = p.stock <= p.reorder_level
    return out


def get_owned(db: Session, shop: Shop, product_id: int) -> Product:
    """The product if this shop owns it. Otherwise the same 404 as a missing id, so shops cannot probe each other."""
    product = product_rows.get(db, product_id)
    if product is None or product.shop_id != shop.id:
        raise NotFound("Product not found")
    return product


def list_products(db: Session, shop: Shop) -> list[ProductOut]:
    """Every product in the signed-in shop."""
    return [to_out(p) for p in product_rows.list_for_shop(db, shop.id)]


def create_product(db: Session, shop: Shop, body: ProductIn) -> ProductOut:
    """Add a product. SKUs are stored upper case. Opening stock is written to the log."""
    product = Product(shop_id=shop.id, **body.model_dump())
    product.sku = product.sku.strip().upper()
    product_rows.add(db, product)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise Conflict(f"SKU {product.sku} already exists") from None
    if product.stock or shop.email == DEMO_EMAIL:
        product_rows.add_movement(db, product.id, MovementKind.restock, product.stock, "opening stock")
    db.commit()
    return to_out(product)


def update_product(db: Session, shop: Shop, product_id: int, body: ProductUpdate) -> ProductOut:
    """Change name, price or warning level. A demo edit is logged so the shop counts as in use."""
    product = get_owned(db, shop, product_id)
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(product, key, value)
    if shop.email == DEMO_EMAIL:  # a price or name edit counts as someone using the demo
        product_rows.add_movement(db, product.id, MovementKind.adjustment, 0, "edited")
    db.commit()
    return to_out(product)


def restock(db: Session, shop: Shop, product_id: int, body: Restock) -> ProductOut:
    """Add stock that came in and write the movement."""
    product = get_owned(db, shop, product_id)
    product.stock += body.quantity
    product_rows.add_movement(db, product.id, MovementKind.restock, body.quantity, body.note)
    db.commit()
    return to_out(product)
