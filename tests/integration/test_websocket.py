import asyncio

import pytest
from httpx import AsyncClient
from httpx_ws import WebSocketDisconnect

from didactica.chat.schemas import WebsocketMessage
from tests.integration.common import (
    URL_WS_CHAT,
    AsyncWaitGroup,
    register_user,
    send_message_by_regresp,
)
from tests.integration.ws_helper import ws_connection

STANDARD_TIMEOUT = 1.5


async def test_ws_connect_accepts(
    ac: AsyncClient,
):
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


async def test_ws_sends_message(
    ac: AsyncClient,
):
    user1 = await register_user(ac, login="user1")
    user2 = await register_user(ac, login="user2")

    async with ws_connection(
        f"{URL_WS_CHAT}?token={user2.access_token}"
    ) as conn:
        await send_message_by_regresp(ac, user1, user2, text="text")
        d = await conn.receive_json(timeout=0.5)
        msg = WebsocketMessage.model_validate(d)
        assert msg.message.text == "text"


async def test_ws_sends_message_only_to_recipient(
    ac: AsyncClient,
):
    user1 = await register_user(ac, login="user1")
    user2 = await register_user(ac, login="user2")
    user3 = await register_user(ac, login="user3")
    timeout = 0.3
    wg = AsyncWaitGroup(n=3)

    async def listen_2_for_1() -> None:
        nonlocal wg
        async with ws_connection(
            f"{URL_WS_CHAT}?token={user2.access_token}"
        ) as conn:
            wg.done()
            d = await conn.receive_json(timeout=timeout)
            msg = WebsocketMessage.model_validate(d)
            assert msg.message.text == "text"

    async def listen_3_for_1() -> None:
        nonlocal wg
        async with ws_connection(
            f"{URL_WS_CHAT}?token={user3.access_token}"
        ) as conn:
            wg.done()
            with pytest.raises(TimeoutError):
                await conn.receive_json(timeout=timeout)

    async def listen_1_for_2() -> None:
        nonlocal wg
        async with ws_connection(
            f"{URL_WS_CHAT}?token={user1.access_token}"
        ) as conn:
            wg.done()
            with pytest.raises(TimeoutError):
                await conn.receive_json(timeout=timeout)

    tasks = [
        asyncio.create_task(c)
        for c in (listen_2_for_1(), listen_3_for_1(), listen_1_for_2())
    ]

    await wg.wait()

    _ = await send_message_by_regresp(ac, user1, user2, text="text")

    done, pending = await asyncio.wait(tasks, timeout=timeout)
    assert pending == set()
    for t in done:
        assert t.result() is None


async def test_ws_sends_message_in_2_connections(
    ac: AsyncClient,
):
    user1 = await register_user(ac, login="user1")
    user2 = await register_user(ac, login="user2")
    timeout = 2
    wg = AsyncWaitGroup(n=2)

    async def listen_2_for_1() -> None:
        nonlocal wg
        async with ws_connection(
            f"{URL_WS_CHAT}?token={user2.access_token}"
        ) as conn:
            wg.done()
            d = await conn.receive_json(timeout=timeout)
            msg = WebsocketMessage.model_validate(d)
            assert msg.message.text == "text"

    tasks = [
        asyncio.create_task(c) for c in (listen_2_for_1(), listen_2_for_1())
    ]

    await wg.wait()

    _ = await send_message_by_regresp(ac, user1, user2, text="text")

    done, pending = await asyncio.wait(tasks, timeout=timeout)
    assert pending == set()
    for t in done:
        assert t.result() is None
