from __future__ import annotations

import enum
from decimal import Decimal

from sqlalchemy import Enum, ForeignKey, Index, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class PaymentEntryStatus(str, enum.Enum):
    paid = "paid"
    refunded = "refunded"


class Payment(Base):
    __tablename__ = "payments"
    __table_args__ = (
        Index("ix_payments_created_at", "created_at"),
        Index("ix_payments_status_created_at", "status", "created_at"),
        Index("ix_payments_method_created_at", "method", "created_at"),
        Index("ix_payments_order_status", "order_id", "status"),
    )

    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True, nullable=False)
    created_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)

    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    method: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[PaymentEntryStatus] = mapped_column(
        Enum(PaymentEntryStatus, name="payment_entry_status_enum", native_enum=False),
        index=True,
        nullable=False,
    )

    order = relationship("Order", back_populates="payments")
    created_by = relationship("User", lazy="joined")

