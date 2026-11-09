from typing import Any

import pytest
from httpx import AsyncClient

SIGNUP_STUDENT = "/api/signup/student"


async def test_signup_student_returns_201_with_valid_data(
    async_client: AsyncClient,
):
    # Arrange
    url = SIGNUP_STUDENT
    payload = {"login": "user123", "password": "password123"}

    # Act
    resp = await async_client.post(url, json=payload)

    # Assert
    assert resp.status_code == 201
    body: dict[str, Any] = resp.json()
    assert "id" in body
    assert body["login"] == "user123"
    assert "password" not in body


async def test_signup_student_returns_409_with_existing_login(
    async_client: AsyncClient,
):
    # Arrange
    url = SIGNUP_STUDENT
    payload = {"login": "user123", "password": "password123"}

    # Act
    resp1 = await async_client.post(url, json=payload)
    resp2 = await async_client.post(url, json=payload)

    # Assert
    assert resp1.status_code == 201
    assert resp2.status_code == 409
