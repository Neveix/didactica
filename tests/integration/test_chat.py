from datetime import UTC, datetime
from unittest.mock import Mock
from uuid import uuid4

from boto3.exceptions import S3UploadFailedError
from httpx import AsyncClient
from pytest import MonkeyPatch
from sqlalchemy import select

from didactica.auth.deps import DbSession, SettingsDep
from didactica.chat import storage
from didactica.chat.errors import ErrorCode
from didactica.chat.schemas import (
    DeleteMessageResponse,
    GetMessagesParams,
    GetMessagesResponse,
    Message,
    SendMessageForm,
    SendMessageResponse,
)
from didactica.chat.storage import S3Wrapper
from didactica.config import SettingsModel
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
    ac: AsyncClient,
):
    # Arrange
    url = URL_SEND_MESSAGE
    payload = {"text": "some text"}

    # Act
    resp = await ac.post(
        url,
        data=payload,
    )

    # Assert
    assert resp.status_code == 401


async def test_send_returns_201_with_valid_data(
    ac: AsyncClient,
):
    # Arrange
    url = URL_SEND_MESSAGE
    recipient_login = "recipient_login"
    sender = await register_user(
        ac,
    )
    recipient = await register_user(
        ac,
        login=recipient_login,
    )
    payload = SendMessageForm(
        text="some text",
        recipient_login=recipient_login,
    )

    # Act
    resp = await ac.post(
        url,
        data=payload.model_dump(),
        headers={"Authorization": f"Bearer {sender.access_token}"},
    )

    # Assert
    assert resp.status_code == 201, resp.content
    message = SendMessageResponse.model_validate(resp.json()).message
    assert message.sender_login == sender.login
    assert message.recipient_login == recipient.login


async def test_send_persists_message_in_db(
    ac: AsyncClient,
    db_session: DbSession,
):
    # Arrange
    url = URL_SEND_MESSAGE
    recipient_login = "recipient_login"
    register_sender_resp = await register_user(
        ac,
    )
    register_recipient_resp = await register_user(
        ac,
        login=recipient_login,
    )
    payload = SendMessageForm(
        text="some text",
        recipient_login=recipient_login,
    )

    # Act
    resp = await ac.post(
        url,
        data=payload.model_dump(),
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
    ac: AsyncClient,
):
    # Arrange
    url = URL_SEND_MESSAGE
    recipient_login = "recipient_login"
    register_sender_resp = await register_user(
        ac,
    )
    payload = SendMessageForm(
        text="some text",
        recipient_login=recipient_login,
    )

    # Act
    resp = await ac.post(
        url,
        data=payload.model_dump(),
        headers={
            "Authorization": f"Bearer {register_sender_resp.access_token}"
        },
    )

    # Assert
    assert resp.status_code == 404


async def test_send_returns_422_with_sender_login_in_body(
    ac: AsyncClient,
):
    # Arrange
    url = URL_SEND_MESSAGE
    recipient_login = "recipient_login"
    fake_login = "fake_login"
    register_sender_resp = await register_user(ac)
    await register_user(ac, login=recipient_login)
    payload = SendMessageForm(
        text="some text",
        recipient_login=recipient_login,
    ).model_dump()
    payload["sender_login"] = fake_login

    # Act
    resp = await ac.post(
        url,
        data=payload,
        headers={
            "Authorization": f"Bearer {register_sender_resp.access_token}"
        },
    )

    # Assert
    assert resp.status_code == 422


async def test_get_returns_200_without_messages(
    ac: AsyncClient,
):
    # Arrange
    url = URL_GET_MESSAGES
    sender = await register_user(ac, login="sender")
    recipient = await register_user(ac, login="recipient")
    params = GetMessagesParams()

    # Act
    resp = await ac.get(
        url + recipient.login,
        params=params.model_dump(exclude_none=True),
        headers={"Authorization": f"Bearer {sender.access_token}"},
    )

    # Assert
    assert resp.status_code == 200, (resp.content, params.model_dump())
    body = GetMessagesResponse.model_validate(resp.json())
    assert body.messages == []


async def test_get_returns_401_with_no_headers(
    ac: AsyncClient,
):
    # Arrange
    url = URL_GET_MESSAGES
    _ = await register_user(ac, login="sender")
    recipient = await register_user(ac, login="recipient")
    params = GetMessagesParams()

    # Act
    resp = await ac.get(
        url + recipient.login,
        params=params.model_dump(),
    )

    # Assert
    assert resp.status_code == 401


async def test_get_returns_200_with_messages_desc(
    ac: AsyncClient,
):
    # Arrange
    url = URL_GET_MESSAGES
    user1 = await register_user(ac, login="user1")
    user2 = await register_user(ac, login="user2")
    message_count = 5
    for i in range(message_count):
        if i % 2 == 0:
            await send_message(
                ac,
                text=str(i),
                sender_access_token=user1.access_token,
                sender_login=user1.login,
                recipient_login=user2.login,
            )
        else:
            await send_message(
                ac,
                text=str(i),
                sender_access_token=user2.access_token,
                sender_login=user2.login,
                recipient_login=user1.login,
            )

    params = GetMessagesParams()

    # Act
    resp = await ac.get(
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
    ac: AsyncClient,
):
    # Arrange
    url = URL_GET_MESSAGES
    sender = await register_user(ac, login="sender")
    recipient = await register_user(ac, login="recipient")
    message_count = 5
    last_msg: Message | None = None
    for _ in range(message_count):
        last_msg = await send_message(
            ac,
            sender_access_token=sender.access_token,
            sender_login=sender.login,
            recipient_login=recipient.login,
        )
    assert last_msg
    params = GetMessagesParams(before_id=last_msg.id)

    # Act
    resp = await ac.get(
        url + recipient.login,
        params=params.model_dump(),
        headers={"Authorization": f"Bearer {sender.access_token}"},
    )

    # Assert
    assert resp.status_code == 200
    body = GetMessagesResponse.model_validate(resp.json())
    assert len(body.messages) == message_count - 1


async def test_get_returns_200_with_before_id_only(
    ac: AsyncClient,
):
    # Arrange
    url = URL_GET_MESSAGES
    sender = await register_user(ac, login="sender")
    recipient = await register_user(ac, login="recipient")
    message_count = 5
    before_msg: Message | None = None
    for i in range(message_count):
        cur_msg = await send_message_by_regresp(
            ac,
            sender,
            recipient,
        )
        if i == 2:
            before_msg = cur_msg
    assert before_msg
    params = GetMessagesParams(before_id=before_msg.id)

    # Act
    resp = await ac.get(
        url + recipient.login,
        params=params.model_dump(),
        headers={"Authorization": f"Bearer {sender.access_token}"},
    )

    # Assert
    assert resp.status_code == 200
    body = GetMessagesResponse.model_validate(resp.json())
    assert len(body.messages) == 2


async def test_get_does_not_show_other_users_messages(
    ac: AsyncClient,
):
    # Arrange
    user1 = await register_user(ac, login="user1")
    user2 = await register_user(ac, login="user2")
    user3 = await register_user(ac, login="user3")
    await send_message_by_regresp(
        ac,
        user1,
        user2,
        text="secret",
    )
    # Act
    resp = await ac.get(
        URL_GET_MESSAGES + user1.login,
        headers={"Authorization": f"Bearer {user3.access_token}"},
    )
    # Assert
    assert resp.status_code == 200
    assert resp.json()["messages"] == []


async def test_get_returns_400_with_invalid_before_id(
    ac: AsyncClient,
):
    sender = await register_user(ac, login="sender")
    recipient = await register_user(ac, login="recipient")
    params = GetMessagesParams(before_id=uuid4())
    resp = await ac.get(
        URL_GET_MESSAGES + recipient.login,
        params=params.model_dump(),
        headers={"Authorization": f"Bearer {sender.access_token}"},
    )
    assert resp.status_code == 400
    assert get_error_code(resp) == ErrorCode.INVALID_BEFORE_ID


async def test_get_returns_200_with_non_deleted_messages_only(
    ac: AsyncClient,
):
    # Arrange
    url = URL_GET_MESSAGES
    user1 = await register_user(ac, login="user1")
    user2 = await register_user(ac, login="user2")
    message_count = 3
    messages: list[Message] = []
    for i in range(message_count):
        if i % 2 == 0:
            msg = await send_message(
                ac,
                text=str(i),
                sender_access_token=user1.access_token,
                sender_login=user1.login,
                recipient_login=user2.login,
            )
            messages.append(msg)
        else:
            msg = await send_message(
                ac,
                text=str(i),
                sender_access_token=user2.access_token,
                sender_login=user2.login,
                recipient_login=user1.login,
            )
            messages.append(msg)
    await delete_message_by_regresp(ac, user1, messages[0].id)

    params = GetMessagesParams()

    # Act
    resp = await ac.get(
        url + user2.login,
        params=params.model_dump(exclude_none=True),
        headers={"Authorization": f"Bearer {user1.access_token}"},
    )

    # Assert
    assert resp.status_code == 200, resp.content
    body = GetMessagesResponse.model_validate(resp.json())
    assert len(body.messages) == message_count - 1


async def test_deleted_message_not_visible_for_both_ends(
    ac: AsyncClient,
):
    # Arrange
    user1 = await register_user(ac, login="user1")
    user2 = await register_user(ac, login="user2")
    msg12 = await send_message_by_regresp(ac, user1, user2)
    msg21 = await send_message_by_regresp(ac, user2, user1)
    await delete_message_by_regresp(ac, user1, msg12.id)

    # Act
    get1 = await get_messages_by_regresp(ac, user1, user2)
    get2 = await get_messages_by_regresp(ac, user1, user2)

    # Assert
    responses = [get1, get2]
    for resp in responses:
        assert len(resp.messages) == 1
        assert resp.messages[0].text == msg21.text


async def test_delete_returns_200_with_valid_data(
    ac: AsyncClient,
):
    # Arrange
    sender = await register_user(ac, login="sender")
    recipient = await register_user(ac, login="recipient")
    msg = await send_message_by_regresp(ac, sender, recipient)
    # Act
    resp = await ac.delete(
        URL_DELETE_MESSAGE + str(msg.id),
        headers={"Authorization": f"Bearer {sender.access_token}"},
    )

    # Assert
    assert resp.status_code == 200
    body = DeleteMessageResponse.model_validate(resp.json())
    assert body.deleted_at is not None
    assert abs((datetime.now(UTC) - body.deleted_at).total_seconds()) < 2


async def test_delete_returns_404_with_unknown_message(
    ac: AsyncClient,
):
    # Arrange
    sender = await register_user(ac, login="sender")
    recipient = await register_user(ac, login="recipient")
    await send_message_by_regresp(ac, sender, recipient)
    # Act
    resp = await ac.delete(
        URL_DELETE_MESSAGE + str(uuid4()),
        headers={"Authorization": f"Bearer {sender.access_token}"},
    )

    # Assert
    assert resp.status_code == 404


async def test_delete_returns_404_with_message_from_different_chat(
    ac: AsyncClient,
):
    # Arrange
    user1 = await register_user(ac, login="user1")
    user2 = await register_user(ac, login="user2")
    user3 = await register_user(ac, login="user3")
    msg = await send_message_by_regresp(ac, user1, user2)
    # Act
    resp = await ac.delete(
        URL_DELETE_MESSAGE + str(msg.id),
        headers={"Authorization": f"Bearer {user3.access_token}"},
    )

    # Assert
    assert resp.status_code == 404


async def test_delete_returns_404_with_already_deleted_message(
    ac: AsyncClient,
):
    # Arrange
    sender = await register_user(ac, login="sender")
    recipient = await register_user(ac, login="recipient")
    msg = await send_message_by_regresp(ac, sender, recipient)
    headers = {"Authorization": f"Bearer {sender.access_token}"}
    # Act
    resp1 = await ac.delete(URL_DELETE_MESSAGE + str(msg.id), headers=headers)
    resp2 = await ac.delete(URL_DELETE_MESSAGE + str(msg.id), headers=headers)

    # Assert
    assert resp1.status_code == 200
    assert resp2.status_code == 404


async def test_delete_returns_401_without_token(
    ac: AsyncClient,
):
    # Arrange
    sender = await register_user(ac, login="sender")
    recipient = await register_user(ac, login="recipient")
    msg = await send_message_by_regresp(ac, sender, recipient)
    # Act
    resp = await ac.delete(URL_DELETE_MESSAGE + str(msg.id))

    # Assert
    assert resp.status_code == 401


async def test_delete_returns_404_for_message_of_interlocutor(
    ac: AsyncClient,
):
    # Arrange
    sender = await register_user(ac, login="sender")
    recipient = await register_user(ac, login="recipient")
    msg = await send_message_by_regresp(ac, sender, recipient)
    # Act
    resp = await ac.delete(
        URL_DELETE_MESSAGE + str(msg.id),
        headers={"Authorization": f"Bearer {recipient.access_token}"},
    )

    # Assert
    assert resp.status_code == 404


async def test_delete_preserves_other_dialog_messages(
    ac: AsyncClient,
):
    # Arrange
    user1 = await register_user(ac, login="user1")
    user2 = await register_user(ac, login="user2")
    user3 = await register_user(ac, login="user3")

    msg12 = await send_message_by_regresp(ac, user1, user2, text="12")
    msg13 = await send_message_by_regresp(ac, user1, user3, text="13")
    await delete_message_by_regresp(ac, user1, msg13.id)

    # Act
    resp = await get_messages_by_regresp(ac, sender=user1, recipient=user2)

    # Assert
    assert len(resp.messages) == 1
    resp_msg = resp.messages[0]
    assert resp_msg.text == msg12.text


# ---


async def test_send_multipart_returns_201_for_valid_data(
    ac: AsyncClient,
    s3_mock: S3Wrapper,
):
    # Arrange
    url = URL_SEND_MESSAGE
    recipient_login = "recipient_login"
    sender = await register_user(
        ac,
    )
    recipient = await register_user(
        ac,
        login=recipient_login,
    )
    payload = SendMessageForm(
        text="some text",
        recipient_login=recipient_login,
    )

    # Act
    resp = await ac.post(
        url,
        data=payload.model_dump(),
        files={"files": ("photo.png", b"png-bytes", "image/png")},
        headers={"Authorization": f"Bearer {sender.access_token}"},
    )

    # Assert
    assert resp.status_code == 201, resp.content
    message = SendMessageResponse.model_validate(resp.json()).message
    assert message.sender_login == sender.login
    assert message.recipient_login == recipient.login


async def test_send_multipart_returns_file_keys_with_file(
    ac: AsyncClient,
    s3_mock: S3Wrapper,
):
    # Arrange
    url = URL_SEND_MESSAGE
    recipient_login = "recipient_login"
    sender = await register_user(
        ac,
    )
    await register_user(
        ac,
        login=recipient_login,
    )
    payload = SendMessageForm(
        text="some text",
        recipient_login=recipient_login,
    )

    # Act
    resp = await ac.post(
        url,
        data=payload.model_dump(),
        files={"files": ("photo.png", b"png-bytes", "image/png")},
        headers={"Authorization": f"Bearer {sender.access_token}"},
    )

    # Assert
    assert resp.status_code == 201, resp.content
    message = SendMessageResponse.model_validate(resp.json()).message
    assert len(message.file_keys) == 1
    assert message.file_keys[0].startswith(f"uploads/{sender.id}/")


async def test_send_multipart_returns_422_with_big_file(
    ac: AsyncClient,
    s3_mock: S3Wrapper,
):
    # Arrange
    url = URL_SEND_MESSAGE
    recipient_login = "recipient_login"
    sender = await register_user(
        ac,
    )
    await register_user(
        ac,
        login=recipient_login,
    )
    payload = SendMessageForm(
        text="some text",
        recipient_login=recipient_login,
    )

    b = bytes(30 * 1024 * 1024)

    # Act
    resp = await ac.post(
        url,
        data=payload.model_dump(),
        files={"files": ("photo.png", b, "image/png")},
        headers={"Authorization": f"Bearer {sender.access_token}"},
    )

    # Assert
    assert resp.status_code == 422, resp.content


async def test_send_multipart_not_saves_big_file(
    ac: AsyncClient,
    s3_mock: S3Wrapper,
    settings: SettingsModel,
):
    # Arrange
    url = URL_SEND_MESSAGE
    recipient_login = "recipient_login"
    sender = await register_user(
        ac,
    )
    await register_user(
        ac,
        login=recipient_login,
    )
    payload = SendMessageForm(
        text="some text",
        recipient_login=recipient_login,
    )

    b = bytes(30 * 1024 * 1024)

    # Act
    await ac.post(
        url,
        data=payload.model_dump(),
        files={"files": ("photo.png", b, "image/png")},
        headers={"Authorization": f"Bearer {sender.access_token}"},
    )

    # Assert
    list_objs_resp = s3_mock.list_objects(prefix=f"uploads/{sender.id}/")
    assert list_objs_resp == []


async def test_send_multipart_saves_file_in_s3(
    ac: AsyncClient,
    s3_mock: S3Wrapper,
    settings: SettingsModel,
):
    # Arrange
    url = URL_SEND_MESSAGE
    recipient_login = "recipient_login"
    sender = await register_user(
        ac,
    )
    await register_user(
        ac,
        login=recipient_login,
    )
    payload = SendMessageForm(
        text="some text",
        recipient_login=recipient_login,
    )

    # Act
    resp = await ac.post(
        url,
        data=payload.model_dump(),
        files={"files": ("photo.png", b"png-bytes", "image/png")},
        headers={"Authorization": f"Bearer {sender.access_token}"},
    )

    # Assert
    assert resp.status_code == 201
    list_objs_resp = s3_mock.list_objects(
        prefix=f"uploads/{sender.id}/",
    )
    assert len(list_objs_resp) == 1
    assert list_objs_resp[0].content_length == 9


async def test_send_with_file_persists_in_s3(
    ac: AsyncClient,
    s3_mock: S3Wrapper,
    settings: SettingsDep,
):
    # Arrange
    url = URL_SEND_MESSAGE
    recipient_login = "recipient_login"
    sender = await register_user(
        ac,
    )
    await register_user(
        ac,
        login=recipient_login,
    )
    payload = SendMessageForm(
        text="some text",
        recipient_login=recipient_login,
    )

    # Act
    resp = await ac.post(
        url,
        data=payload.model_dump(),
        files={"files": ("photo.png", b"png-bytes", "image/png")},
        headers={"Authorization": f"Bearer {sender.access_token}"},
    )

    # Assert
    assert resp.status_code == 201, resp.content
    message = SendMessageResponse.model_validate(resp.json()).message
    key = message.file_keys[0]
    s3_mock.head(key=key)


async def test_upload_returns_error_code_on_error_in_second_file(
    monkeypatch: MonkeyPatch,
    ac: AsyncClient,
    s3_mock: S3Wrapper,
):
    # Arrange
    monkeypatch.setattr(
        storage.S3Wrapper,
        "upload_file",
        Mock(side_effect=[None, S3UploadFailedError("x")]),
    )
    url = URL_SEND_MESSAGE
    recipient_login = "recipient_login"
    sender = await register_user(ac)
    await register_user(ac, login=recipient_login)
    payload = SendMessageForm(
        text="some text", recipient_login=recipient_login
    )

    # Act
    resp = await ac.post(
        url,
        data=payload.model_dump(),
        files=[
            ("files", ("photo1.png", b"png-bytes", "image/png")),
            ("files", ("photo2.png", b"png-bytes", "image/png")),
        ],
        headers={"Authorization": f"Bearer {sender.access_token}"},
    )

    # Assert
    assert resp.status_code == 500
    assert ErrorCode.UPLOAD_FILE_ERROR in resp.content.decode()
    list_objs_resp = s3_mock.list_objects(
        prefix=f"uploads/{sender.id}/",
    )
    assert list_objs_resp == []
    get_resp = await ac.get(
        URL_GET_MESSAGES + recipient_login,
        params=GetMessagesParams().model_dump(exclude_none=True),
        headers={"Authorization": f"Bearer {sender.access_token}"},
    )
    assert get_resp.status_code == 200
    assert GetMessagesResponse.model_validate(get_resp.json()).messages == []
