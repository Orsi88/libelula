"""Object storage (RustFS, S3 API). The database stores only object keys (RNF-DATA-04)."""
from functools import cache
from pathlib import Path

import boto3

from app.config import settings


@cache
def client():
    s = settings()
    return boto3.client("s3", endpoint_url=s.s3_endpoint, aws_access_key_id=s.s3_access_key,
                        aws_secret_access_key=s.s3_secret_key)


def get_bytes(bucket: str, key: str) -> bytes:
    return client().get_object(Bucket=bucket, Key=key)["Body"].read()


def download(bucket: str, key: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    client().download_file(bucket, key, str(dest))
    return dest


def put_bytes(bucket: str, key: str, data: bytes, content_type: str) -> None:
    client().put_object(Bucket=bucket, Key=key, Body=data, ContentType=content_type)


def ensure_buckets() -> list[str]:
    """Creates the image and model buckets when missing; returns the ones created."""
    from botocore.exceptions import ClientError
    created = []
    for bucket in (settings().s3_bucket_images, settings().s3_bucket_models):
        try:
            client().head_bucket(Bucket=bucket)
        except ClientError:
            client().create_bucket(Bucket=bucket)
            created.append(bucket)
    return created
