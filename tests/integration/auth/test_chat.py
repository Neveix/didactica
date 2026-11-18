from typing import Any

from httpx import AsyncClient

from tests.integration.auth.common import URL_SEND_MESSAGE, register_user


async def test_send_returns_201_with_valid_data(
    async_client: AsyncClient,
):
    # Arrange
    url = URL_SEND_MESSAGE
    payload = {"text": "text123"}
    register_resp = await register_user(
        async_client,
    )

    # Act
    resp = await async_client.post(url, json=payload)

    # Assert
    assert resp.status_code == 201
    body: dict[str, Any] = resp.json()
    assert "id" in body
