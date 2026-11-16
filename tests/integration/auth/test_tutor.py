from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import jwt
from httpx import AsyncClient
from sqlalchemy import select

from didactica.auth.errors import ErrorCode
from didactica.auth.router import DbSession
from didactica.auth.schemas import TutorSignupResponse
from didactica.auth.security import JWT_ALGORITHM, create_access_token
from didactica.config import settings
from didactica.models import User
from tests.conftest import get_error_code

URL_SIGNUP = "/api/signup/tutor"
URL_SIGNIN = "/api/signin/tutor"
URL_CHECK_TOKEN = "/api/me"
URL_REFRESH_TOKEN = "/api/refresh"


async def test_signup_returns_201_with_valid_data(
    async_client: AsyncClient,
):
    # Arrange
    url = URL_SIGNUP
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
    url = URL_SIGNUP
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
    url = URL_SIGNUP
    payload = {"login": "user123", "password": "password123"}

    # Act
    resp1 = await async_client.post(url, json=payload)

    # Assert
    assert resp1.status_code == 201
    password_hash = await db_session.scalar(
        select(User.password_hash).where(User.login == payload["login"])
    )
    assert password_hash != payload["password"]


async def test_signup_returns_422_with_short_password(
    async_client: AsyncClient,
):
    # Arrange
    url = URL_SIGNUP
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
    resp1 = await async_client.post(URL_SIGNUP, json=payload)
    assert resp1.status_code == 201

    # Act
    resp = await async_client.post(URL_SIGNIN, json=payload)

    # Assert
    assert resp.status_code == 200
    body: dict[str, Any] = resp.json()
    assert "access_token" in body
    assert "refresh_token" in body
    assert "password" not in body
