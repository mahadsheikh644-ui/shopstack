from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.models import Product
from app.schemas import ProductIn, ProductOut, ProductUpdate, RowId, StockChange
from app.security import Db, current_user, require_admin

router = APIRouter(prefix="/products", tags=["products"], dependencies=[Depends(current_user)])
admin_only = [Depends(require_admin)]


def get_or_404(db: Db, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(404, "Product not found")
    return product


@router.get("", response_model=list[ProductOut])
def list_products(
    db: Db,
    low_stock: Annotated[int | None, Query(ge=0, le=1_000_000_000)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=1_000_000_000)] = 0,
):
    query = select(Product).order_by(Product.id).limit(limit).offset(offset)
    if low_stock is not None:
        query = query.where(Product.stock <= low_stock)
    return db.scalars(query).all()


@router.post("", response_model=ProductOut, status_code=201, dependencies=admin_only)
def create_product(data: ProductIn, db: Db):
    product = Product(**data.model_dump())
    db.add(product)
    try:
        db.commit()
    except IntegrityError:
        raise HTTPException(409, "SKU already exists") from None
    db.refresh(product)
    return product


@router.get("/{product_id}", response_model=ProductOut)
def get_product(product_id: RowId, db: Db):
    return get_or_404(db, product_id)


@router.put("/{product_id}", response_model=ProductOut, dependencies=admin_only)
def update_product(product_id: RowId, data: ProductUpdate, db: Db):
    product = get_or_404(db, product_id)
    product.name = data.name
    product.price = data.price
    db.commit()
    db.refresh(product)
    return product


@router.post("/{product_id}/stock", response_model=ProductOut, dependencies=admin_only)
def change_stock(product_id: RowId, data: StockChange, db: Db):
    product = get_or_404(db, product_id)
    new_stock = Product.stock + data.change
    result = db.execute(
        update(Product)
        .where(Product.id == product_id, new_stock.between(0, 1_000_000_000))
        .values(stock=new_stock)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount == 0:
        raise HTTPException(409, "Stock would go out of range")
    db.commit()
    db.refresh(product)
    return product
