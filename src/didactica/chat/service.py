from uuid import UUID

from fastapi import WebSocket


class ConnectionManager:
    def __init__(self):
        self.active: dict[UUID, set[WebSocket]] = {}

    async def connect(self, user_id: UUID, ws: WebSocket) -> None:
        self.active.setdefault(user_id, set()).add(ws)

    def disconnect(self, user_id: UUID, ws: WebSocket) -> None:
        self.active.get(user_id, set()).discard(ws)

    async def send_to_user(self, user_id: UUID, data: dict) -> None:
        for ws in self.active.get(user_id, set()):
            await ws.send_json(data)
