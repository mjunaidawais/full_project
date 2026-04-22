from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
import anyio

from app.core.deps import get_db, require_roles
from app.models.order import OrderStatus, PaymentStatus
from app.models.user import Role, User
from app.realtime.orders_events import order_events
from app.schemas.order import (
    OrderCreate,
    OrderOut,
    OrderPayRequest,
    OrderPaymentUpdate,
    OrderRefundRequest,
    OrderStatusUpdate,
)
from app.services.order_service import OrderService
from app.services.payment_service import PaymentService


router = APIRouter(prefix="/orders", tags=["orders"])


@router.post("", response_model=OrderOut)
def create_order(
    payload: OrderCreate,
    db: Session = Depends(get_db),
    cashier: User = Depends(require_roles([Role.cashier])),
) -> OrderOut:
    order = OrderService.create_order(db, payload=payload, cashier=cashier)
    anyio.from_thread.run(order_events.broadcast_new_order, order)
    return order


@router.get("", response_model=list[OrderOut], dependencies=[Depends(require_roles([Role.admin, Role.cashier, Role.kitchen]))])
def list_orders(
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles([Role.admin, Role.cashier, Role.kitchen])),
) -> list[OrderOut]:
    return OrderService.list_orders(db, actor=actor)


@router.get("/{order_id}", response_model=OrderOut, dependencies=[Depends(require_roles([Role.admin, Role.cashier, Role.kitchen]))])
def get_order(
    order_id: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles([Role.admin, Role.cashier, Role.kitchen])),
) -> OrderOut:
    return OrderService.get_order(db, order_id=order_id, actor=actor)


@router.patch(
    "/{order_id}/status",
    response_model=OrderOut,
    dependencies=[Depends(require_roles([Role.admin, Role.kitchen]))],
)
def update_order_status(
    order_id: int,
    payload: OrderStatusUpdate,
    db: Session = Depends(get_db),
) -> OrderOut:
    order = OrderService.update_status(db, order_id=order_id, status=payload.status)
    anyio.from_thread.run(order_events.broadcast_order_updated, order)
    return order


@router.patch(
    "/{order_id}/payment",
    response_model=OrderOut,
    dependencies=[Depends(require_roles([Role.admin, Role.cashier]))],
)
def update_order_payment(
    order_id: int,
    payload: OrderPaymentUpdate,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles([Role.admin, Role.cashier])),
) -> OrderOut:
    return OrderService.update_payment(
        db,
        order_id=order_id,
        payment_status=payload.payment_status,
        actor=actor,
    )


@router.patch(
    "/{order_id}/pay",
    response_model=OrderOut,
    dependencies=[Depends(require_roles([Role.admin, Role.cashier]))],
)
def pay_order(
    order_id: int,
    payload: OrderPayRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles([Role.admin, Role.cashier])),
) -> OrderOut:
    order = PaymentService.process_payment(
        db,
        order_id=order_id,
        actor=actor,
        method=payload.method,
        amount=payload.amount,
    )
    anyio.from_thread.run(order_events.broadcast_order_updated, order)
    return order


@router.patch(
    "/{order_id}/refund",
    response_model=OrderOut,
    dependencies=[Depends(require_roles([Role.admin]))],
)
def refund_order(
    order_id: int,
    payload: OrderRefundRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_roles([Role.admin])),
) -> OrderOut:
    order = PaymentService.process_refund(db, order_id=order_id, actor=actor, amount=payload.amount)
    anyio.from_thread.run(order_events.broadcast_order_updated, order)
    return order

