from datetime import UTC, datetime
from uuid import uuid4

from httpx import AsyncClient
from sqlalchemy import select

from didactica.auth.deps import DbSession
from didactica.chat.errors import ErrorCode
from didactica.chat.schemas import (
    DeleteMessageResponse,
    GetMessagesParams,
    GetMessagesResponse,
    Message,
    SendMessageRequest,
    SendMessageResponse,
)
from didactica.models import MessageDB
from tests.conftest import get_error_code
from tests.integration.common import (
    URL_DELETE_MESSAGE,
    URL_GET_MESSAGES,
    URL_SEND_MESSAGE,
    delete_message_by_regresp,
    get_messages_by_regresp,
    register_user,
    send_message,
    send_message_by_regresp,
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
    for _ in range(message_count):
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
        cur_msg = await send_message_by_regresp(
            async_client,
            sender,
            recipient,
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


async def test_get_does_not_show_other_users_messages(
    async_client: AsyncClient,
):
    # Arrange
    user1 = await register_user(async_client, login="user1")
    user2 = await register_user(async_client, login="user2")
    user3 = await register_user(async_client, login="user3")
    await send_message_by_regresp(
        async_client,
        user1,
        user2,
        text="secret",
    )
    # Act
    resp = await async_client.get(
        URL_GET_MESSAGES + user1.login,
        headers={"Authorization": f"Bearer {user3.access_token}"},
    )
    # Assert
    assert resp.status_code == 200
    assert resp.json()["messages"] == []


async def test_get_returns_400_with_invalid_before_id(
    async_client: AsyncClient,
):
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


async def test_get_returns_200_with_non_deleted_messages_only(
    async_client: AsyncClient,
):
    # Arrange
    url = URL_GET_MESSAGES
    user1 = await register_user(async_client, login="user1")
    user2 = await register_user(async_client, login="user2")
    message_count = 3
    messages: list[Message] = []
    for i in range(message_count):
        if i % 2 == 0:
            msg = await send_message(
                async_client,
                text=str(i),
                sender_access_token=user1.access_token,
                sender_login=user1.login,
                recipient_login=user2.login,
            )
            messages.append(msg)
        else:
            msg = await send_message(
                async_client,
                text=str(i),
                sender_access_token=user2.access_token,
                sender_login=user2.login,
                recipient_login=user1.login,
            )
            messages.append(msg)
    await delete_message_by_regresp(async_client, user1, messages[0].id)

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
    assert len(body.messages) == message_count - 1


async def test_deleted_message_not_visible_for_both_ends(
    async_client: AsyncClient,
):
    # Arrange
    user1 = await register_user(async_client, login="user1")
    user2 = await register_user(async_client, login="user2")
    msg12 = await send_message_by_regresp(async_client, user1, user2)
    msg21 = await send_message_by_regresp(async_client, user2, user1)
    await delete_message_by_regresp(async_client, user1, msg12.id)

    # Act
    get1 = await get_messages_by_regresp(async_client, user1, user2)
    get2 = await get_messages_by_regresp(async_client, user1, user2)

    # Assert
    responses = [get1, get2]
    for resp in responses:
        assert len(resp.messages) == 1
        assert resp.messages[0].text == msg21.text


async def test_delete_returns_200_with_valid_data(
    async_client: AsyncClient,
):
    # Arrange
    sender = await register_user(async_client, login="sender")
    recipient = await register_user(async_client, login="recipient")
    msg = await send_message_by_regresp(async_client, sender, recipient)
    # Act
    resp = await async_client.delete(
        URL_DELETE_MESSAGE + str(msg.id),
        headers={"Authorization": f"Bearer {sender.access_token}"},
    )

    # Assert
    assert resp.status_code == 200
    body = DeleteMessageResponse.model_validate(resp.json())
    assert body.deleted_at is not None
    assert abs((datetime.now(UTC) - body.deleted_at).total_seconds()) < 2


async def test_delete_returns_404_with_unknown_message(
    async_client: AsyncClient,
):
    # Arrange
    sender = await register_user(async_client, login="sender")
    recipient = await register_user(async_client, login="recipient")
    await send_message_by_regresp(async_client, sender, recipient)
    # Act
    resp = await async_client.delete(
        URL_DELETE_MESSAGE + str(uuid4()),
        headers={"Authorization": f"Bearer {sender.access_token}"},
    )

    # Assert
    assert resp.status_code == 404


async def test_delete_returns_404_with_message_from_different_chat(
    async_client: AsyncClient,
):
    # Arrange
    user1 = await register_user(async_client, login="user1")
    user2 = await register_user(async_client, login="user2")
    user3 = await register_user(async_client, login="user3")
    msg = await send_message_by_regresp(async_client, user1, user2)
    # Act
    resp = await async_client.delete(
        URL_DELETE_MESSAGE + str(msg.id),
        headers={"Authorization": f"Bearer {user3.access_token}"},
    )

    # Assert
    assert resp.status_code == 404


async def test_delete_returns_404_with_already_deleted_message(
    async_client: AsyncClient,
):
    # Arrange
    sender = await register_user(async_client, login="sender")
    recipient = await register_user(async_client, login="recipient")
    msg = await send_message_by_regresp(async_client, sender, recipient)
    headers = {"Authorization": f"Bearer {sender.access_token}"}
    # Act
    resp1 = await async_client.delete(
        URL_DELETE_MESSAGE + str(msg.id), headers=headers
    )
    resp2 = await async_client.delete(
        URL_DELETE_MESSAGE + str(msg.id), headers=headers
    )

    # Assert
    assert resp1.status_code == 200
    assert resp2.status_code == 404


async def test_delete_returns_401_without_token(
    async_client: AsyncClient,
):
    # Arrange
    sender = await register_user(async_client, login="sender")
    recipient = await register_user(async_client, login="recipient")
    msg = await send_message_by_regresp(async_client, sender, recipient)
    # Act
    resp = await async_client.delete(URL_DELETE_MESSAGE + str(msg.id))

    # Assert
    assert resp.status_code == 401


async def test_delete_returns_404_for_message_of_interlocutor(
    async_client: AsyncClient,
):
    # Arrange
    sender = await register_user(async_client, login="sender")
    recipient = await register_user(async_client, login="recipient")
    msg = await send_message_by_regresp(async_client, sender, recipient)
    # Act
    resp = await async_client.delete(
        URL_DELETE_MESSAGE + str(msg.id),
        headers={"Authorization": f"Bearer {recipient.access_token}"},
    )

    # Assert
    assert resp.status_code == 404


async def test_delete_preserves_other_dialog_messages(
    async_client: AsyncClient,
):
    # Arrange
    user1 = await register_user(async_client, login="user1")
    user2 = await register_user(async_client, login="user2")
    user3 = await register_user(async_client, login="user3")

    msg12 = await send_message_by_regresp(
        async_client, user1, user2, text="12"
    )
    msg13 = await send_message_by_regresp(
        async_client, user1, user3, text="13"
    )
    await delete_message_by_regresp(async_client, user1, msg13.id)

    # Act
    resp = await get_messages_by_regresp(
        async_client, sender=user1, recipient=user2
    )

    # Assert
    assert len(resp.messages) == 1
    resp_msg = resp.messages[0]
    assert resp_msg.text == msg12.text
