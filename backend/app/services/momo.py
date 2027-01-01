"""MoMo prompts at the till: who to charge, how to ask the network, and how to trust the answer.

Two providers share one small interface:

* `Paystack` talks to the real Charge API (test or live, depending on the key).
* `Simulator` needs no account. It approves a prompt a few seconds after it is sent, declines numbers ending
  in 000 and asks for a code on numbers ending in 111, so the demo shop and local runs show every path
  without touching real money.
"""

import hashlib
import hmac
import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime

# Ghana network prefixes (the three digits after the leading 0).
_PREFIXES = {
    "mtn": ("24", "25", "53", "54", "55", "59"),
    "vod": ("20", "50"),  # Telecel, still "vod" to Paystack
    "atl": ("26", "27", "56", "57"),  # AirtelTigo
}
NETWORK_NAMES = {"mtn": "MTN", "vod": "Telecel", "atl": "AirtelTigo"}


class PhoneError(ValueError):
    """The number is not a Ghana MoMo number ShopTally can charge."""


def ghana_phone(raw: str) -> tuple[str, str]:
    """Normalises 024 123 4567, +233241234567 or 233241234567 to 0241234567 and works out the network."""
    digits = "".join(c for c in raw if c.isdigit())
    if digits.startswith("233") and len(digits) == 12:
        digits = "0" + digits[3:]
    if len(digits) != 10 or not digits.startswith("0"):
        raise PhoneError("Enter a 10-digit Ghana number, like 024 123 4567")
    for network, prefixes in _PREFIXES.items():
        if digits[1:3] in prefixes:
            return digits, network
    raise PhoneError("That number isn't on MTN, Telecel or AirtelTigo")


@dataclass
class Outcome:
    status: str  # "pending", "otp", "paid" or "failed"
    message: str = ""
    amount_pesewas: int | None = None  # what the provider says was paid, when it says paid


class Simulator:
    """Stand-in for Paystack. Used by the demo shop and any install without a secret key."""

    name = "simulator"
    APPROVE_AFTER = 6  # seconds

    def charge(self, reference: str, amount: int, phone: str, network: str, email: str) -> Outcome:
        """Start a simulated prompt. Numbers ending in 111 ask for a code."""
        if phone.endswith("111"):
            return Outcome("otp", "Ask the customer for the code their network sent them (any 6 digits in the demo)")
        return Outcome("pending", "Prompt sent. Ask the customer to approve it on their phone.")

    def submit_otp(self, reference: str, otp: str) -> Outcome:
        """Accept any 4 to 8 digit code in the demo."""
        if not (otp.isdigit() and 4 <= len(otp) <= 8):
            return Outcome("otp", "That code doesn't look right. Try again.")
        return Outcome("pending", "Code accepted. Ask the customer to approve it on their phone.")

    def check(self, reference: str, amount: int, phone: str, sent_at: datetime, now: datetime) -> Outcome:
        """Approve after a few seconds, or decline numbers ending in 000."""
        if (now - sent_at).total_seconds() < self.APPROVE_AFTER:
            return Outcome("pending")
        if phone.endswith("000"):
            return Outcome("failed", "The customer declined the prompt")
        return Outcome("paid", amount_pesewas=amount)


class ProviderError(RuntimeError):
    """Paystack could not be reached, or answered in a way that is not a payment result."""


USER_AGENT = "ShopTally/1.0 (+https://github.com/Davinchigh/shoptallyV2)"
# How long to trust "no such payment" as a real answer: Paystack may take a moment to list a new charge.
NOT_FOUND_GRACE_SECONDS = 30


class Paystack:
    """Paystack Charge API. Amounts are sent as pesewas, which is what Paystack expects for GHS."""

    name = "paystack"
    BASE = "https://api.paystack.co"

    def __init__(self, secret_key: str):
        self.secret_key = secret_key

    def _call(self, method: str, path: str, body: dict | None = None) -> dict:
        """HTTP call to Paystack. Timeouts and 5xx become ProviderError so the till keeps waiting."""
        req = urllib.request.Request(
            self.BASE + path,
            method=method,
            data=json.dumps(body).encode() if body is not None else None,
            headers={
                "Authorization": f"Bearer {self.secret_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
                # Paystack sits behind Cloudflare, which refuses Python's default user agent (error 1010).
                "User-Agent": USER_AGENT,
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == 429 or e.code >= 500:
                raise ProviderError(f"Paystack answered {e.code}") from None
            try:
                return json.loads(e.read())
            except ValueError:
                raise ProviderError(f"Paystack answered {e.code}") from None
        except (urllib.error.URLError, TimeoutError) as e:
            raise ProviderError("Couldn't reach Paystack") from e

    @staticmethod
    def _outcome(reply: dict) -> Outcome:
        """Map a Paystack charge reply onto pending, otp, paid or failed."""
        data = reply.get("data") or {}
        status = data.get("status")
        text = data.get("display_text") or data.get("message") or data.get("gateway_response") or reply.get("message") or ""
        if status == "success":
            if data.get("currency", "GHS") != "GHS":
                return Outcome("failed", "Paid in the wrong currency")
            return Outcome("paid", amount_pesewas=int(data.get("amount", 0)))
        if status in ("send_otp",):
            return Outcome("otp", text or "Ask the customer for the code their network sent them")
        if status in ("pay_offline", "pending", "ongoing", "processing"):
            return Outcome("pending", text or "Ask the customer to approve the prompt on their phone")
        if reply.get("status") is False and not data:
            return Outcome("failed", reply.get("message") or "Paystack refused the charge")
        return Outcome("failed", text or "The payment didn't go through")

    def charge(self, reference: str, amount: int, phone: str, network: str, email: str) -> Outcome:
        """Ask Paystack to send a MoMo prompt. Amount is whole pesewas."""
        return self._outcome(
            self._call(
                "POST",
                "/charge",
                {
                    "email": email,
                    "amount": str(amount),
                    "currency": "GHS",
                    "reference": reference,
                    "mobile_money": {"phone": phone, "provider": network},
                },
            )
        )

    def submit_otp(self, reference: str, otp: str) -> Outcome:
        """Send the code the customer read out."""
        return self._outcome(self._call("POST", "/charge/submit_otp", {"otp": otp, "reference": reference}))

    def check(self, reference: str, amount: int, phone: str, sent_at: datetime, now: datetime) -> Outcome:
        """Ask Paystack whether this charge has been paid. A missing charge is pending for a short grace period."""
        reply = self._call("GET", f"/charge/{reference}")
        if reply.get("code") == "transaction_not_found":
            # Paystack has no charge with this reference, so the prompt never went out and no money can move.
            waited = (now - sent_at).total_seconds() if now and sent_at else 0
            if waited >= NOT_FOUND_GRACE_SECONDS:
                return Outcome("failed", "The prompt never reached Paystack, so nothing was charged. Send it again")
            return Outcome("pending")
        if not reply.get("data"):
            return Outcome("pending")  # an error reply is not an answer about the payment; ask again later
        return self._outcome(reply)


def signed_by_paystack(raw: bytes, headers, secret_key: str, webhook_secret: str, now: float | None = None) -> bool:
    """Checks a webhook really came from Paystack, on the raw body bytes.

    New scheme (when a whsec_ signing secret is set): `Paystack-Signature: t=..,v1=kid:hex`, HMAC-SHA512 of
    "t." + body, at most 300 seconds old. Older scheme: `x-paystack-signature`, HMAC-SHA512 of the body with the
    secret key.
    """
    now = time.time() if now is None else now
    header = headers.get("paystack-signature")
    if webhook_secret and header:
        t, sigs = None, []
        for part in header.split(","):
            key, _, value = part.strip().partition("=")
            if key == "t" and value.isdigit():
                t = value
            elif key == "v1" and ":" in value:
                sigs.append(value.split(":", 1)[1])
        if t is None or abs(now - int(t)) > 300:
            return False
        expected = hmac.new(webhook_secret.encode(), t.encode() + b"." + raw, hashlib.sha512).hexdigest()
        return any(hmac.compare_digest(expected, s) for s in sigs)
    legacy = headers.get("x-paystack-signature")
    if secret_key and legacy:
        expected = hmac.new(secret_key.encode(), raw, hashlib.sha512).hexdigest()
        return hmac.compare_digest(expected, legacy)
    return False
