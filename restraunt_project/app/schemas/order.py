from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

from app.models.order import OrderStatus, PaymentMethod, PaymentStatus


class OrderItemCreate(BaseModel):
    menu_item_id: int
    quantity: int = Field(ge=1, le=999)


class OrderCreate(BaseModel):
    items: list[OrderItemCreate] = Field(min_length=1)
    discount_amount: Decimal | None = Field(default=None, ge=0)
    discount_percent: Decimal | None = Field(default=None, ge=0, le=100)


class OrderItemOut(BaseModel):
    id: int
    menu_item_id: int
    quantity: int
    price: Decimal

    class Config:
        from_attributes = True


class OrderOut(BaseModel):
    id: int
    order_number: str
    status: OrderStatus
    payment_status: PaymentStatus
    payment_method: PaymentMethod | None = None
    paid_at: datetime | None = None
    subtotal: Decimal
    tax_amount: Decimal
    discount_amount: Decimal
    total_amount: Decimal
    created_at: datetime
    created_by_id: int
    items: list[OrderItemOut]

    @field_validator("order_number", mode="before")
    @classmethod
    def _format_order_number(cls, v):
        if isinstance(v, int):
            return f"#{v}"
        if isinstance(v, str) and v and not v.startswith("#") and v.isdigit():
            return f"#{v}"
        return v

    class Config:
        from_attributes = True


class OrderStatusUpdate(BaseModel):
    status: OrderStatus


class OrderPaymentUpdate(BaseModel):
    payment_status: PaymentStatus


class OrderPayRequest(BaseModel):
    amount: Decimal | None = Field(default=None, gt=0)
    method: PaymentMethod


class OrderRefundRequest(BaseModel):
    amount: Decimal | None = Field(default=None, gt=0)

