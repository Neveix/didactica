import io
from unittest.mock import Mock

import pytest
from boto3.exceptions import S3UploadFailedError
from botocore.exceptions import ClientError

from didactica.chat.storage import S3Wrapper

BUCKET = "test_bucket"


def get_s3w(s3_mock) -> S3Wrapper:
    return S3Wrapper(s3_mock, BUCKET)


def test_head_returns_object_info_when_exists():
    # Arrange
    s3 = Mock()
    s3.head_object.return_value = {"ContentLength": 10}
    s3w = get_s3w(s3)

    # Act
    obj_info = s3w.head("key1")

    # Assert
    assert obj_info is not None
    assert obj_info.key == "key1"
    assert obj_info.content_length == 10


def test_head_returns_none_on_404():
    # Arrange
    s3 = Mock()
    s3.head_object.side_effect = ClientError(
        {"Error": {"Code": "404"}}, "HeadObject"
    )
    s3w = get_s3w(s3)

    # Act
    obj_info = s3w.head("key1")

    # Assert
    assert obj_info is None
    s3.head_object.assert_called_once_with(Bucket=BUCKET, Key="key1")


def test_head_returns_none_on_no_such_key():
    # Arrange
    s3 = Mock()
    s3.head_object.side_effect = ClientError(
        {"Error": {"Code": "NoSuchKey"}}, "HeadObject"
    )
    s3w = get_s3w(s3)

    # Act
    obj_info = s3w.head("key1")

    # Assert
    assert obj_info is None
    s3.head_object.assert_called_once_with(Bucket=BUCKET, Key="key1")


def test_head_reraises_on_403():
    # Arrange
    s3 = Mock()
    s3.head_object.side_effect = ClientError(
        {"Error": {"Code": "AccessDenied"}}, "HeadObject"
    )
    s3w = get_s3w(s3)

    # Act
    with pytest.raises(ClientError, match="AccessDenied"):
        s3w.head("key1")


def test_head_reraises_on_500():
    # Arrange
    s3 = Mock()
    s3.head_object.side_effect = ClientError(
        {"Error": {"Code": "InternalError"}}, "HeadObject"
    )
    s3w = get_s3w(s3)

    # Act
    with pytest.raises(ClientError, match="InternalError"):
        s3w.head("key1")


def test_list_objects_returns_empty_list_when_bucket_empty():
    # Arrange
    s3 = Mock()
    s3.list_objects_v2.return_value = {}
    s3w = get_s3w(s3)

    # Act
    objs = s3w.list_objects("key1")

    # Assert
    assert objs == []


def test_list_objects_returns_object_infos():
    # Arrange
    s3 = Mock()
    s3.list_objects_v2.return_value = {
        "Contents": [
            {"Key": "key1", "Size": 10},
            {"Key": "key2", "Size": 20},
        ]
    }
    s3w = get_s3w(s3)

    # Act
    objs = s3w.list_objects("key")

    # Assert
    assert len(objs) == 2
    assert objs[0].key == "key1"
    assert objs[0].content_length == 10
    assert objs[1].key == "key2"
    assert objs[1].content_length == 20


def test_upload_passes_bucket_and_key_to_client():
    # Arrange
    s3 = Mock()
    s3w = get_s3w(s3)
    file = io.BytesIO(b"test")

    # Act
    s3w.upload_file(file, "key1")

    # Assert
    s3.upload_fileobj.assert_called_once_with(file, Bucket=BUCKET, Key="key1")


def test_upload_reraises_s3_upload_failed_error():
    # Arrange
    s3 = Mock()
    s3.upload_fileobj.side_effect = S3UploadFailedError("failed_message")
    s3w = get_s3w(s3)
    file = io.BytesIO(b"test")

    # Act
    with pytest.raises(S3UploadFailedError, match="failed_message"):
        s3w.upload_file(file, "key1")
