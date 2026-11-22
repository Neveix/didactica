from uuid import uuid4

from httpx import AsyncClient
from sqlalchemy import select

from didactica.auth.deps import DbSession
from didactica.chat.errors import ErrorCode
from didactica.chat.schemas import (
    GetMessagesParams,
    GetMessagesResponse,
    Message,
    SendMessageRequest,
    SendMessageResponse,
)
from didactica.models import MessageDB
from tests.conftest import get_error_code
from tests.integration.common import (
    URL_GET_MESSAGES,
    URL_SEND_MESSAGE,
    register_user,
    send_message,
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


async def test_get_returns_200_without_messages(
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
        params=params.model_dump(exclude_none=True),
        headers={"Authorization": f"Bearer {sender.access_token}"},
    )

    # Assert
    assert resp.status_code == 200, (resp.content, params.model_dump())
    body = GetMessagesResponse.model_validate(resp.json())
    assert body.messages == []


async def test_get_returns_401_with_no_headers(
    async_client: AsyncClient,
):
    # Arrange
    url = URL_GET_MESSAGES
    _ = await register_user(async_client, login="sender")
    recipient = await register_user(async_client, login="recipient")
    params = GetMessagesParams()

    # Act
    resp = await async_client.get(
        url + recipient.login,
        params=params.model_dump(),
    )

    # Assert
    assert resp.status_code == 401


async def test_get_returns_200_with_messages_desc(
    async_client: AsyncClient,
):
    # Arrange
    url = URL_GET_MESSAGES
    user1 = await register_user(async_client, login="user1")
    user2 = await register_user(async_client, login="user2")
    message_count = 5
    for i in range(message_count):
        if i % 2 == 0:
            await send_message(
                async_client,
                text=str(i),
                sender_access_token=user1.access_token,
                sender_login=user1.login,
                recipient_login=user2.login,
            )
        else:
            await send_message(
                async_client,
                text=str(i),
                sender_access_token=user2.access_token,
                sender_login=user2.login,
                recipient_login=user1.login,
            )

    params = GetMessagesParams()

    # Act
    resp = await async_client.get(
        url + user2.login,
        params=params.model_dump(exclude_none=True),
        headers={"Authorization": f"Bearer {user1.access_token}"},
    )

    # Assert
    assert resp.status_code == 200, resp.content
    body = GetMessagesResponse.model_validate(resp.json())
    assert len(body.messages) == message_count

    for i, msg in enumerate(body.messages):
        expected_text = str(message_count - i - 1)
        assert msg.text == expected_text
        expected_sender = user1 if int(expected_text) % 2 == 0 else user2
        expected_recipient = user2 if int(expected_text) % 2 == 0 else user1
        assert msg.sender_login == expected_sender.login
        assert msg.recipient_login == expected_recipient.login


async def test_get_returns_200_with_before_id(
    async_client: AsyncClient,
):
    # Arrange
    url = URL_GET_MESSAGES
    sender = await register_user(async_client, login="sender")
    recipient = await register_user(async_client, login="recipient")
    message_count = 5
    last_msg: Message | None = None
    for i in range(message_count):
        last_msg = await send_message(
            async_client,
            sender_access_token=sender.access_token,
            sender_login=sender.login,
            recipient_login=recipient.login,
        )
    assert last_msg
    params = GetMessagesParams(before_id=last_msg.id)

    # Act
    resp = await async_client.get(
        url + recipient.login,
        params=params.model_dump(),
        headers={"Authorization": f"Bearer {sender.access_token}"},
    )

    # Assert
    assert resp.status_code == 200
    body = GetMessagesResponse.model_validate(resp.json())
    assert len(body.messages) == message_count - 1


async def test_get_returns_200_with_before_id_only(
    async_client: AsyncClient,
):
    # Arrange
    url = URL_GET_MESSAGES
    sender = await register_user(async_client, login="sender")
    recipient = await register_user(async_client, login="recipient")
    message_count = 5
    before_msg: Message | None = None
    for i in range(message_count):
        cur_msg = await send_message(
            async_client,
            sender_access_token=sender.access_token,
            sender_login=sender.login,
            recipient_login=recipient.login,
        )
        if i == 2:
            before_msg = cur_msg
    assert before_msg
    params = GetMessagesParams(before_id=before_msg.id)

    # Act
    resp = await async_client.get(
        url + recipient.login,
        params=params.model_dump(),
        headers={"Authorization": f"Bearer {sender.access_token}"},
    )

    # Assert
    assert resp.status_code == 200
    body = GetMessagesResponse.model_validate(resp.json())
    assert len(body.messages) == 2


async def test_get_does_not_show_other_users_messages(async_client):
    # Arrange
    user1 = await register_user(async_client, login="user1")
    user2 = await register_user(async_client, login="user2")
    user3 = await register_user(async_client, login="user3")
    await send_message(
        async_client,
        text="secret",
        sender_access_token=user1.access_token,
        sender_login=user1.login,
        recipient_login=user2.login,
    )
    # Act
    resp = await async_client.get(
        URL_GET_MESSAGES + user1.login,
        headers={"Authorization": f"Bearer {user3.access_token}"},
    )
    # Assert
    assert resp.status_code == 200
    assert resp.json()["messages"] == []


async def test_get_returns_400_with_invalid_before_id(async_client):
    sender = await register_user(async_client, login="sender")
    recipient = await register_user(async_client, login="recipient")
    params = GetMessagesParams(before_id=uuid4())
    resp = await async_client.get(
        URL_GET_MESSAGES + recipient.login,
        params=params.model_dump(),
        headers={"Authorization": f"Bearer {sender.access_token}"},
    )
    assert resp.status_code == 400
    assert get_error_code(resp) == ErrorCode.INVALID_BEFORE_ID
