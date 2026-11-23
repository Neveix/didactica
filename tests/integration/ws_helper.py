from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from httpx import AsyncClient
from httpx_ws import AsyncWebSocketSession, aconnect_ws
from httpx_ws.transport import ASGIWebSocketTransport

from didactica.main import app


@asynccontextmanager
async def ws_client() -> AsyncGenerator[AsyncClient]:
    async with AsyncClient(
        headers={"Host": "test.com"},
        transport=ASGIWebSocketTransport(app),
        base_url="http://test.com",
    ) as client:
        yield client


@asynccontextmanager
async def ws_connection(path: str) -> AsyncGenerator[AsyncWebSocketSession]:
    async with ws_client() as client, aconnect_ws(path, client) as ws:
        yield ws
