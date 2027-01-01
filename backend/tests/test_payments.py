"""MoMo prompts at the till: the simulator path end to end, Paystack's replies, and the webhook."""

import hashlib
import hmac
import json
from datetime import timedelta

import pytest

from app.config import get_settings
from app.db import SessionLocal
from app.models import Payment, Product, Sale
from app.services import payments
from app.services.momo import Outcome, Paystack, PhoneError, Simulator, ghana_phone, signed_by_paystack


def make_product(client, owner, stock=5, price=4500):
    product = {"name": "Milo 400g", "sku": "MILO-400", "price_pesewas": price, "stock": stock}
    r = client.post("/api/products", headers=owner, json=product)
    assert r.status_code == 201, r.text
    return r.json()["id"]


def prompt(client, owner, pid, quantity=1, phone="0241234567"):
    body = {"items": [{"product_id": pid, "quantity": quantity}], "phone": phone}
    return client.post("/api/payments/momo", headers=owner, json=body)


def signed(key: str, event: bytes) -> dict[str, str]:
    return {"x-paystack-signature": hmac.new(key.encode(), event, hashlib.sha512).hexdigest()}


def age(reference: str, seconds: int) -> None:
    """Pretend the prompt went out `seconds` ago."""
    with SessionLocal() as db:
        p = db.query(Payment).filter_by(reference=reference).one()
        p.created_at -= timedelta(seconds=seconds)
        db.commit()


def stock_of(pid: int) -> int:
    with SessionLocal() as db:
        return db.get(Product, pid).stock


def sales_count() -> int:
    with SessionLocal() as db:
        return db.query(Sale).count()


@pytest.mark.parametrize(
    ("raw", "phone", "network"),
    [("024 123 4567", "0241234567", "mtn"), ("+233 20 123 4567", "0201234567", "vod"), ("233561234567", "0561234567", "atl")],
)
def test_reads_ghana_numbers(raw, phone, network):
    assert ghana_phone(raw) == (phone, network)


@pytest.mark.parametrize("raw", ["12345", "0311234567", "0441234567x9"])
def test_refuses_numbers_it_cannot_charge(raw):
    with pytest.raises(PhoneError):
        ghana_phone(raw)


def test_prompt_sells_nothing_until_paid(client, owner):
    pid = make_product(client, owner)
    r = prompt(client, owner, pid, 2, "0241234567")
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "pending" and body["amount_pesewas"] == 9000 and body["network"] == "MTN" and body["test_mode"]
    ref = body["reference"]
    assert stock_of(pid) == 5 and sales_count() == 0

    assert client.get(f"/api/payments/{ref}", headers=owner).json()["status"] == "pending"
    age(ref, 10)
    done = client.get(f"/api/payments/{ref}", headers=owner).json()
    assert done["status"] == "paid" and done["sale_total_pesewas"] == 9000
    assert stock_of(pid) == 3 and sales_count() == 1

    # Asking again never sells twice.
    assert client.get(f"/api/payments/{ref}", headers=owner).json()["sale_id"] == done["sale_id"]
    assert sales_count() == 1


def test_declined_prompt_sells_nothing(client, owner):
    pid = make_product(client, owner)
    ref = prompt(client, owner, pid, 1, "0241234000").json()["reference"]
    age(ref, 10)
    r = client.get(f"/api/payments/{ref}", headers=owner).json()
    assert r["status"] == "failed" and "declined" in r["message"]
    assert stock_of(pid) == 5 and sales_count() == 0


def test_a_code_step_when_the_network_asks(client, owner):
    pid = make_product(client, owner)
    r = prompt(client, owner, pid, 1, "0201234111").json()
    assert r["status"] == "otp"
    assert client.post(f"/api/payments/{r['reference']}/otp", headers=owner, json={"otp": "123456"}).json()["status"] == "pending"
    age(r["reference"], 10)
    assert client.get(f"/api/payments/{r['reference']}", headers=owner).json()["status"] == "paid"


def test_cannot_prompt_for_more_than_is_in_stock(client, owner):
    pid = make_product(client, owner, stock=1)
    r = prompt(client, owner, pid, 2, "0241234567")
    assert r.status_code == 409


def test_paid_sale_is_kept_even_if_the_shelf_ran_out(client, owner):
    pid = make_product(client, owner, stock=2)
    ref = prompt(client, owner, pid, 2, "0241234567").json()["reference"]
    client.post("/api/sales", headers=owner, json={"items": [{"product_id": pid, "quantity": 2}], "payment_method": "cash"})
    age(ref, 10)
    r = client.get(f"/api/payments/{ref}", headers=owner).json()
    assert r["status"] == "paid" and "ran out" in r["message"]
    assert stock_of(pid) == 0 and sales_count() == 2


def test_cancel_stops_waiting(client, owner):
    pid = make_product(client, owner)
    ref = prompt(client, owner, pid, 1, "0241234567").json()["reference"]
    assert client.post(f"/api/payments/{ref}/cancel", headers=owner).json()["status"] == "cancelled"
    age(ref, 10)
    assert client.get(f"/api/payments/{ref}", headers=owner).json()["status"] == "cancelled"
    assert sales_count() == 0


def test_another_shop_cannot_see_a_payment(client, owner):
    from tests.conftest import auth_headers

    pid = make_product(client, owner)
    ref = prompt(client, owner, pid, 1, "0241234567").json()["reference"]
    other = auth_headers(client, "kofi@example.com")
    assert client.get(f"/api/payments/{ref}", headers=other).status_code == 404


def test_prompts_are_rate_limited(client, owner, monkeypatch):
    monkeypatch.setattr(payments, "MAX_PROMPTS", 2)
    pid = make_product(client, owner)
    assert prompt(client, owner, pid).status_code == 201 and prompt(client, owner, pid).status_code == 201
    assert prompt(client, owner, pid).status_code == 429


def test_prompted_sales_are_left_out_of_wallet_reconciliation(client, owner):
    pid = make_product(client, owner)
    ref = prompt(client, owner, pid, 1, "0241234567").json()["reference"]
    age(ref, 10)
    sale = client.get(f"/api/payments/{ref}", headers=owner).json()
    when = client.get("/api/sales?limit=5", headers=owner).json()[0]["created_at"]
    stamp = when.replace("T", " ")[:19]
    csv = f"Transaction ID,Date,Amount,Type\nTX1,{stamp},45.00,Payment Received\n"
    r = client.post("/api/reconciliation", headers=owner, files={"file": ("s.csv", csv, "text/csv")}).json()
    assert r["momo_sales_count"] == 0 and sale["status"] == "paid"


# Paystack's replies, without the network.


@pytest.mark.parametrize(
    ("reply", "status"),
    [
        ({"status": True, "data": {"status": "pay_offline", "display_text": "Approve on phone"}}, "pending"),
        ({"status": True, "data": {"status": "send_otp", "display_text": "Enter code"}}, "otp"),
        ({"status": True, "data": {"status": "success", "amount": 9000, "currency": "GHS"}}, "paid"),
        ({"status": True, "data": {"status": "failed", "message": "Insufficient funds"}}, "failed"),
        ({"status": False, "message": "Invalid key"}, "failed"),
    ],
)
def test_reads_paystack_replies(reply, status):
    assert Paystack._outcome(reply).status == status


def test_sends_paystack_the_documented_charge(monkeypatch):
    seen = {}
    p = Paystack("sk_test_x")
    reply = {"status": True, "data": {"status": "pay_offline"}}
    monkeypatch.setattr(p, "_call", lambda m, path, body=None: seen.update(m=m, path=path, body=body) or reply)
    assert p.charge("ref-1", 9000, "0551234987", "mtn", "shop@example.com").status == "pending"
    assert seen == {
        "m": "POST",
        "path": "/charge",
        "body": {
            "email": "shop@example.com",
            "amount": "9000",
            "currency": "GHS",
            "reference": "ref-1",
            "mobile_money": {"phone": "0551234987", "provider": "mtn"},
        },
    }


def test_demo_shop_never_reaches_paystack(monkeypatch):
    monkeypatch.setattr(get_settings(), "paystack_secret_key", "sk_test_x")

    class Demo:
        email = payments.DEMO_EMAIL

    class Real:
        email = "ama@example.com"

    assert isinstance(payments.provider_for(Demo()), Simulator)
    assert isinstance(payments.provider_for(Real()), Paystack)


# Webhook.


def test_checks_the_new_signature(monkeypatch):
    body, secret, t = b'{"event":"charge.success"}', "whsec_abc", 1_760_000_000
    sig = hmac.new(secret.encode(), f"{t}.".encode() + body, hashlib.sha512).hexdigest()
    head = {"paystack-signature": f"t={t},v1=whk_1:{sig}"}
    assert signed_by_paystack(body, head, "", secret, now=t + 10)
    assert not signed_by_paystack(body, head, "", secret, now=t + 400)  # too old: a replay
    assert not signed_by_paystack(body + b" ", head, "", secret, now=t)


def test_webhook_records_the_sale_once(client, owner, monkeypatch):
    key = "sk_test_webhook"
    monkeypatch.setattr(get_settings(), "paystack_secret_key", key)
    monkeypatch.setattr(Paystack, "charge", lambda self, *a: Outcome("pending", "Approve on phone"))
    pid = make_product(client, owner)
    ref = prompt(client, owner, pid, 1, "0551234987").json()["reference"]

    paid = {"reference": ref, "amount": 4500, "currency": "GHS", "status": "success"}
    event = json.dumps({"event": "charge.success", "data": paid}).encode()
    hook = "/api/payments/paystack/webhook"
    assert client.post(hook, content=event, headers={"x-paystack-signature": "0" * 128}).status_code == 401
    for _ in range(2):
        assert client.post(hook, content=event, headers=signed(key, event)).status_code == 200
    assert sales_count() == 1 and stock_of(pid) == 4
    assert client.get(f"/api/payments/{ref}", headers=owner).json()["status"] == "paid"


def test_webhook_with_the_wrong_amount_sells_nothing(client, owner, monkeypatch):
    key = "sk_test_webhook"
    monkeypatch.setattr(get_settings(), "paystack_secret_key", key)
    monkeypatch.setattr(Paystack, "charge", lambda self, *a: Outcome("pending"))
    pid = make_product(client, owner)
    ref = prompt(client, owner, pid, 1, "0551234987").json()["reference"]
    event = json.dumps({"event": "charge.success", "data": {"reference": ref, "amount": 100, "currency": "GHS"}}).encode()
    client.post("/api/payments/paystack/webhook", content=event, headers=signed(key, event))
    assert sales_count() == 0


def test_simulated_prompts_keep_no_phone_number(client, owner):
    pid = make_product(client, owner)
    body = prompt(client, owner, pid).json()
    assert body["phone"] == "024xxx4567" and body["simulated"]
    age(body["reference"], 10)
    client.get(f"/api/payments/{body['reference']}", headers=owner)
    assert client.get("/api/sales?limit=5", headers=owner).json()[0]["customer_phone"] is None


def test_paid_sale_keeps_the_price_that_was_charged(client, owner):
    pid = make_product(client, owner, price=4500)
    ref = prompt(client, owner, pid, 2).json()["reference"]
    client.patch(f"/api/products/{pid}", headers=owner, json={"price_pesewas": 5000})
    age(ref, 10)
    assert client.get(f"/api/payments/{ref}", headers=owner).json()["sale_total_pesewas"] == 9000


def test_a_failed_call_keeps_waiting(client, owner, monkeypatch):
    from app.services.momo import ProviderError

    def boom(self, *a):
        raise ProviderError("Couldn't reach Paystack")

    monkeypatch.setattr(get_settings(), "paystack_secret_key", "sk_test_x")
    monkeypatch.setattr(Paystack, "charge", boom)
    pid = make_product(client, owner)
    assert prompt(client, owner, pid, 1, "0551234987").json()["status"] == "pending"


def test_an_error_reply_is_not_a_decline(monkeypatch):
    p = Paystack("sk_test_x")
    monkeypatch.setattr(p, "_call", lambda *a, **k: {"status": False, "message": "Server busy"})
    assert p.check("ref", 100, "0551234987", None, None).status == "pending"


def test_paystack_calls_name_the_app(monkeypatch):
    # Cloudflare in front of Paystack refuses Python's default user agent (error 1010).
    seen = {}

    class Reply:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return b'{"status": true, "data": {"status": "pay_offline"}}'

    def fake_urlopen(req, timeout):
        seen.update(req.headers)
        return Reply()

    monkeypatch.setattr("app.services.momo.urllib.request.urlopen", fake_urlopen)
    Paystack("sk_test_x").check("ref", 100, "0551234987", None, None)
    assert seen["User-agent"].startswith("ShopTally/")


def test_only_a_prompt_left_open_can_still_be_paid(client, owner, monkeypatch):
    monkeypatch.setattr(payments, "provider_for", lambda shop, name=None: Paystack("sk_test_x"))
    monkeypatch.setattr(Paystack, "charge", lambda self, *a: Outcome("pending"))
    pid = make_product(client, owner)
    ref = prompt(client, owner, pid, 1, "0551234987").json()["reference"]
    stopped = client.post(f"/api/payments/{ref}/cancel", headers=owner).json()
    assert stopped["status"] == "cancelled" and stopped["may_still_pay"] is True
    monkeypatch.setattr(Paystack, "check", lambda self, *a: Outcome("failed", "The customer declined"))
    ref = prompt(client, owner, pid, 1, "0551234987").json()["reference"]
    with SessionLocal() as db:  # make the next look-up due
        db.query(Payment).filter_by(reference=ref).update({"checked_at": None})
        db.commit()
    declined = client.get(f"/api/payments/{ref}", headers=owner).json()
    assert declined["status"] == "failed" and declined["may_still_pay"] is False


def test_a_prompt_paystack_never_received_stops_waiting(monkeypatch):
    from datetime import datetime

    p = Paystack("sk_test_x")
    missing = {"status": False, "message": "Transaction reference is invalid", "code": "transaction_not_found"}
    monkeypatch.setattr(p, "_call", lambda *a, **k: missing)
    sent = datetime(2026, 12, 5, 9, 0, 0)
    assert p.check("ref", 100, "0551234987", sent, sent + timedelta(seconds=5)).status == "pending"
    late = p.check("ref", 100, "0551234987", sent, sent + timedelta(seconds=40))
    assert late.status == "failed" and "never reached Paystack" in late.message


def test_paystack_unreachable_stops_waiting_without_calling_it_a_decline(client, owner, monkeypatch):
    from app.services.momo import ProviderError

    def down(self, *a):
        raise ProviderError("Couldn't reach Paystack")

    monkeypatch.setattr(payments, "provider_for", lambda shop, name=None: Paystack("sk_test_x"))
    monkeypatch.setattr(Paystack, "charge", down)
    monkeypatch.setattr(Paystack, "check", down)
    pid = make_product(client, owner)
    ref = prompt(client, owner, pid, 1, "0551234987").json()["reference"]
    with SessionLocal() as db:
        from app.models import utcnow

        db.query(Payment).filter_by(reference=ref).update({"created_at": utcnow() - timedelta(minutes=5), "checked_at": None})
        db.commit()
    out = client.get(f"/api/payments/{ref}", headers=owner).json()
    assert out["status"] == "failed" and "Couldn't reach Paystack" in out["message"] and out["may_still_pay"] is True


def test_stock_log_records_only_what_left_the_shelf(client, owner):
    from app.models import StockMovement

    pid = make_product(client, owner, stock=1)
    ref = prompt(client, owner, pid, 1, "0241234567").json()["reference"]
    with SessionLocal() as db:
        db.query(Product).filter_by(id=pid).update({"stock": 0})
        payment = db.query(Payment).filter_by(reference=ref).one()
        payments.complete(db, payment, payment.amount_pesewas)
        moves = db.query(StockMovement).filter_by(product_id=pid, kind="sale").all()
        assert [m.change for m in moves] == [0]
        assert db.get(Product, pid).stock == 0
