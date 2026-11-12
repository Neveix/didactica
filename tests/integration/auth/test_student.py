from typing import Any

from httpx import AsyncClient
from sqlalchemy import select

from didactica.auth.errors import ErrorCode
from didactica.auth.router import DbSession
from didactica.models import Student
from tests.conftest import get_error_code

URL_SIGNUP_STUDENT = "/api/signup/student"
URL_SIGNIN_STUDENT = "/api/signin/student"
URL_CHECK_TOKEN = "/api/me"


async def test_signup_returns_201_with_valid_data(
    async_client: AsyncClient,
):
    # Arrange
    url = URL_SIGNUP_STUDENT
    payload = {"login": "user123", "password": "password123"}

    # Act
    resp = await async_client.post(url, json=payload)

    # Assert
    assert resp.status_code == 201
    body: dict[str, Any] = resp.json()
    assert "id" in body
    assert body["login"] == "user123"
    assert "password" not in body


async def test_signup_returns_409_with_existing_login(
    async_client: AsyncClient,
):
    # Arrange
    url = URL_SIGNUP_STUDENT
    payload = {"login": "user123", "password": "password123"}

    # Act
    resp1 = await async_client.post(url, json=payload)
    resp2 = await async_client.post(url, json=payload)

    # Assert
    assert resp1.status_code == 201
    assert resp2.status_code == 409


async def test_signup_dont_save_plain_password(
    async_client: AsyncClient,
    db_session: DbSession,
):
    # Arrange
    url = URL_SIGNUP_STUDENT
    payload = {"login": "user123", "password": "password123"}

    # Act
    resp1 = await async_client.post(url, json=payload)

    # Assert
    assert resp1.status_code == 201
    password_hash = await db_session.scalar(
        select(Student.password_hash).where(Student.login == payload["login"])
    )
    assert password_hash != payload["password"]


async def test_signup_returns_422_with_short_password(
    async_client: AsyncClient,
):
    # Arrange
    url = URL_SIGNUP_STUDENT
    payload = {"login": "user123", "password": "pswrd"}

    # Act
    resp1 = await async_client.post(url, json=payload)

    # Assert
    assert resp1.status_code == 422


async def test_signin_returns_200_with_valid_data(
    async_client: AsyncClient,
):
    # Arrange
    login = "user123"
    password = "password123"
    payload = {"login": login, "password": password}
    resp1 = await async_client.post(URL_SIGNUP_STUDENT, json=payload)
    assert resp1.status_code == 201

    # Act
    resp = await async_client.post(URL_SIGNIN_STUDENT, json=payload)

    # Assert
    assert resp.status_code == 200
    body: dict[str, Any] = resp.json()
    assert "access_token" in body
    assert "password" not in body


async def test_signin_returns_401_with_invalid_password(
    async_client: AsyncClient,
):
    # Arrange
    login = "user123"
    payload1 = {"login": login, "password": "password123"}
    payload2 = {"login": login, "password": "password456"}
    resp1 = await async_client.post(URL_SIGNUP_STUDENT, json=payload1)
    assert resp1.status_code == 201

    # Act
    resp = await async_client.post(URL_SIGNIN_STUDENT, json=payload2)

    # Assert
    assert resp.status_code == 401
    assert get_error_code(resp) == ErrorCode.INVALID_CREDENTIALS


async def test_signin_returns_401_with_unknown_login(
    async_client: AsyncClient,
):
    # Arrange
    payload1 = {"login": "login123", "password": "password123"}
    payload2 = {"login": "login456", "password": "password123"}
    resp1 = await async_client.post(URL_SIGNUP_STUDENT, json=payload1)
    assert resp1.status_code == 201

    # Act
    resp = await async_client.post(URL_SIGNIN_STUDENT, json=payload2)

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


async def test_check_token_returns_200_with_valid_token(
    async_client: AsyncClient,
):
    # Arrange
    login = "user123"
    password = "password123"
    signup_resp = await async_client.post(
        URL_SIGNUP_STUDENT, json={"login": login, "password": password}
    )
    assert signup_resp.status_code == 201

    signin_resp = await async_client.post(
        URL_SIGNIN_STUDENT, json={"login": login, "password": password}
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
