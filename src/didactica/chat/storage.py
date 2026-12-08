import logging
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, BinaryIO
from uuid import UUID, uuid4

import boto3
from botocore.exceptions import ClientError
from fastapi import UploadFile

from didactica.config import get_settings

logger = logging.getLogger(__name__)
MAX_FILE_BYTES = 1024 * 1024 * 25


@dataclass
class S3ObjectInfo:
    key: str
    content_length: int


class S3Wrapper:
    def __init__(self, s3: Any, bucket: str):
        self.s3 = s3
        self.bucket = bucket

    def head(self, key: str) -> S3ObjectInfo | None:
        "Bypasses any exception, except for 404 or NoSuckKey"
        try:
            resp = self.s3.head_object(Bucket=self.bucket, Key=key)

        except ClientError as e:
            if e.response["Error"]["Code"] in ("404", "NoSuchKey"):
                return None
            raise

        return S3ObjectInfo(
            key=key,
            content_length=resp["ContentLength"],
        )

    def list_objects(self, prefix: str) -> list[S3ObjectInfo]:
        "Bypasses any exception"
        objs = self.s3.list_objects_v2(Bucket=self.bucket, Prefix=prefix)
        return [
            S3ObjectInfo(
                key=obj["Key"],
                content_length=obj["Size"],
            )
            for obj in objs.get("Contents", [])
        ]

    def upload_file(self, file: BinaryIO, key: str) -> None:
        "Bypasses any exception"
        self.s3.upload_fileobj(file, Bucket=self.bucket, Key=key)

    def delete(self, key: str) -> None:
        "Bypasses any exception"
        self.s3.delete_object(Bucket=self.bucket, Key=key)


@lru_cache
def get_s3w() -> S3Wrapper:
    settings = get_settings()
    kwargs = {}
    if settings.s3_endpoint_url:
        kwargs["endpoint_url"] = settings.s3_endpoint_url

    client = boto3.client(
        "s3",
        aws_access_key_id=settings.s3_access_key,
        aws_secret_access_key=settings.s3_secret_key,
        region_name=settings.s3_region,
        **kwargs,
    )
    return S3Wrapper(client, settings.s3_bucket_name)


class FilesizeError(Exception):
    pass


class FileTooLarge(FilesizeError):
    pass


class FilesizeIsInvalid(FilesizeError):
    pass


def ensure_files_sizes(files: list[UploadFile]):
    for file in files:
        header_len = file.headers.get("content-length")
        try:
            if header_len is not None and int(header_len) > MAX_FILE_BYTES:
                raise FileTooLarge()

        except ValueError:
            raise FilesizeIsInvalid()

        size = file.file.seek(0, 2)
        if size > MAX_FILE_BYTES:
            raise FileTooLarge()
        file.file.seek(0)


def upload_files(
    s3w: S3Wrapper, files: list[UploadFile], user_id: UUID, msg_id: UUID
) -> list[str]:
    file_keys: list[str] = []
    for file in files:
        key = f"uploads/{user_id}/{msg_id}/{uuid4()}_{file.filename}"
        try:
            s3w.upload_file(file.file, key)

        except Exception:
            logger.exception("Failed to upload file to S3, %s", key)
            for k in file_keys:
                try:
                    s3w.delete(k)
                except ClientError:
                    logger.exception("Failed to delete file from S3, %s", k)
            raise

        file_keys.append(key)

    return file_keys
