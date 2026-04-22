from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.deps import get_db, require_roles
from app.models.order import Order, PaymentMethod, PaymentStatus
from app.models.payment import Payment, PaymentEntryStatus
from app.models.user import Role
from app.schemas.payment import PaymentsSummaryOut


router = APIRouter(prefix="/payments", tags=["payments"])


@router.get("/summary", response_model=PaymentsSummaryOut, dependencies=[Depends(require_roles([Role.admin]))])
def payments_summary(db: Session = Depends(get_db)) -> PaymentsSummaryOut:
    total_paid = (
        db.query(func.coalesce(func.sum(Payment.amount), 0))
        .filter(Payment.status == PaymentEntryStatus.paid)
        .scalar()
    )
    total_refunded = (
        db.query(func.coalesce(func.sum(Payment.amount), 0))
        .filter(Payment.status == PaymentEntryStatus.refunded)
        .scalar()
    )

    total_paid_d = Decimal(str(total_paid))
    total_refunded_d = Decimal(str(total_refunded))
    net = total_paid_d - total_refunded_d

    by_method: dict[PaymentMethod, Decimal] = {}
    rows = (
        db.query(Payment.method, func.coalesce(func.sum(Payment.amount), 0))
        .filter(Payment.status == PaymentEntryStatus.paid)
        .group_by(Payment.method)
        .all()
    )
    for method, amt in rows:
        try:
            by_method[PaymentMethod(method)] = Decimal(str(amt))
        except Exception:
            continue

    pending_orders_amount = (
        db.query(func.coalesce(func.sum(Order.total_amount), 0))
        .filter(Order.payment_status == PaymentStatus.unpaid)
        .scalar()
    )
    pending_orders_count = db.query(func.count(Order.id)).filter(Order.payment_status == PaymentStatus.unpaid).scalar()
    paid_orders_count = db.query(func.count(Order.id)).filter(Order.payment_status == PaymentStatus.paid).scalar()
    refunded_orders_count = db.query(func.count(Order.id)).filter(Order.payment_status == PaymentStatus.refunded).scalar()

    return PaymentsSummaryOut(
        total_paid=total_paid_d,
        total_refunded=total_refunded_d,
        net_revenue=net,
        by_method=by_method,
        pending_orders_amount=Decimal(str(pending_orders_amount)),
        pending_orders_count=int(pending_orders_count or 0),
        paid_orders_count=int(paid_orders_count or 0),
        refunded_orders_count=int(refunded_orders_count or 0),
        timestamp=datetime.now(timezone.utc),
    )

