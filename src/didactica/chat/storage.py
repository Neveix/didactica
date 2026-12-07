from dataclasses import dataclass
from typing import Any, BinaryIO

import boto3
from botocore.exceptions import ClientError

from didactica.config import get_settings


@dataclass
class S3ObjectInfo:
    key: str
    content_length: int


class S3Wrapper:
    def __init__(self, s3: Any, bucket: str):
        self.s3 = s3
        self.bucket = bucket

    def head(self, key: str) -> S3ObjectInfo | None:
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
        objs = self.s3.list_objects_v2(Bucket=self.bucket, Prefix=prefix)
        return [
            S3ObjectInfo(
                key=obj["Key"],
                content_length=obj["Size"],
            )
            for obj in objs.get("Contents", [])
        ]

    def upload_file(self, file: BinaryIO, key: str) -> None:
        self.s3.upload_fileobj(file, Bucket=self.bucket, Key=key)

    def delete(self, key: str) -> None:
        self.s3.delete_object(Bucket=self.bucket, Key=key)


def get_s3_client() -> S3Wrapper:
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
