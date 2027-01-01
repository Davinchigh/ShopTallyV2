"""Match an uploaded MoMo statement against wallet sales for the signed-in shop."""

from datetime import timedelta

from sqlalchemy.orm import Session

from ..config import get_settings
from ..errors import Invalid, TooLarge
from ..models import Shop
from ..repositories import sales as sale_rows
from ..schemas import ExceptionOut, MatchOut, ReconciliationOut
from .reconcile import MomoSale, reconcile
from .statement import StatementError, parse_statement

MAX_BYTES = 2 * 1024 * 1024
MAX_ROWS = 5_000  # a busy shop does a few hundred MoMo payments a day


def decode_statement(raw: bytes) -> str:
    """Read the upload as text. UTF-8 first, then latin-1, which some network exports still use."""
    if len(raw) > MAX_BYTES:
        raise TooLarge("Statement is larger than 2 MB")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1")


def reconcile_statement(db: Session, shop: Shop, raw: bytes) -> ReconciliationOut:
    """Parse the CSV, load wallet MoMo sales for those days, and return matches and flags."""
    text = decode_statement(raw)
    try:
        rows, skipped = parse_statement(text)
    except StatementError as exc:
        raise Invalid(str(exc)) from None
    if len(rows) > MAX_ROWS:
        raise TooLarge(f"Statement has {len(rows)} payments; upload at most {MAX_ROWS} at a time")

    window = get_settings().match_window_minutes
    # A statement covers whole days, so compare against every MoMo sale on those days.
    first = min((r.timestamp for r in rows), default=None)
    last = max((r.timestamp for r in rows), default=None)
    start = first.replace(hour=0, minute=0, second=0, microsecond=0) if first else None
    end = last.replace(hour=23, minute=59, second=59, microsecond=0) if last else None

    sales = []
    if start and end:
        pad = timedelta(minutes=window)
        sales = sale_rows.wallet_momo_in_window(db, shop.id, start, end, pad)

    result = reconcile(
        [MomoSale(s.id, s.total_pesewas, s.created_at, s.momo_reference) for s in sales],
        rows,
        window_minutes=window,
    )
    seen, received = set(), 0
    for r in rows:
        if r.transaction_id not in seen:
            seen.add(r.transaction_id)
            received += r.amount_pesewas
    expected = sum(s.total_pesewas for s in sales)
    return ReconciliationOut(
        period_start=start,
        period_end=end,
        statement_rows=len(rows),
        skipped_rows=skipped,
        momo_sales_count=len(sales),
        expected_pesewas=expected,
        received_pesewas=received,
        matched_pesewas=result.matched_pesewas,
        difference_pesewas=received - expected,
        matches=[MatchOut(**m.__dict__) for m in result.matches],
        exceptions=[ExceptionOut(**e.__dict__) for e in result.exceptions],
    )
