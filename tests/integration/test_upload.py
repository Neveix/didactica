from httpx import AsyncClient

from tests.integration.common import register_user


async def test_upload_returns_201_with_valid_file(
    ac: AsyncClient,
    s3_mock,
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
