from __future__ import annotations

import os

import boto3
from botocore.config import Config as BotoConfig


def r2_client():
    return boto3.client(
        "s3",
        endpoint_url=os.environ["R2_ENDPOINT"],  # e.g. https://<accountid>.r2.cloudflarestorage.com
        aws_access_key_id=os.environ["R2_ACCESS_KEY"],
        aws_secret_access_key=os.environ["R2_SECRET_KEY"],
        region_name="auto",
        config=BotoConfig(
            s3={"addressing_style": "virtual"},
            retries={"mode": "standard", "max_attempts": 3},
            tcp_keepalive=True,
        ),
    )
