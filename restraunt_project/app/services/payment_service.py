from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.order import Order, PaymentMethod, PaymentStatus
from app.models.payment import Payment, PaymentEntryStatus
from app.models.user import Role, User
from app.utils.errors import AppError


class PaymentService:
    @staticmethod
    def _net_paid(db: Session, *, order_id: int) -> Decimal:
        paid = (
            db.query(func.coalesce(func.sum(Payment.amount), 0))
            .filter(Payment.order_id == order_id, Payment.status == PaymentEntryStatus.paid)
            .scalar()
        )
        refunded = (
            db.query(func.coalesce(func.sum(Payment.amount), 0))
            .filter(Payment.order_id == order_id, Payment.status == PaymentEntryStatus.refunded)
            .scalar()
        )
        return Decimal(str(paid)) - Decimal(str(refunded))

    @staticmethod
    def _get_order_for_actor(db: Session, *, order_id: int, actor: User) -> Order:
        q = db.query(Order).filter(Order.id == order_id)
        if actor.role == Role.cashier:
            q = q.filter(Order.created_by_id == actor.id)
        order = q.first()
        if not order:
            raise AppError("Order not found", status_code=404, code="order_not_found")
        return order

    @staticmethod
    def process_payment(
        db: Session,
        *,
        order_id: int,
        actor: User,
        method: PaymentMethod,
        amount: Decimal | None = None,
    ) -> Order:
        if actor.role not in {Role.cashier, Role.admin}:
            raise AppError("Forbidden", status_code=403, code="forbidden")

        order = PaymentService._get_order_for_actor(db, order_id=order_id, actor=actor)
        if order.payment_status == PaymentStatus.refunded:
            raise AppError("Order is refunded", status_code=409, code="order_refunded")

        net_paid = PaymentService._net_paid(db, order_id=order.id)
        remaining = Decimal(str(order.total_amount)) - net_paid
        if remaining <= 0:
            raise AppError("Order already paid", status_code=409, code="order_already_paid")

        pay_amount = remaining if amount is None else Decimal(str(amount))
        if pay_amount <= 0:
            raise AppError("Invalid amount", status_code=422, code="invalid_amount")
        if pay_amount > remaining:
            raise AppError("Amount exceeds remaining balance", status_code=409, code="amount_exceeds_remaining")

        entry = Payment(
            order_id=order.id,
            created_by_id=actor.id,
            amount=pay_amount,
            method=method.value,
            status=PaymentEntryStatus.paid,
        )
        db.add(entry)
        db.flush()

        net_paid2 = net_paid + pay_amount
        if net_paid2 >= Decimal(str(order.total_amount)):
            order.payment_status = PaymentStatus.paid
            order.payment_method = method.value
            order.paid_at = datetime.now(timezone.utc)
        else:
            order.payment_status = PaymentStatus.unpaid
            order.payment_method = method.value

        db.add(order)
        db.commit()
        db.refresh(order)
        return order

    @staticmethod
    def process_refund(
        db: Session,
        *,
        order_id: int,
        actor: User,
        amount: Decimal | None = None,
    ) -> Order:
        if actor.role != Role.admin:
            raise AppError("Forbidden", status_code=403, code="forbidden")

        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            raise AppError("Order not found", status_code=404, code="order_not_found")

        net_paid = PaymentService._net_paid(db, order_id=order.id)
        if net_paid <= 0:
            raise AppError("Nothing to refund", status_code=409, code="nothing_to_refund")

        refund_amount = net_paid if amount is None else Decimal(str(amount))
        if refund_amount <= 0:
            raise AppError("Invalid amount", status_code=422, code="invalid_amount")
        if refund_amount > net_paid:
            raise AppError("Amount exceeds paid total", status_code=409, code="amount_exceeds_paid")

        # If we have a known method on the order use it; otherwise fall back to "cash".
        method = order.payment_method or PaymentMethod.cash.value

        entry = Payment(
            order_id=order.id,
            created_by_id=actor.id,
            amount=refund_amount,
            method=method,
            status=PaymentEntryStatus.refunded,
        )
        db.add(entry)
        db.flush()

        net_after = net_paid - refund_amount
        if net_after <= 0:
            order.payment_status = PaymentStatus.refunded
            order.payment_method = method
        else:
            order.payment_status = PaymentStatus.paid
            order.payment_method = method

        db.add(order)
        db.commit()
        db.refresh(order)
        return order

