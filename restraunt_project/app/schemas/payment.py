from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel

from app.models.order import PaymentMethod, PaymentStatus
from app.models.payment import PaymentEntryStatus


class PaymentOut(BaseModel):
    id: int
    order_id: int
    created_by_id: int
    amount: Decimal
    method: PaymentMethod
    status: PaymentEntryStatus
    created_at: datetime

    class Config:
        from_attributes = True


class PaymentsSummaryOut(BaseModel):
    total_paid: Decimal
    total_refunded: Decimal
    net_revenue: Decimal
    by_method: dict[PaymentMethod, Decimal]
    pending_orders_amount: Decimal
    pending_orders_count: int
    paid_orders_count: int
    refunded_orders_count: int
    timestamp: datetime

