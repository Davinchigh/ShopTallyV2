"""Recording a sale: lock stock, price from the catalogue, write the receipt and the stock log."""

from datetime import datetime

from sqlalchemy.orm import Session

from ..config import DEMO_EMAIL
from ..errors import Conflict, Invalid, NotFound
from ..models import MovementKind, PaymentMethod, Sale, SaleItem, Shop, utcnow
from ..repositories import products as product_rows
from ..repositories import sales as sale_rows
from ..schemas import DailySummary, SaleIn
from .products import to_out


def take_stock(db: Session, shop: Shop, lines: list[tuple[int, int]], allow_short: bool = False):
    """Locks the products in a basket and checks there is enough of each. Returns (quantity per product, products)."""
    # Lock the rows we are about to change so two tills cannot oversell the same item.
    ids = sorted({pid for pid, _ in lines})
    products = product_rows.lock_for_sale(db, shop.id, ids)
    missing = [i for i in ids if i not in products]
    if missing:
        raise NotFound(f"Unknown product id(s): {missing}")

    wanted: dict[int, int] = {}
    for pid, qty in lines:
        wanted[pid] = wanted.get(pid, 0) + qty
    short = [
        f"{products[pid].name} (have {products[pid].stock}, need {qty})"
        for pid, qty in wanted.items()
        if products[pid].stock < qty
    ]
    if short and not allow_short:
        raise Conflict("Not enough stock: " + "; ".join(short))
    return wanted, products


def write_sale(db, shop, wanted, products, method, reference=None, phone=None, when=None, prices=None) -> Sale:
    """Adds a sale and its stock movements to the session; the caller commits.

    Stock never drops below zero: a sale already paid for is recorded even if the shelf ran out in the meantime.
    Prices come from the catalogue, unless `prices` is set: a prompted sale keeps the price the customer was charged.
    """
    sale = Sale(
        shop_id=shop.id,
        payment_method=method,
        momo_reference=reference,
        customer_phone=phone,
        total_pesewas=0,
        created_at=when or utcnow(),
    )
    total = 0
    taken: dict[int, int] = {}
    for pid, qty in wanted.items():
        product = products[pid]
        price = (prices or {}).get(pid, product.price_pesewas)  # a prompted sale keeps the price the customer was charged
        before = product.stock
        product.stock = max(0, before - qty)
        taken[pid] = before - product.stock  # what really left the shelf, so the stock log matches the count
        total += price * qty
        sale.items.append(SaleItem(product_id=pid, quantity=qty, unit_price_pesewas=price))
    sale.total_pesewas = total
    sale_rows.add(db, sale)
    db.flush()
    for pid, qty in wanted.items():
        note = f"sale #{sale.id}" if taken[pid] == qty else f"sale #{sale.id} (sold {qty}, only {taken[pid]} on the shelf)"
        product_rows.add_movement(db, pid, MovementKind.sale, -taken[pid], note)
    return sale


def record_sale(db: Session, shop: Shop, body: SaleIn) -> Sale:
    """Record a cash or already-sent MoMo sale. The server prices every line from the product table."""
    if body.payment_method == PaymentMethod.cash and body.momo_reference:
        raise Invalid("A cash sale cannot have a MoMo reference")

    wanted, products = take_stock(db, shop, [(i.product_id, i.quantity) for i in body.items])

    phone = None if shop.email == DEMO_EMAIL else body.customer_phone  # the shared demo keeps no numbers
    sale = write_sale(db, shop, wanted, products, body.payment_method, body.momo_reference, phone, body.created_at)
    db.commit()
    return sale


def list_sales(
    db: Session,
    shop: Shop,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = 100,
) -> list[Sale]:
    """Sales for this shop, newest first."""
    return sale_rows.list_for_shop(db, shop.id, start, end, limit)


def daily_summary(db: Session, shop: Shop, day: str | None = None) -> DailySummary:
    """Totals by payment method and products running low, for one calendar day in UTC."""
    try:
        start = datetime.strptime(day, "%Y-%m-%d") if day else utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    except ValueError:
        raise Invalid("day must look like 2026-11-06") from None
    sales = sale_rows.for_day(db, shop.id, start)
    cash = sum(s.total_pesewas for s in sales if s.payment_method == PaymentMethod.cash)
    momo = sum(s.total_pesewas for s in sales if s.payment_method == PaymentMethod.momo)
    low = product_rows.low_stock(db, shop.id)
    return DailySummary(
        date=start.date().isoformat(),
        sales_count=len(sales),
        cash_pesewas=cash,
        momo_pesewas=momo,
        total_pesewas=cash + momo,
        low_stock=[to_out(p) for p in low],
    )
