from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.models.order import Order
from app.realtime.connection_manager import ConnectionManager


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def order_to_payload(order: Order) -> dict[str, Any]:
    return {
        "order_id": order.id,
        "order_number": f"#{order.order_number}",
        "status": order.status.value,
        "payment_status": order.payment_status.value,
        "total_amount": str(order.total_amount),
        "created_by_id": order.created_by_id,
        "items": [
            {
                "menu_item_id": it.menu_item_id,
                "name": getattr(it.menu_item, "name", None),
                "quantity": it.quantity,
                "price": str(it.price),
            }
            for it in (order.items or [])
        ],
        "timestamp": _now_iso(),
    }


class OrderEvents:
    def __init__(self) -> None:
        self.manager = ConnectionManager()

    async def broadcast_new_order(self, order: Order) -> None:
        msg = {"type": "new_order", **order_to_payload(order)}
        await self.manager.broadcast_json_roles(message=msg, roles={"kitchen", "admin"})

    async def broadcast_order_updated(self, order: Order) -> None:
        msg = {"type": "order_updated", **order_to_payload(order)}
        await self.manager.broadcast_json_roles(message=msg, roles={"kitchen", "admin"})
        await self.manager.broadcast_json_user_ids(message=msg, user_ids={int(order.created_by_id)})


order_events = OrderEvents()

