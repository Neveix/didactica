from httpx import AsyncClient

from didactica.auth.deps import SettingsDep
from didactica.chat.schemas import SendMessageForm, SendMessageResponse
from didactica.chat.storage import S3Wrapper
from tests.integration.common import URL_SEND_MESSAGE, register_user


async def test_upload_returns_201_with_valid_file(
    ac: AsyncClient,
    s3_mock: S3Wrapper,
):
    user = await register_user(ac, login="uploader")
    files = {"file": ("test.txt", b"hello", "text/plain")}
    resp = await ac.post(
        "/api/upload",
        files=files,
        headers={"Authorization": f"Bearer {user.access_token}"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert "key" in body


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
