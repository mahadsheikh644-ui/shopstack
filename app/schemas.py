from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Sku = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_lower=True, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    ),
]
# Upper limits keep values inside PostgreSQL's integer and numeric ranges.
Price = Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]
Stock = Annotated[int, Field(ge=0, le=1_000_000_000)]
Quantity = Annotated[int, Field(gt=0, le=100_000)]
RowId = Annotated[int, Field(gt=0, le=2_147_483_647)]


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserIn(BaseModel):
    email: Email
    password: str = Field(min_length=10, max_length=128)
    role: Literal["admin", "staff"] = "staff"


class UserOut(Out):
    id: int
    email: str
    role: str


class ProductIn(BaseModel):
    sku: Sku
    name: Text
    price: Price
    stock: Stock = 0


class ProductUpdate(BaseModel):
    name: Text
    price: Price


class StockChange(BaseModel):
    change: int = Field(ge=-1_000_000, le=1_000_000, description="Positive adds, negative removes")


class ProductOut(Out):
    id: int
    sku: str
    name: str
    price: Decimal
    stock: int


class OrderItemIn(BaseModel):
    product_id: RowId
    quantity: Quantity


class OrderIn(BaseModel):
    customer_name: Text
    items: list[OrderItemIn] = Field(min_length=1, max_length=100)


class OrderItemOut(Out):
    product_id: int
    quantity: int
    unit_price: Decimal


class OrderOut(Out):
    id: int
    customer_name: str
    status: str
    total: Decimal
    created_at: datetime
    items: list[OrderItemOut]


class InvoiceOut(Out):
    id: int
    number: str
    order_id: int
    total: Decimal
    issued_at: datetime
