from unittest.mock import Mock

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


# def test_todo:
#     mock.head_object.side_effect = ClientError({...}, "HeadObject")
