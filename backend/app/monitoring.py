"""Error monitoring with Sentry. Off unless SENTRY_DSN is set.

Only crashes are reported, with as little personal data as possible: no IP addresses or user
details, no request bodies, no local variables, only a few harmless request headers, and any
Ghana phone number left in an error message is masked before the report leaves the server.
"""

import asyncio
import re
from typing import Any

import sentry_sdk
from fastapi import FastAPI
from sentry_sdk.utils import event_from_exception

from .config import Settings

_DENY = ["forwarded", "-ip", "remote-", "via", "-user", "phone", "msisdn", "mobile"]
# 024 123 4567, 0241234567, +233 24 123 4567, 233241234567
PHONE = re.compile(r"(?<!\d)(?:\+?233[\s-]?|0)\d{2}[\s-]?\d{3}[\s-]?\d{4}(?!\d)")


def mask(value: Any) -> Any:
    """Replace every phone number found anywhere in a report."""
    if isinstance(value, str):
        return PHONE.sub("[phone]", value)
    if isinstance(value, dict):
        return {k: mask(v) for k, v in value.items()}
    if isinstance(value, list):
        return [mask(v) for v in value]
    if isinstance(value, tuple):
        return tuple(mask(v) for v in value)
    return value


def before_send(event: dict, _hint: dict) -> dict:
    """Mask phone numbers in a Sentry event or breadcrumb before it leaves the server."""
    return mask(event)


def options(settings: Settings) -> dict:
    """Sentry init options that keep personal data off the report."""
    return {
        "dsn": settings.sentry_dsn,
        "environment": settings.environment,
        "before_send": before_send,
        "before_breadcrumb": before_send,
        "data_collection": {
            "user_info": False,
            "http_bodies": [],
            "graphql": {"document": False, "variables": False},
            "gen_ai": {"inputs": False, "outputs": False},
            "mcp": {"inputs": False, "outputs": False},
            "database_query_data": False,
            "queues": False,
            "stack_frame_variables": False,
            "http_headers": {"request": {"mode": "allowlist", "terms": ["content-type", "user-agent", "accept", "host"]}},
            "cookies": {"mode": "denylist", "terms": _DENY},
            "url_query_params": {"mode": "denylist", "terms": _DENY},
        },
    }


class ReportCrashes:
    """Report a crash and wait for it to be sent before the response goes out.

    Serverless functions (Vercel) can be frozen as soon as the response is sent, before Sentry's
    background sender delivers the report. The crash is recorded as unhandled, and Sentry drops
    its own later copy of the same exception.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        try:
            await self.app(scope, receive, send)
        except Exception as exc:
            event, hint = event_from_exception(exc, mechanism={"type": "asgi", "handled": False})
            sentry_sdk.capture_event(event, hint=hint)
            await asyncio.to_thread(sentry_sdk.flush, 2)
            raise


def setup(app: FastAPI, settings: Settings) -> bool:
    """Start Sentry if a DSN is configured. Returns whether monitoring is on."""
    if not settings.sentry_dsn:
        return False
    sentry_sdk.init(**options(settings))
    app.add_middleware(ReportCrashes)
    return True
