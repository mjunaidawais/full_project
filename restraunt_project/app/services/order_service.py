from __future__ import annotations

from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.settings import get_settings
from app.models.menu_item import MenuItem
from app.models.order import Order, OrderItem, OrderStatus, PaymentStatus
from app.models.user import Role, User
from app.schemas.order import OrderCreate
from app.utils.errors import AppError


class OrderService:
    ORDER_NUMBER_OFFSET = 100

    @staticmethod
    def _compute_subtotal(items: list[OrderItem]) -> Decimal:
        total = Decimal("0.00")
        for it in items:
            total += (Decimal(it.quantity) * Decimal(it.price))
        return total

    @staticmethod
    def _clamp_money(v: Decimal) -> Decimal:
        if v < 0:
            return Decimal("0.00")
        return v.quantize(Decimal("0.01"))

    @staticmethod
    def _compute_financials(*, subtotal: Decimal, discount_amount: Decimal, tax_rate_percent: Decimal) -> tuple[Decimal, Decimal, Decimal]:
        subtotal = OrderService._clamp_money(Decimal(str(subtotal)))
        discount_amount = OrderService._clamp_money(Decimal(str(discount_amount)))
        if discount_amount > subtotal:
            discount_amount = subtotal

        discounted = subtotal - discount_amount
        tax_amount = OrderService._clamp_money(discounted * (Decimal(str(tax_rate_percent)) / Decimal("100")))
        total = OrderService._clamp_money(discounted + tax_amount)
        return discount_amount, tax_amount, total

    @staticmethod
    def create_order(db: Session, *, payload: OrderCreate, cashier: User) -> Order:
        if cashier.role != Role.cashier:
            raise AppError("Forbidden", status_code=403, code="forbidden")

        if not payload.items:
            raise AppError("Order must have at least one item", status_code=422, code="order_empty")

        menu_ids = [i.menu_item_id for i in payload.items]
        menu_items = db.query(MenuItem).filter(MenuItem.id.in_(menu_ids)).all()
        menu_by_id = {m.id: m for m in menu_items}

        missing = [mid for mid in set(menu_ids) if mid not in menu_by_id]
        if missing:
            raise AppError(
                f"Menu item(s) not found: {sorted(missing)}",
                status_code=404,
                code="menu_item_not_found",
            )

        order = Order(
            order_number=0,  # set after flush using id
            status=OrderStatus.pending,
            payment_status=PaymentStatus.unpaid,
            subtotal=Decimal("0.00"),
            tax_amount=Decimal("0.00"),
            discount_amount=Decimal("0.00"),
            total_amount=Decimal("0.00"),
            created_by_id=cashier.id,
        )

        items: list[OrderItem] = []
        for req in payload.items:
            if req.quantity < 1:
                raise AppError("Quantity must be >= 1", status_code=422, code="invalid_quantity")

            mi = menu_by_id[req.menu_item_id]
            if not mi.is_available:
                raise AppError(
                    f"Menu item not available: {mi.name}",
                    status_code=409,
                    code="menu_item_unavailable",
                )

            items.append(
                OrderItem(
                    menu_item_id=mi.id,
                    quantity=req.quantity,
                    price=Decimal(mi.price),
                )
            )

        order.items = items
        subtotal = OrderService._compute_subtotal(order.items)

        discount_amount = Decimal("0.00")
        if payload.discount_amount is not None and payload.discount_percent is not None:
            raise AppError("Provide either discount_amount or discount_percent", status_code=422, code="invalid_discount")
        if payload.discount_amount is not None:
            discount_amount = Decimal(str(payload.discount_amount))
        if payload.discount_percent is not None:
            discount_amount = (subtotal * (Decimal(str(payload.discount_percent)) / Decimal("100"))).quantize(Decimal("0.01"))

        settings = get_settings()
        disc, tax, total = OrderService._compute_financials(
            subtotal=subtotal,
            discount_amount=discount_amount,
            tax_rate_percent=Decimal(str(settings.tax_rate_percent)),
        )

        order.subtotal = subtotal.quantize(Decimal("0.01"))
        order.discount_amount = disc
        order.tax_amount = tax
        order.total_amount = total

        db.add(order)
        db.flush()  # get order.id
        order.order_number = int(order.id) + OrderService.ORDER_NUMBER_OFFSET
        db.add(order)
        db.commit()
        db.refresh(order)
        return order

    @staticmethod
    def list_orders(db: Session, *, actor: User) -> list[Order]:
        q = db.query(Order).order_by(Order.id.desc())
        if actor.role == Role.cashier:
            q = q.filter(Order.created_by_id == actor.id)
        return q.all()

    @staticmethod
    def get_order(db: Session, *, order_id: int, actor: User) -> Order:
        q = db.query(Order).filter(Order.id == order_id)
        if actor.role == Role.cashier:
            q = q.filter(Order.created_by_id == actor.id)
        order = q.first()
        if not order:
            raise AppError("Order not found", status_code=404, code="order_not_found")
        return order

    @staticmethod
    def update_status(db: Session, *, order_id: int, status: OrderStatus) -> Order:
        order = db.query(Order).filter(Order.id == order_id).first()
        if not order:
            raise AppError("Order not found", status_code=404, code="order_not_found")
        order.status = status
        db.add(order)
        db.commit()
        db.refresh(order)
        return order

    @staticmethod
    def update_payment(db: Session, *, order_id: int, payment_status: PaymentStatus, actor: User) -> Order:
        q = db.query(Order).filter(Order.id == order_id)
        if actor.role == Role.cashier:
            q = q.filter(Order.created_by_id == actor.id)
        order = q.first()
        if not order:
            raise AppError("Order not found", status_code=404, code="order_not_found")
        order.payment_status = payment_status
        db.add(order)
        db.commit()
        db.refresh(order)
        return order

