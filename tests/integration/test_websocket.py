import pytest
from httpx import AsyncClient
from httpx_ws import WebSocketDisconnect

from tests.integration.common import URL_WS_CHAT, register_user
from tests.integration.ws_helper import ws_connection


async def test_ws_connect_accepts(ac: AsyncClient):
    user = await register_user(ac, login="ws_user")
    async with ws_connection(f"{URL_WS_CHAT}?token={user.access_token}"):
        assert True


async def test_ws_rejects_without_token():
    with pytest.raises(ExceptionGroup) as exc_info:
        async with ws_connection(URL_WS_CHAT):
            pass
    assert any(
        isinstance(e, WebSocketDisconnect) for e in exc_info.value.exceptions
    )
