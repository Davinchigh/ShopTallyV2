"""Create a demo shop with products and a day of sales that lines up with sample-data/momo_statement_sample.csv.

Run: python -m app.seed
Login: demo@shoptally.app / demo-pass-123
"""

from collections import Counter
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import DEMO_EMAIL
from .db import Base, SessionLocal, engine
from .models import MovementKind, PaymentMethod, Product, Sale, SaleItem, Shop, StockMovement
from .security import hash_password

PRODUCTS = [
    ("Milo 400g tin", "MILO-400", 4500, 24, 6),
    ("Ideal milk (pack of 6)", "IDEAL-6", 3600, 15, 5),
    ("Rice 5kg bag", "RICE-5", 12000, 8, 3),
    ("Sunflower oil 1L", "OIL-1L", 3800, 4, 5),
    ("Bread, sliced", "BREAD", 1500, 30, 10),
    ("Indomie onion chicken", "INDOMIE", 700, 63, 20),
    ("Geisha mackerel", "GEISHA", 3200, 18, 6),
    ("Cerelac maize", "CERELAC", 6200, 4, 5),
    ("Blue Band low fat", "BLUEBAND", 3400, 15, 5),
    ("Nido sachet", "NIDO-23", 450, 72, 24),
    ("Bel-Aqua water", "BELAQUA", 500, 96, 24),
    ("Heinz baked beans", "HEINZ", 1800, 11, 6),
    ("Golden Tree Royale cocoa", "COCOA", 5800, 9, 4),
    ("StarKist tuna chunks", "STARKIST", 2700, 22, 8),
    ("NutriSnax oats digestive", "DIGESTIVE", 1400, 33, 10),
    ("Alvaro pear", "ALVARO", 1100, 48, 12),
    ("LoveVita tombrown", "TOMBROWN", 3900, 12, 4),
    ("Ginny mayonnaise", "GINNY", 2600, 0, 5),
    ("Kalyppo orange", "KALYPPO", 600, 58, 20),
    ("Nivea body lotion", "NIVEA", 8900, 6, 3),
    ("Pepsodent family", "PEPSODENT", 2200, 19, 6),
]

# (time, payment method, momo reference, [(sku, qty)])
SALES = [
    ("2026-11-05 08:12", "momo", "MP261105.0812.A1", [("MILO-400", 1)]),
    ("2026-11-05 09:40", "cash", None, [("BREAD", 2)]),
    ("2026-11-05 10:05", "momo", None, [("RICE-5", 1)]),
    ("2026-11-05 11:30", "momo", None, [("IDEAL-6", 1), ("BREAD", 1)]),
    ("2026-11-05 13:15", "momo", "MP261105.1316.C7", [("OIL-1L", 2)]),
    ("2026-11-05 15:50", "momo", None, [("MILO-400", 2)]),
]


def put_sample_day(db: Session, shop: Shop) -> None:
    """Writes the sample products and sales into a shop that has no sales. Products it already has keep their ids."""
    by_sku = {p.sku: p for p in db.scalars(select(Product).where(Product.shop_id == shop.id))}
    for name, sku, price, stock, reorder in PRODUCTS:
        p = by_sku.get(sku)
        if p is None:
            p = by_sku[sku] = Product(shop_id=shop.id, sku=sku)
            db.add(p)
        p.name, p.price_pesewas, p.stock, p.reorder_level = name, price, stock, reorder
        db.flush()
        db.add(StockMovement(product_id=p.id, kind=MovementKind.restock, change=stock, note="opening stock"))
    for when, method, ref, items in SALES:
        sale = Sale(
            shop_id=shop.id,
            payment_method=PaymentMethod(method),
            momo_reference=ref,
            total_pesewas=0,
            created_at=datetime.strptime(when, "%Y-%m-%d %H:%M"),
        )
        for sku, qty in items:
            p = by_sku[sku]
            p.stock -= qty
            sale.items.append(SaleItem(product_id=p.id, quantity=qty, unit_price_pesewas=p.price_pesewas))
            sale.total_pesewas += p.price_pesewas * qty
        db.add(sale)


def sample_products() -> set[tuple[str, str, int, int, int]]:
    """(sku, name, price, stock, reorder level) of every product as the sample day leaves it."""
    sold = Counter()
    for *_, items in SALES:
        sold.update(dict(items))
    return {(sku, name, price, stock - sold[sku], reorder) for name, sku, price, stock, reorder in PRODUCTS}


def run() -> None:
    """Create the demo shop once. Does nothing if it already exists."""
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        if db.scalar(select(Shop).where(Shop.email == DEMO_EMAIL)):
            print("demo shop already exists")
            return
        shop = Shop(name="Auntie Ama's Provisions", email=DEMO_EMAIL, password_hash=hash_password("demo-pass-123"))
        db.add(shop)
        db.flush()
        put_sample_day(db, shop)
        db.commit()
        print("demo shop created: demo@shoptally.app / demo-pass-123")


if __name__ == "__main__":
    run()
