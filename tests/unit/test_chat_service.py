import io
import uuid
from unittest.mock import AsyncMock, Mock

import pytest
from boto3.exceptions import S3UploadFailedError
from fastapi import UploadFile

from didactica.chat.service import UploadFileError, create_message
from didactica.models import UserDB


def make_id(obj):
    obj.id = uuid.uuid4()


def make_sender_recipient() -> tuple[UserDB, UserDB]:
    sender = Mock()
    sender.id = "sender_id"
    sender.login = "sender"
    recipient = Mock()
    recipient.id = "recipient_id"
    recipient.login = "recipient"
    return sender, recipient


async def test_create_message_succeeds_with_2_files():
    # Arrange
    db = AsyncMock()
    db.add = Mock()

    db.refresh.side_effect = make_id

    s3w = Mock()
    s3w.upload_file = Mock()
    uploaded = []

    def upload(obj, _):
        uploaded.append(obj)

    s3w.upload_file.side_effect = upload

    text = "test"
    sender, recipient = make_sender_recipient()
    files = [
        UploadFile(io.BytesIO(b"x"), filename="file1"),
        UploadFile(io.BytesIO(b"y"), filename="file2"),
    ]

    # Act
    msg = await create_message(db, s3w, text, sender, recipient, files)

    # Assert
    assert msg.text == "test"
    assert len(msg.file_keys) == 2
    for fk in msg.file_keys:
        assert fk.startswith(f"uploads/{sender.id}/")
    db.add.assert_called_once()
    db.commit.assert_awaited_once()
    db.refresh.assert_awaited_once()
    db.delete.assert_not_awaited()
    s3w.delete.assert_not_called()
    assert len(uploaded) == 2
    for i in range(2):
        assert uploaded[i] == files[i].file


async def test_create_message_fails_and_nothing_saved():
    # Arrange
    db = AsyncMock()
    db.add = Mock()
    db.refresh.side_effect = make_id

    s3w = Mock()
    s3w.upload_file = Mock()
    uploaded = []

    def upload(obj, key):
        _ = key
        if uploaded == []:
            uploaded.append(obj)
        else:
            raise S3UploadFailedError("upload failed")

    s3w.upload_file.side_effect = upload

    text = "test"

    sender, recipient = make_sender_recipient()

    files = [
        UploadFile(io.BytesIO(b"x"), filename="file1.png"),
        UploadFile(io.BytesIO(b"y"), filename="file2.png"),
        UploadFile(io.BytesIO(b"z"), filename="file3.png"),
    ]

    # Act
    with pytest.raises(UploadFileError):
        await create_message(db, s3w, text, sender, recipient, files)

    # Assert
    db.add.assert_called_once()

    assert db.commit.await_count == 2

    db.refresh.assert_awaited_once()
    call_args = db.delete.await_args
    assert call_args.args[0].text == "test"

    s3w.delete.assert_called_once()
    call_args = s3w.delete.call_args
    assert call_args.args[0].startswith(f"uploads/{sender.id}/")
    assert call_args.args[0].endswith("file1.png")
