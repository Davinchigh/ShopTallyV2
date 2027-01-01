"""Unit tests for service helpers that used to live in the route handlers."""

import pytest

from app.db import SessionLocal
from app.errors import TooLarge
from app.repositories.shops import by_email
from app.services.reconciliation import MAX_BYTES, decode_statement
from app.services.sales import take_stock
from tests.test_api import make_product


def test_decode_statement_reads_utf8_and_latin1():
    assert decode_statement(b"GHS 1.00") == "GHS 1.00"
    assert "é" in decode_statement("café".encode("latin-1"))


def test_decode_statement_refuses_a_file_over_2_mb():
    with pytest.raises(TooLarge, match="2 MB"):
        decode_statement(b"x" * (MAX_BYTES + 1))


def test_take_stock_adds_up_two_lines_for_the_same_product(client, owner):
    product = make_product(client, owner, stock=5)
    with SessionLocal() as db:
        shop = by_email(db, "ama@example.com")
        wanted, products = take_stock(db, shop, [(product["id"], 1), (product["id"], 2)])
        assert wanted == {product["id"]: 3}
        assert products[product["id"]].stock == 5
        db.rollback()
