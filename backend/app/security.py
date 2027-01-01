"""Password hashing, JWT tokens, and loading the signed-in shop from a bearer token."""

from datetime import UTC, datetime, timedelta

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .models import Shop

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")
ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    """One-way bcrypt hash. The password itself is never stored."""
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    """True when the password matches the stored hash."""
    return bcrypt.checkpw(password.encode(), hashed.encode())


def create_token(shop_id: int) -> str:
    """Signed JWT whose subject is the shop id."""
    settings = get_settings()
    expires = datetime.now(UTC) + timedelta(minutes=settings.jwt_expiry_minutes)
    return jwt.encode({"sub": str(shop_id), "exp": expires}, settings.jwt_secret, algorithm=ALGORITHM)


def current_shop(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)) -> Shop:
    """The shop named in a valid token. Any failure is the same 401, so tokens cannot be probed."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, get_settings().jwt_secret, algorithms=[ALGORITHM])
        shop_id = int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise unauthorized from None
    shop = db.get(Shop, shop_id)
    if shop is None:
        raise unauthorized
    return shop
