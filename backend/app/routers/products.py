"""Product list, add, edit and restock. Rules live in services.products."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from ..db import get_db
from ..errors import AppError
from ..http import http_error
from ..models import Shop
from ..schemas import ProductIn, ProductOut, ProductUpdate, Restock
from ..security import current_shop
from ..services import products as product_service

router = APIRouter(prefix="/api/products", tags=["products"])


@router.get("", response_model=list[ProductOut])
def list_products(shop: Shop = Depends(current_shop), db: Session = Depends(get_db)):
    """Every product in the signed-in shop."""
    return product_service.list_products(db, shop)


@router.post("", response_model=ProductOut, status_code=status.HTTP_201_CREATED)
def create_product(body: ProductIn, shop: Shop = Depends(current_shop), db: Session = Depends(get_db)):
    """Add a product to the signed-in shop."""
    try:
        return product_service.create_product(db, shop, body)
    except AppError as err:
        raise http_error(err) from None


@router.patch("/{product_id}", response_model=ProductOut)
def update_product(product_id: int, body: ProductUpdate, shop: Shop = Depends(current_shop), db: Session = Depends(get_db)):
    """Change a product's name, price or warning level."""
    try:
        return product_service.update_product(db, shop, product_id, body)
    except AppError as err:
        raise http_error(err) from None


@router.post("/{product_id}/restock", response_model=ProductOut)
def restock(product_id: int, body: Restock, shop: Shop = Depends(current_shop), db: Session = Depends(get_db)):
    """Add stock that came in."""
    try:
        return product_service.restock(db, shop, product_id, body)
    except AppError as err:
        raise http_error(err) from None
