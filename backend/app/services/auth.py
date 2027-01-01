"""Creating a shop and signing in. Limits and the demo restore live here, not in the route."""

import logging
from datetime import timedelta

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from ..config import DEMO_EMAIL
from ..errors import Conflict, TooMany, Unauthorized
from ..models import Shop
from ..repositories import shops as shop_rows
from ..schemas import Register, Token
from ..security import create_token, hash_password, verify_password
from . import demo, throttle


def register(db: Session, body: Register, client_address: str) -> Token:
    """Create a shop and return a token. Sign-ups are capped per network and across the site."""
    email = body.email.lower()
    if email == DEMO_EMAIL or shop_rows.by_email(db, email):
        raise Conflict("An account with this email already exists")
    network = throttle.key("signup", client_address)
    wait = throttle.take(db, network, throttle.SIGNUPS_PER_NETWORK, timedelta(hours=1))
    wait = wait or throttle.take(db, throttle.key("signup-site", "all"), throttle.SIGNUPS_PER_SITE, timedelta(days=1))
    if wait:
        raise TooMany(
            "Too many new shops just now. Try again later, or look around the demo shop.",
            retry_after=wait,
        )
    shop = Shop(name=body.shop_name.strip(), email=email, password_hash=hash_password(body.password))
    shop_rows.add(db, shop)
    db.commit()
    return Token(access_token=create_token(shop.id))


def login(db: Session, email: str, password: str) -> Token:
    """Check the password and return a token. The demo shop is never locked, and is restored if it was left alone."""
    email = email.lower()
    # Locking the demo shop would protect nothing and let one visitor shut out everyone else.
    attempts = throttle.key("login", email)
    wait = 0 if email == DEMO_EMAIL else throttle.take(db, attempts, throttle.MAX_FAILURES, throttle.LOCK_WINDOW)
    if wait:
        raise TooMany(
            f"Too many wrong passwords. Try again in {wait // 60 + 1} minutes.",
            retry_after=wait,
        )
    shop = shop_rows.by_email(db, email)
    if shop is None or not verify_password(password, shop.password_hash):
        raise Unauthorized("Wrong email or password")
    throttle.clear(db, attempts)  # only wrong passwords stay counted
    shop_id = shop.id
    if email == DEMO_EMAIL:
        try:
            demo.restore_if_left_alone(db, shop)
        except SQLAlchemyError:  # tidying up must never keep a visitor out
            db.rollback()
            logging.getLogger(__name__).exception("Could not restore the demo shop")
    return Token(access_token=create_token(shop_id))
