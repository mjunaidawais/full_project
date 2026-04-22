from __future__ import annotations

import asyncio
from typing import Any

from fastapi import WebSocket

from app.models.user import User


class ConnectionManager:
    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._connections: dict[WebSocket, User] = {}

    async def connect(self, websocket: WebSocket, *, user: User) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections[websocket] = user

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._connections.pop(websocket, None)

    async def broadcast_json(self, message: dict[str, Any]) -> None:
        async with self._lock:
            targets = list(self._connections.keys())

        if not targets:
            return

        await asyncio.gather(*(self._safe_send(ws, message) for ws in targets))

    async def broadcast_json_roles(self, *, message: dict[str, Any], roles: set[str]) -> None:
        async with self._lock:
            targets = [ws for ws, user in self._connections.items() if user.role.value in roles]

        await asyncio.gather(*(self._safe_send(ws, message) for ws in targets))

    async def broadcast_json_user_ids(self, *, message: dict[str, Any], user_ids: set[int]) -> None:
        async with self._lock:
            targets = [ws for ws, user in self._connections.items() if int(user.id) in user_ids]

        await asyncio.gather(*(self._safe_send(ws, message) for ws in targets))

    async def _safe_send(self, websocket: WebSocket, message: dict[str, Any]) -> None:
        try:
            await websocket.send_json(message)
        except Exception:
            await self.disconnect(websocket)

