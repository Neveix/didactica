from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import jwt
import pytest
from httpx import AsyncClient
from sqlalchemy import select

from didactica.auth.errors import ErrorCode
from didactica.auth.router import DbSession
from didactica.auth.schemas import SignupResponse
from didactica.auth.security import JWT_ALGORITHM, create_access_token
from didactica.config import SettingsModel
from didactica.models import User, UserRole
from tests.conftest import get_error_code

URL_SIGNUP_TUTOR = "/api/signup/tutor"
URL_SIGNUP_STUDENT = "/api/signup/student"

URL_SIGNIN_TUTOR = "/api/signin/tutor"
URL_SIGNIN_STUDENT = "/api/signin/student"

URL_CHECK_TOKEN = "/api/me"

URL_REFRESH_TOKEN = "/api/refresh"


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


DEFAULT_PARAMETERS = ("role", [(UserRole.STUDENT), (UserRole.TUTOR)])


@pytest.mark.parametrize(*DEFAULT_PARAMETERS)
async def test_signup_returns_201_with_valid_data(
    async_client: AsyncClient,
    role: UserRole,
):
    # Arrange
    url_signup: str = get_url_signup(role)
    payload = {"login": "user123", "password": "password123"}

    # Act
    resp = await async_client.post(url_signup, json=payload)

    # Assert
    assert resp.status_code == 201
    body: dict[str, Any] = resp.json()
    assert "id" in body
    assert body["login"] == "user123"
    assert "password" not in body


@pytest.mark.parametrize(*DEFAULT_PARAMETERS)
async def test_signup_returns_409_with_existing_login(
    async_client: AsyncClient,
    role: UserRole,
):
    # Arrange
    url_signup: str = get_url_signup(role)
    payload = {"login": "user123", "password": "password123"}

    # Act
    resp1 = await async_client.post(url_signup, json=payload)
    resp2 = await async_client.post(url_signup, json=payload)

    # Assert
    assert resp1.status_code == 201
    assert resp2.status_code == 409


@pytest.mark.parametrize(*DEFAULT_PARAMETERS)
async def test_signup_dont_save_plain_password(
    async_client: AsyncClient,
    db_session: DbSession,
    role: UserRole,
):
    # Arrange
    url_signup: str = get_url_signup(role)
    payload = {"login": "user123", "password": "password123"}

    # Act
    resp1 = await async_client.post(url_signup, json=payload)

    # Assert
    assert resp1.status_code == 201
    password_hash = await db_session.scalar(
        select(User.password_hash).where(User.login == payload["login"])
    )
    assert password_hash != payload["password"]


@pytest.mark.parametrize(*DEFAULT_PARAMETERS)
async def test_signup_returns_422_with_short_password(
    async_client: AsyncClient,
    role: UserRole,
):
    # Arrange
    url_signup: str = get_url_signup(role)
    payload = {"login": "user123", "password": "pswrd"}

    # Act
    resp1 = await async_client.post(url_signup, json=payload)

    # Assert
    assert resp1.status_code == 422


@pytest.mark.parametrize(*DEFAULT_PARAMETERS)
async def test_signin_returns_200_with_valid_data(
    async_client: AsyncClient,
    role: UserRole,
):
    # Arrange
    url_signup: str = get_url_signup(role)
    url_signin: str = get_url_signin(role)
    login = "user123"
    password = "password123"
    payload = {"login": login, "password": password}
    resp1 = await async_client.post(url_signup, json=payload)
    assert resp1.status_code == 201

    # Act
    resp = await async_client.post(url_signin, json=payload)

    # Assert
    assert resp.status_code == 200
    body: dict[str, Any] = resp.json()
    assert "access_token" in body
    assert "refresh_token" in body
    assert "password" not in body


@pytest.mark.parametrize(*DEFAULT_PARAMETERS)
async def test_signin_returns_401_with_invalid_password(
    async_client: AsyncClient,
    role: UserRole,
):
    # Arrange
    url_signup: str = get_url_signup(role)
    url_signin: str = get_url_signin(role)
    login = "user123"
    payload1 = {"login": login, "password": "password123"}
    payload2 = {"login": login, "password": "password456"}
    resp1 = await async_client.post(url_signup, json=payload1)
    assert resp1.status_code == 201

    # Act
    resp = await async_client.post(url_signin, json=payload2)

    # Assert
    assert resp.status_code == 401
    assert get_error_code(resp) == ErrorCode.INVALID_CREDENTIALS


@pytest.mark.parametrize(*DEFAULT_PARAMETERS)
async def test_signin_returns_401_with_unknown_login(
    async_client: AsyncClient,
    role: UserRole,
):
    # Arrange
    url_signup: str = get_url_signup(role)
    url_signin: str = get_url_signin(role)
    payload1 = {"login": "login123", "password": "password123"}
    payload2 = {"login": "login456", "password": "password123"}
    resp1 = await async_client.post(url_signup, json=payload1)
    assert resp1.status_code == 201

    # Act
    resp = await async_client.post(url_signin, json=payload2)

    # Assert
    assert resp.status_code == 401
    assert get_error_code(resp) == ErrorCode.INVALID_CREDENTIALS


async def test_check_token_returns_401_without_headers(
    async_client: AsyncClient,
):
    # Arrange

    # Act
    resp = await async_client.get(URL_CHECK_TOKEN)

    # Assert
    assert resp.status_code == 401
    assert get_error_code(resp) == ErrorCode.INVALID_TOKEN


@pytest.mark.parametrize(*DEFAULT_PARAMETERS)
async def test_check_token_returns_200_with_valid_token(
    async_client: AsyncClient,
    role: UserRole,
):
    # Arrange
    url_signup: str = get_url_signup(role)
    url_signin: str = get_url_signin(role)
    login = "user123"
    password = "password123"
    signup_resp = await async_client.post(
        url_signup, json={"login": login, "password": password}
    )
    assert signup_resp.status_code == 201

    signin_resp = await async_client.post(
        url_signin, json={"login": login, "password": password}
    )
    assert signin_resp.status_code == 200
    token = signin_resp.json()["access_token"]

    # Act
    resp = await async_client.get(
        URL_CHECK_TOKEN, headers={"Authorization": f"Bearer {token}"}
    )

    # Assert
    assert resp.status_code == 200
    body = resp.json()
    assert body["login"] == login
    assert "id" in body


@pytest.mark.parametrize(*DEFAULT_PARAMETERS)
async def test_check_token_returns_401_with_expired_token(
    async_client: AsyncClient,
    settings: SettingsModel,
    role: UserRole,
):
    # Arrange
    url_signup: str = get_url_signup(role)
    url_signin: str = get_url_signin(role)
    login = "user123"
    password = "password123"
    signup_resp = await async_client.post(
        url_signup, json={"login": login, "password": password}
    )
    assert signup_resp.status_code == 201
    signup_resp_model = SignupResponse.model_validate(signup_resp.json())

    signin_resp = await async_client.post(
        url_signin, json={"login": login, "password": password}
    )
    assert signin_resp.status_code == 200
    token = create_access_token(
        settings=settings,
        id=signup_resp_model.id,
        login=signup_resp_model.login,
        role=UserRole.STUDENT,
        exp=datetime.now(UTC) - timedelta(hours=1),
    )
    # Act
    resp = await async_client.get(
        URL_CHECK_TOKEN, headers={"Authorization": f"Bearer {token}"}
    )

    # Assert
    assert resp.status_code == 401
    assert get_error_code(resp) == ErrorCode.INVALID_TOKEN


@pytest.mark.parametrize(*DEFAULT_PARAMETERS)
async def test_check_token_returns_401_with_malformed_token(
    async_client: AsyncClient,
    settings: SettingsModel,
    role: UserRole,
):
    # Arrange
    url_signup: str = get_url_signup(role)
    url_signin: str = get_url_signin(role)
    login = "user123"
    password = "password123"
    signup_resp = await async_client.post(
        url_signup, json={"login": login, "password": password}
    )
    assert signup_resp.status_code == 201
    signup_resp_model = SignupResponse.model_validate(signup_resp.json())

    signin_resp = await async_client.post(
        url_signin, json={"login": login, "password": password}
    )
    assert signin_resp.status_code == 200
    token = create_access_token(
        settings=settings,
        id=signup_resp_model.id,
        login=signup_resp_model.login,
        role=role,
    )
    token_charlist = list(token)
    token_charlist[-2] = chr(ord(token_charlist[-2]) + 1)
    token = "".join(token_charlist)

    # Act
    resp = await async_client.get(
        URL_CHECK_TOKEN, headers={"Authorization": f"Bearer {token}"}
    )

    # Assert
    assert resp.status_code == 401
    assert get_error_code(resp) == ErrorCode.INVALID_TOKEN


@pytest.mark.parametrize(*DEFAULT_PARAMETERS)
async def test_check_token_returns_401_with_unknown_id(
    async_client: AsyncClient,
    settings: SettingsModel,
    role: UserRole,
):
    # Arrange
    token = create_access_token(
        settings=settings,
        id=uuid4(),
        login="user123",
        role=role,
    )
    # Act
    resp = await async_client.get(
        URL_CHECK_TOKEN, headers={"Authorization": f"Bearer {token}"}
    )

    # Assert
    assert resp.status_code == 401
    assert get_error_code(resp) == ErrorCode.INVALID_TOKEN


@pytest.mark.parametrize(*DEFAULT_PARAMETERS)
async def test_refresh_returns_200_with_valid_token(
    async_client: AsyncClient,
    role: UserRole,
):
    # Arrange
    url_signup: str = get_url_signup(role)
    url_signin: str = get_url_signin(role)
    login = "user123"
    password = "password123"
    payload = {"login": login, "password": password}
    await async_client.post(url_signup, json=payload)
    signin_resp = await async_client.post(url_signin, json=payload)
    assert signin_resp.status_code == 200
    refresh_token = signin_resp.json()["refresh_token"]

    # Act
    resp = await async_client.post(
        URL_REFRESH_TOKEN, json={"refresh_token": refresh_token}
    )

    # Assert
    assert resp.status_code == 200
    body = resp.json()
    assert "access_token" in body
    assert "refresh_token" in body
    assert body["refresh_token"] != refresh_token  # tests rotation


@pytest.mark.parametrize(*DEFAULT_PARAMETERS)
async def test_refresh_returns_401_with_reused_token(
    async_client: AsyncClient,
    role: UserRole,
):
    # Arrange
    url_signup: str = get_url_signup(role)
    url_signin: str = get_url_signin(role)
    login = "user123"
    password = "password123"
    payload = {"login": login, "password": password}
    await async_client.post(url_signup, json=payload)
    signin_resp = await async_client.post(url_signin, json=payload)
    refresh1 = signin_resp.json()["refresh_token"]

    # Act 1
    resp1 = await async_client.post(
        URL_REFRESH_TOKEN, json={"refresh_token": refresh1}
    )
    assert resp1.status_code == 200
    refresh2 = resp1.json()["refresh_token"]
    assert refresh2 != refresh1

    # Act 2: reuse detection
    resp2 = await async_client.post(
        URL_REFRESH_TOKEN, json={"refresh_token": refresh1}
    )
    assert resp2.status_code == 401
    assert get_error_code(resp2) == ErrorCode.INVALID_TOKEN

    # Act 3
    resp3 = await async_client.post(
        URL_REFRESH_TOKEN, json={"refresh_token": refresh2}
    )
    assert resp3.status_code == 401
    assert get_error_code(resp3) == ErrorCode.INVALID_TOKEN


@pytest.mark.parametrize(*DEFAULT_PARAMETERS)
async def test_refresh_returns_401_with_wrong_scope(
    async_client: AsyncClient,
    settings: SettingsModel,
    role: UserRole,
):
    # Arrange
    url_signup: str = get_url_signup(role)
    url_signin: str = get_url_signin(role)
    login = "user123"
    password = "password123"
    await async_client.post(
        url_signup, json={"login": login, "password": password}
    )
    signin_resp = await async_client.post(
        url_signin, json={"login": login, "password": password}
    )
    refresh1 = signin_resp.json()["refresh_token"]
    payload = jwt.decode(
        refresh1, settings.jwt_secret_key, algorithms=[JWT_ALGORITHM]
    )
    payload["scope"] = "access"
    tampered = jwt.encode(
        payload, settings.jwt_secret_key, algorithm=JWT_ALGORITHM
    )

    # Act
    resp = await async_client.post(
        URL_REFRESH_TOKEN, json={"refresh_token": tampered}
    )

    # Assert
    assert resp.status_code == 401
    assert get_error_code(resp) == ErrorCode.INVALID_TOKEN


async def test_signin_student_returns_401_with_tutor_credentials(async_client):
    await async_client.post(
        URL_SIGNUP_TUTOR,
        json={"login": "user123", "password": "password123"},
    )
    resp = await async_client.post(
        URL_SIGNIN_STUDENT,
        json={"login": "user123", "password": "password123"},
    )
    assert resp.status_code == 401


async def test_signin_tutor_returns_401_with_student_credentials(async_client):
    await async_client.post(
        URL_SIGNUP_STUDENT,
        json={"login": "user123", "password": "password123"},
    )
    resp = await async_client.post(
        URL_SIGNIN_TUTOR, json={"login": "user123", "password": "password123"}
    )
    assert resp.status_code == 401
