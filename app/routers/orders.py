from collections import Counter
from decimal import Decimal
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload

from app.metrics import ORDERS
from app.models import Invoice, Order, OrderItem, Product
from app.schemas import InvoiceOut, OrderIn, OrderOut, RowId
from app.security import CurrentUser, Db, current_user

router = APIRouter(prefix="/orders", tags=["orders"], dependencies=[Depends(current_user)])


def get_or_404(db: Db, order_id: int) -> Order:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(404, "Order not found")
    return order


def leave_placed(db: Db, order_id: int, status: str) -> Order:
    """Move an order out of 'placed'. Only one of two simultaneous requests can succeed."""
    order = get_or_404(db, order_id)
    result = db.execute(
        update(Order)
        .where(Order.id == order_id, Order.status == "placed")
        .values(status=status)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount == 0:
        raise HTTPException(409, "Only a placed order can be paid or cancelled")
    db.refresh(order)
    return order


@router.post("", response_model=OrderOut, status_code=201)
def create_order(data: OrderIn, user: CurrentUser, db: Db):
    wanted = Counter()
    for item in data.items:
        wanted[item.product_id] += item.quantity

    order = Order(customer_name=data.customer_name, created_by_id=user.id, total=Decimal(0))
    # Always taking products in id order stops two orders from deadlocking each other.
    for product_id, quantity in sorted(wanted.items()):
        # Check and subtract in one statement, so simultaneous orders can't oversell.
        price = db.scalar(
            update(Product)
            .where(Product.id == product_id, Product.stock >= quantity)
            .values(stock=Product.stock - quantity)
            .returning(Product.price)
            .execution_options(synchronize_session=False)
        )
        if price is None:
            db.rollback()
            if db.get(Product, product_id) is None:
                raise HTTPException(404, f"Product {product_id} not found")
            raise HTTPException(409, f"Not enough stock for product {product_id}")
        order.items.append(OrderItem(product_id=product_id, quantity=quantity, unit_price=price))
        order.total += price * quantity

    if order.total >= Decimal(10) ** 12:
        raise HTTPException(422, "Order total is too large")
    db.add(order)
    db.commit()
    ORDERS.labels("placed").inc()
    return order


@router.get("", response_model=list[OrderOut])
def list_orders(
    db: Db,
    status: Literal["placed", "paid", "cancelled"] | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=1_000_000_000)] = 0,
):
    query = select(Order).options(selectinload(Order.items)).order_by(Order.id.desc())
    if status:
        query = query.where(Order.status == status)
    return db.scalars(query.limit(limit).offset(offset)).all()


@router.get("/{order_id}", response_model=OrderOut)
def get_order(order_id: RowId, db: Db):
    return get_or_404(db, order_id)


@router.post("/{order_id}/pay", response_model=InvoiceOut)
def pay_order(order_id: RowId, db: Db):
    """Record that the order was paid and issue its invoice. This does not charge a card."""
    order = leave_placed(db, order_id, "paid")
    invoice = Invoice(number=f"INV-{order.id:06d}", order_id=order.id, total=order.total)
    db.add(invoice)
    db.commit()
    ORDERS.labels("paid").inc()
    return invoice


@router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel_order(order_id: RowId, db: Db):
    order = leave_placed(db, order_id, "cancelled")
    for item in sorted(order.items, key=lambda i: i.product_id):
        db.execute(
            update(Product)
            .where(Product.id == item.product_id)
            .values(stock=Product.stock + item.quantity)
            .execution_options(synchronize_session=False)
        )
    db.commit()
    ORDERS.labels("cancelled").inc()
    return order


@router.get("/{order_id}/invoice", response_model=InvoiceOut)
def get_invoice(order_id: RowId, db: Db):
    invoice = db.scalar(select(Invoice).where(Invoice.order_id == order_id))
    if invoice is None:
        raise HTTPException(404, "This order has no invoice")
    return invoice
