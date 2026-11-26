import asyncio
from dataclasses import dataclass
from uuid import UUID

import pytest
from httpx import AsyncClient

from didactica.auth.schemas import SigninResponse, SignupResponse
from didactica.chat.schemas import (
    DeleteMessageResponse,
    GetMessagesParams,
    GetMessagesResponse,
    Message,
    SendMessageForm,
    SendMessageResponse,
)
from didactica.models import UserRole
from tests.integration.ws_helper import ws_connection

URL_SIGNUP_TUTOR = "/api/signup/tutor"
URL_SIGNUP_STUDENT = "/api/signup/student"

URL_SIGNIN_TUTOR = "/api/signin/tutor"
URL_SIGNIN_STUDENT = "/api/signin/student"

URL_CHECK_TOKEN = "/api/me"

URL_REFRESH_TOKEN = "/api/refresh"


URL_SEND_MESSAGE = "/api/messages"
URL_GET_MESSAGES = "/api/messages/"
URL_DELETE_MESSAGE = "/api/messages/"
URL_WS_CHAT = "/api/ws"

DICT_URL_SIGNUP = {
    UserRole.STUDENT: URL_SIGNUP_STUDENT,
    UserRole.TUTOR: URL_SIGNUP_TUTOR,
}

DICT_URL_SIGNIN = {
    UserRole.STUDENT: URL_SIGNIN_STUDENT,
    UserRole.TUTOR: URL_SIGNIN_TUTOR,
}


def get_url_signup(role: UserRole) -> str:
    return DICT_URL_SIGNUP[role]


def get_url_signin(role: UserRole) -> str:
    return DICT_URL_SIGNIN[role]


@dataclass
class RegisterResponse:
    id: UUID
    login: str
    access_token: str
    refresh_token: str


async def register_user(
    ac: AsyncClient,
    *,
    role: UserRole = UserRole.STUDENT,
    login: str = "user123",
    password: str = "password123",
) -> RegisterResponse:
    url_signup: str = get_url_signup(role)
    url_signin: str = get_url_signin(role)
    signup_resp = await ac.post(
        url_signup, json={"login": login, "password": password}
    )
    assert signup_resp.status_code == 201, signup_resp.content
    signup_resp_model = SignupResponse.model_validate(signup_resp.json())

    signin_resp = await ac.post(
        url_signin, json={"login": login, "password": password}
    )
    assert signin_resp.status_code == 200, signin_resp.content
    signin_resp_model = SigninResponse.model_validate(signin_resp.json())
    return RegisterResponse(
        id=signup_resp_model.id,
        login=signup_resp_model.login,
        access_token=signin_resp_model.access_token,
        refresh_token=signin_resp_model.refresh_token,
    )


async def send_message(
    ac: AsyncClient,
    *,
    sender_access_token: str,
    text: str = "some text",
    sender_login: str = "user1",
    recipient_login: str = "user2",
) -> Message:
    # Arrange
    url = URL_SEND_MESSAGE
    payload = SendMessageForm(
        text=text,
        recipient_login=recipient_login,
    )

    # Act
    resp = await ac.post(
        url,
        data=payload.model_dump(),
        headers={"Authorization": f"Bearer {sender_access_token}"},
    )

    # Assert
    assert resp.status_code == 201, resp.content
    message = SendMessageResponse.model_validate(resp.json()).message
    assert message.sender_login == sender_login
    assert message.recipient_login == recipient_login

    return message


async def send_message_by_regresp(
    ac: AsyncClient,
    sender: RegisterResponse,
    recipient: RegisterResponse,
    *,
    text: str = "some text",
) -> Message:
    return await send_message(
        ac,
        text=text,
        sender_login=sender.login,
        recipient_login=recipient.login,
        sender_access_token=sender.access_token,
    )


async def delete_message(
    ac: AsyncClient,
    message_id: UUID,
    sender_access_token: str,
) -> DeleteMessageResponse:
    # Arrange
    url = URL_DELETE_MESSAGE
    headers = {"Authorization": f"Bearer {sender_access_token}"}

    # Act
    resp = await ac.delete(url + str(message_id), headers=headers)

    # Assert
    assert resp.status_code == 200, resp.status_code
    resp = DeleteMessageResponse.model_validate(resp.json())
    assert resp.id == message_id

    return resp


async def delete_message_by_regresp(
    ac: AsyncClient,
    sender: RegisterResponse,
    message_id: UUID,
) -> DeleteMessageResponse:
    return await delete_message(ac, message_id, sender.access_token)


async def get_messages(
    ac: AsyncClient,
    *,
    sender_access_token: str,
    recipient_login: str = "user2",
    params: GetMessagesParams | None = None,
) -> GetMessagesResponse:
    # Arrange
    url = URL_GET_MESSAGES
    if params is None:
        params = GetMessagesParams()

    # Act
    resp = await ac.get(
        url + recipient_login,
        params=params.model_dump(exclude_none=True),
        headers={"Authorization": f"Bearer {sender_access_token}"},
    )

    # Assert
    assert resp.status_code == 200, (resp.content, params.model_dump())
    body = GetMessagesResponse.model_validate(resp.json())
    return body


async def get_messages_by_regresp(
    ac: AsyncClient,
    sender: RegisterResponse,
    recipient: RegisterResponse,
    *,
    params: GetMessagesParams | None = None,
) -> GetMessagesResponse:
    return await get_messages(
        ac,
        sender_access_token=sender.access_token,
        recipient_login=recipient.login,
        params=params,
    )


class AsyncWaitGroup:
    def __init__(self, n: int = 0):
        self._counter = n
        self._event = asyncio.Event()
        if n == 0:
            self._event.set()

    def add(self, n: int = 1):
        self._counter += n

    def done(self):
        self._counter -= 1
        if self._counter == 0:
            self._event.set()

    async def wait(self):
        await self._event.wait()
