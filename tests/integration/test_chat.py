from httpx import AsyncClient
from sqlalchemy import select

from didactica.auth.deps import DbSession
from didactica.chat.schemas import (
    GetMessagesParams,
    GetMessagesResponse,
    SendMessageRequest,
    SendMessageResponse,
)
from didactica.models import MessageDB
from tests.integration.common import (
    URL_GET_MESSAGES,
    URL_SEND_MESSAGE,
    register_user,
)


async def test_send_returns_401_without_headers(
    async_client: AsyncClient,
):
    # Arrange
    url = URL_SEND_MESSAGE
    payload = {"text": "some text"}

    # Act
    resp = await async_client.post(
        url,
        json=payload,
    )

    # Assert
    assert resp.status_code == 401


async def test_send_returns_201_with_valid_data(
    async_client: AsyncClient,
):
    # Arrange
    url = URL_SEND_MESSAGE
    recipient_login = "recipient_login"
    register_sender_resp = await register_user(
        async_client,
    )
    register_recipient_resp = await register_user(
        async_client,
        login=recipient_login,
    )
    payload = SendMessageRequest(
        text="some text",
        recipient_login=recipient_login,
    )

    # Act
    resp = await async_client.post(
        url,
        json=payload.model_dump(),
        headers={
            "Authorization": f"Bearer {register_sender_resp.access_token}"
        },
    )

    # Assert
    assert resp.status_code == 201
    message = SendMessageResponse.model_validate(resp.json()).message
    assert message.sender_login == register_sender_resp.login
    assert message.recipient_login == register_recipient_resp.login


async def test_send_persists_message_in_db(
    async_client: AsyncClient,
    db_session: DbSession,
):
    # Arrange
    url = URL_SEND_MESSAGE
    recipient_login = "recipient_login"
    register_sender_resp = await register_user(
        async_client,
    )
    register_recipient_resp = await register_user(
        async_client,
        login=recipient_login,
    )
    payload = SendMessageRequest(
        text="some text",
        recipient_login=recipient_login,
    )

    # Act
    resp = await async_client.post(
        url,
        json=payload.model_dump(),
        headers={
            "Authorization": f"Bearer {register_sender_resp.access_token}"
        },
    )

    # Assert
    assert resp.status_code == 201
    resp = SendMessageResponse.model_validate(resp.json())
    message_db = await db_session.scalar(
        select(MessageDB).where(MessageDB.id == resp.message.id)
    )
    assert message_db
    assert message_db.text == "some text"
    assert message_db.sender_id == register_sender_resp.id
    assert message_db.recipient_id == register_recipient_resp.id


async def test_send_returns_404_with_unknown_recipient(
    async_client: AsyncClient,
):
    # Arrange
    url = URL_SEND_MESSAGE
    recipient_login = "recipient_login"
    register_sender_resp = await register_user(
        async_client,
    )
    payload = SendMessageRequest(
        text="some text",
        recipient_login=recipient_login,
    )

    # Act
    resp = await async_client.post(
        url,
        json=payload.model_dump(),
        headers={
            "Authorization": f"Bearer {register_sender_resp.access_token}"
        },
    )

    # Assert
    assert resp.status_code == 404


async def test_send_returns_422_with_sender_login_in_body(
    async_client: AsyncClient,
):
    # Arrange
    url = URL_SEND_MESSAGE
    recipient_login = "recipient_login"
    fake_login = "fake_login"
    register_sender_resp = await register_user(async_client)
    await register_user(async_client, login=recipient_login)
    payload = SendMessageRequest(
        text="some text",
        recipient_login=recipient_login,
    ).model_dump()
    payload["sender_login"] = fake_login

    # Act
    resp = await async_client.post(
        url,
        json=payload,
        headers={
            "Authorization": f"Bearer {register_sender_resp.access_token}"
        },
    )

    # Assert
    assert resp.status_code == 422


async def test_get_returns_200_get_no_messages(
    async_client: AsyncClient,
):
    # Arrange
    url = URL_GET_MESSAGES
    sender = await register_user(async_client, login="sender")
    recipient = await register_user(async_client, login="recipient")
    params = GetMessagesParams()

    # Act
    resp = await async_client.get(
        url + recipient.login,
        params=params.model_dump(),
        headers={"Authorization": f"Bearer {sender.access_token}"},
    )

    # Assert
    assert resp.status_code == 200
    body = GetMessagesResponse.model_validate(resp.json())
    assert body.messages == []


async def test_get_returns_401_with_no_headers(
    async_client: AsyncClient,
):
    # Arrange
    url = URL_GET_MESSAGES
    sender = await register_user(async_client, login="sender")
    recipient = await register_user(async_client, login="recipient")
    params = GetMessagesParams()

    # Act
    resp = await async_client.get(
        url + recipient.login,
        params=params.model_dump(),
        headers={"Authorization": f"Bearer {sender.access_token}"},
    )

    # Assert
    assert resp.status_code == 200
    body = GetMessagesResponse.model_validate(resp.json())
    assert body.messages == []
