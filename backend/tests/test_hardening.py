"""Regression tests for issues found in the independent security review."""

import importlib
from datetime import UTC, datetime, timedelta, timezone

from sqlalchemy import select

from app import seed
from app.db import SessionLocal
from app.models import Attempt
from app.services import throttle
from tests.test_api import make_product


def _stock(client, headers, product_id):
    return next(x["stock"] for x in client.get("/api/products", headers=headers).json() if x["id"] == product_id)


def _sale(client, headers, product_id, created_at):
    return client.post(
        "/api/sales",
        headers=headers,
        json={"payment_method": "cash", "items": [{"product_id": product_id, "quantity": 1}], "created_at": created_at},
    )


def test_sale_cannot_be_dated_in_the_future(client, owner):
    p = make_product(client, owner)
    when = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    r = _sale(client, owner, p["id"], when)
    assert r.status_code == 422
    assert _stock(client, owner, p["id"]) == 10


def test_sale_cannot_be_back_filled_years_ago(client, owner):
    p = make_product(client, owner)
    r = _sale(client, owner, p["id"], "1900-01-01T10:00:00")
    assert r.status_code == 422
    assert _stock(client, owner, p["id"]) == 10


def test_recent_back_fill_is_stored_in_utc(client, owner):
    p = make_product(client, owner)
    local = datetime.now(UTC).replace(microsecond=0) - timedelta(hours=2)
    # Same instant, written with a +01:00 offset.
    r = _sale(client, owner, p["id"], local.astimezone(timezone(timedelta(hours=1))).isoformat())
    assert r.status_code == 201, r.text
    assert r.json()["created_at"].startswith(local.replace(tzinfo=None).isoformat())


def test_login_locks_after_repeated_wrong_passwords(client, owner):
    for _ in range(5):
        r = client.post("/api/auth/login", data={"username": "ama@example.com", "password": "wrong-pass-1"})
        assert r.status_code == 401
    r = client.post("/api/auth/login", data={"username": "ama@example.com", "password": "strong-pass-1"})
    assert r.status_code == 429
    assert "Retry-After" in r.headers


def test_successful_login_clears_failures(client, owner):
    for _ in range(4):
        client.post("/api/auth/login", data={"username": "ama@example.com", "password": "wrong-pass-1"})
    assert client.post("/api/auth/login", data={"username": "ama@example.com", "password": "strong-pass-1"}).status_code == 200
    for _ in range(4):
        assert client.post("/api/auth/login", data={"username": "ama@example.com", "password": "wrong-pass-1"}).status_code == 401


def test_statement_with_too_many_rows_is_refused(client, owner):
    header = "Transaction ID,Date,Type,From,Amount (GHS),Reference\n"
    rows = "".join(f"T{i},2026-11-05 08:00:00,Payment Received,0244 *** 118,1.00,x\n" for i in range(5_001))
    r = client.post("/api/reconciliation", headers=owner, files={"file": ("big.csv", (header + rows).encode(), "text/csv")})
    assert r.status_code == 413


def _login(client, email, password):
    return client.post("/api/auth/login", data={"username": email, "password": password})


def test_wrong_passwords_never_lock_the_shared_demo_shop(client):
    # The demo password is public, so a lock only lets one visitor shut every other visitor out.
    seed.run()
    for _ in range(8):
        assert _login(client, "Demo@ShopTally.app", "wrong-password").status_code == 401
    assert _login(client, "demo@shoptally.app", "demo-pass-123").status_code == 200


def test_login_lock_survives_a_new_server_instance(client, owner):
    # Vercel starts fresh instances at any time, so a count held in memory would simply vanish.
    for _ in range(5):
        client.post("/api/auth/login", data={"username": "ama@example.com", "password": "wrong-pass-1"})
    importlib.reload(throttle)
    r = client.post("/api/auth/login", data={"username": "ama@example.com", "password": "strong-pass-1"})
    assert r.status_code == 429


def _register(client, email, ip):
    body = {"shop_name": "Ama Provisions", "email": email, "password": "strong-pass-1"}
    return client.post("/api/auth/register", json=body, headers={"x-forwarded-for": ip})


def test_sign_ups_are_capped_per_network(client, monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setattr(throttle, "SIGNUPS_PER_NETWORK", 2, raising=False)
    codes = [_register(client, f"s{i}@example.com", "10.0.0.1").status_code for i in range(3)]
    assert codes == [201, 201, 429]
    assert _register(client, "other@example.com", "10.0.0.2").status_code == 201


def test_sign_ups_are_capped_across_the_site(client, monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setattr(throttle, "SIGNUPS_PER_SITE", 2, raising=False)
    codes = [_register(client, f"t{i}@example.com", f"10.0.1.{i}").status_code for i in range(3)]
    assert codes == [201, 201, 429]


def test_a_made_up_address_header_is_ignored_off_vercel(client, monkeypatch):
    monkeypatch.delenv("VERCEL", raising=False)
    monkeypatch.setattr(throttle, "SIGNUPS_PER_NETWORK", 2, raising=False)
    codes = [_register(client, f"u{i}@example.com", f"10.0.2.{i}").status_code for i in range(3)]
    assert codes == [201, 201, 429]


def test_the_database_never_holds_a_raw_email_or_address_in_the_limits(client, monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    _register(client, "v@example.com", "10.0.3.1")
    client.post("/api/auth/login", data={"username": "v@example.com", "password": "wrong-pass-1"})
    with SessionLocal() as db:
        keys = " ".join(k for (k,) in db.execute(select(Attempt.key)))
    assert keys and "example.com" not in keys and "10.0.3.1" not in keys
