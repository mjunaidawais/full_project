from __future__ import annotations

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.core.deps import get_db
from app.core.security import decode_token
from app.core.settings import get_settings
from app.models.user import Role, User
from app.realtime.orders_events import order_events
from app.utils.errors import AppError


router = APIRouter(tags=["realtime"])


def _get_user_from_token(db: Session, token: str) -> User:
    if not token:
        raise AppError("Not authenticated", status_code=401, code="not_authenticated")

    settings = get_settings()
    try:
        payload = decode_token(token=token, secret_key=settings.secret_key, algorithm=settings.jwt_algorithm)
    except ValueError:
        raise AppError("Invalid or expired token", status_code=401, code="invalid_token")

    subject = payload.get("sub")
    if not subject:
        raise AppError("Invalid token subject", status_code=401, code="invalid_token")

    try:
        user_id = int(subject)
    except ValueError:
        raise AppError("Invalid token subject", status_code=401, code="invalid_token")

    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise AppError("User not found or inactive", status_code=401, code="user_inactive")
    return user


@router.websocket("/ws/orders")
async def ws_orders(websocket: WebSocket, db: Session = Depends(get_db)) -> None:
    # Browsers can’t attach Authorization headers to WebSocket reliably,
    # so we accept the JWT as `?token=...`.
    token = websocket.query_params.get("token", "")

    try:
        user = _get_user_from_token(db, token)
    except AppError as e:
        await websocket.close(code=4401, reason=e.message)
        return

    if user.role not in {Role.kitchen, Role.admin, Role.cashier}:
        await websocket.close(code=4403, reason="Forbidden")
        return

    await order_events.manager.connect(websocket, user=user)
    try:
        while True:
            # keep connection open; ignore any inbound messages
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await order_events.manager.disconnect(websocket)

