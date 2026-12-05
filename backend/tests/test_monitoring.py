from fastapi import FastAPI
from sentry_sdk.data_collection import _resolve

from app import monitoring
from app.config import Settings
from app.db import engine

DSN = "https://k@o1.ingest.sentry.io/1"


def test_off_without_a_dsn():
    assert monitoring.setup(FastAPI(), Settings(sentry_dsn="")) is False


def test_sends_no_personal_data():
    data = monitoring.options(Settings(sentry_dsn=DSN))["data_collection"]
    assert data["user_info"] is False
    assert data["http_bodies"] == []  # request bodies can hold a customer's MoMo number
    assert data["stack_frame_variables"] is False
    assert data["database_query_data"] is False
    assert data["http_headers"]["request"]["mode"] == "allowlist"


def test_options_are_valid_for_the_sdk():
    _resolve(monitoring.options(Settings(sentry_dsn=DSN))["data_collection"])


def test_phone_numbers_are_masked_everywhere():
    event = {
        "exception": {"values": [{"value": "IntegrityError [parameters: ('0241234567', 'MTN')]"}]},
        "breadcrumbs": {"values": [{"message": "prompt to +233 24 123 4567"}]},
        "extra": {"numbers": ["233551234987", "055 123 4987"], "amount": "1500", "ref": "st_20261205_0001"},
    }
    out = str(monitoring.before_send(event, {}))
    for number in ["0241234567", "24 123 4567", "233551234987", "055 123 4987"]:
        assert number not in out
    assert "1500" in out and "st_20261205_0001" in out


def test_database_errors_hide_values():
    assert engine.hide_parameters is True
