"""The shared demo shop: anyone can change it, so it has to put itself right for the next visitor."""

from datetime import timedelta

from app import seed
from app.db import SessionLocal
from app.models import Payment, Product, Sale, StockMovement
from app.services import demo, payments
from app.services.momo import Outcome, Paystack
from tests.conftest import auth_headers


def walk_in(client):
    r = client.post("/api/auth/login", data={"username": "demo@shoptally.app", "password": "demo-pass-123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def products(client, headers):
    return {p["sku"]: p for p in client.get("/api/products", headers=headers).json()}


def sales(client, headers):
    return client.get("/api/sales", headers=headers).json()


def leave_alone(minutes):
    """Pretend every change so far happened `minutes` ago."""
    with SessionLocal() as db:
        for row in [*db.query(StockMovement).all(), *db.query(Payment).all()]:
            row.created_at -= timedelta(minutes=minutes)
        db.commit()


def spoil(client, headers):
    bread = products(client, headers)["BREAD"]
    assert client.patch(f"/api/products/{bread['id']}", headers=headers, json={"name": "Graffiti", "price_pesewas": 1}).is_success
    junk = {"name": "Junk", "sku": "JUNK", "price_pesewas": 100, "stock": 0}
    assert client.post("/api/products", headers=headers, json=junk).is_success
    sale = {"payment_method": "cash", "items": [{"product_id": bread["id"], "quantity": 3}]}
    assert client.post("/api/sales", headers=headers, json=sale).is_success
    prompt = {"items": [{"product_id": bread["id"], "quantity": 1}], "phone": "0241234567"}
    assert client.post("/api/payments/momo", headers=headers, json=prompt).is_success
    return bread["id"]


def test_walking_in_after_the_demo_was_left_alone_restores_the_sample_day(client):
    seed.run()
    headers = walk_in(client)
    clean = products(client, headers)
    bread_id = spoil(client, headers)
    leave_alone(31)

    headers = walk_in(client)

    restored = products(client, headers)
    assert restored == clean
    assert restored["BREAD"]["id"] == bread_id  # a till left open still points at real products
    assert len(sales(client, headers)) == 6
    with SessionLocal() as db:
        assert db.query(Payment).count() == 0


def test_a_demo_someone_is_using_is_left_alone(client):
    seed.run()
    headers = walk_in(client)
    spoil(client, headers)

    headers = walk_in(client)

    assert products(client, headers)["BREAD"]["name"] == "Graffiti"
    assert len(sales(client, headers)) > 6


def test_a_fresh_price_edit_counts_as_use(client):
    seed.run()
    leave_alone(600)
    headers = walk_in(client)
    bread = products(client, headers)["BREAD"]
    assert client.patch(f"/api/products/{bread['id']}", headers=headers, json={"price_pesewas": 1700}).is_success

    headers = walk_in(client)

    assert products(client, headers)["BREAD"]["price_pesewas"] == 1700


def test_a_demo_holding_out_of_date_sample_data_is_brought_up_to_date(client):
    """A deployed demo shop keeps its rows, so new sample transaction IDs have to replace the old ones."""
    seed.run()
    with SessionLocal() as db:
        for sale in db.query(Sale).filter(Sale.momo_reference.is_not(None)):
            sale.momo_reference = "OLD." + sale.momo_reference
        db.commit()
    leave_alone(31)

    refs = {s["momo_reference"] for s in sales(client, walk_in(client))}

    assert refs == {ref for _, _, ref, _ in seed.SALES}


def test_an_untouched_demo_is_not_rewritten(client):
    seed.run()
    before = sales(client, walk_in(client))
    leave_alone(600)

    assert sales(client, walk_in(client)) == before


def test_other_shops_are_never_restored(client):
    seed.run()
    mine = auth_headers(client)
    body = {"name": "My item", "sku": "MINE", "price_pesewas": 500, "stock": 2}
    assert client.post("/api/products", headers=mine, json=body).is_success
    spoil(client, walk_in(client))
    leave_alone(600)

    walk_in(client)

    assert list(products(client, mine)) == ["MINE"]


def test_the_demo_keeps_no_phone_number_on_a_recorded_sale(client):
    seed.run()
    headers = walk_in(client)
    bread = products(client, headers)["BREAD"]
    sale = {"payment_method": "momo", "items": [{"product_id": bread["id"], "quantity": 1}], "customer_phone": "0241234567"}

    r = client.post("/api/sales", headers=headers, json=sale)

    assert r.status_code == 201, r.text
    assert r.json()["customer_phone"] is None


def test_paystack_prompts_are_capped_across_all_shops(client, monkeypatch):
    # Sign-up is open, so a per-shop limit alone lets new accounts add up without end.
    monkeypatch.setattr(payments.get_settings(), "paystack_secret_key", "sk_test_x")
    monkeypatch.setattr(Paystack, "charge", lambda self, *a: Outcome("pending"))
    monkeypatch.setattr(payments, "SITE_MAX_PROMPTS", 1, raising=False)
    codes = []
    for email in ("one@example.com", "two@example.com"):
        headers = auth_headers(client, email)
        body = {"name": "Milo", "sku": "MILO", "price_pesewas": 500, "stock": 2}
        pid = client.post("/api/products", headers=headers, json=body).json()["id"]
        prompt = {"items": [{"product_id": pid, "quantity": 1}], "phone": "0241234567"}
        codes.append(client.post("/api/payments/momo", headers=headers, json=prompt).status_code)
    assert codes == [201, 429]
    with SessionLocal() as db:
        assert db.query(Product).count() == 2


def test_nobody_can_sign_up_as_the_demo_shop(client):
    body = {"shop_name": "Squatter", "email": "Demo@ShopTally.app", "password": "strong-pass-1"}

    assert client.post("/api/auth/register", json=body).status_code == 409


def test_a_sale_made_while_the_restore_waits_for_its_lock_survives(client, monkeypatch):
    seed.run()
    headers = walk_in(client)
    spoil(client, headers)
    leave_alone(31)
    answers = iter([False, True])  # idle at the first look, busy by the time the rows are locked
    monkeypatch.setattr(demo, "_in_use", lambda *_: next(answers))

    walk_in(client)

    assert products(client, headers)["BREAD"]["name"] == "Graffiti"
