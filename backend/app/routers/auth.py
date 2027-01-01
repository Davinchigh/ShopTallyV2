"""Sign-up, login and the signed-in shop. Rules live in services.auth."""

from fastapi import APIRouter, Depends, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from ..db import get_db
from ..errors import AppError
from ..http import http_error
from ..models import Shop
from ..schemas import Register, ShopOut, Token
from ..security import current_shop
from ..services import auth as auth_service
from ..services.throttle import client_address

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=Token, status_code=status.HTTP_201_CREATED)
def register(body: Register, request: Request, db: Session = Depends(get_db)) -> Token:
    """Create a shop and return a bearer token."""
    try:
        return auth_service.register(db, body, client_address(request))
    except AppError as err:
        raise http_error(err) from None


@router.post("/login", response_model=Token)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)) -> Token:
    """Check email and password and return a bearer token."""
    try:
        return auth_service.login(db, form.username, form.password)
    except AppError as err:
        raise http_error(err) from None


@router.get("/me", response_model=ShopOut)
def me(shop: Shop = Depends(current_shop)) -> Shop:
    """The shop that owns the current token."""
    return shop
