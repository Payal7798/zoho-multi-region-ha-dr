
import hashlib
import os
import sys

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from dotenv import load_dotenv

load_dotenv()

ACCESS_KEY = os.getenv("MINIO_ROOT_USER")
SECRET_KEY = os.getenv("MINIO_ROOT_PASSWORD")

SOURCE_ENDPOINT = os.getenv(
    "SOURCE_ENDPOINT",
    "http://localhost:9000",
)
DESTINATION_ENDPOINT = os.getenv(
    "DESTINATION_ENDPOINT",
    "http://localhost:9010",
)

SOURCE_BUCKET = "region-a-data"
DESTINATION_BUCKET = "region-b-data"


def create_s3_client(endpoint_url):
    """Create an S3-compatible client for a MinIO region."""
    return boto3.client(
        "s3",
        endpoint_url=endpoint_url,
        aws_access_key_id=ACCESS_KEY,
        aws_secret_access_key=SECRET_KEY,
        region_name="us-east-1",
        config=Config(
            signature_version="s3v4",
            s3={"addressing_style": "path"},
            connect_timeout=5,
            read_timeout=30,
            retries={"max_attempts": 3, "mode": "standard"},
        ),
    )


def object_exists(s3_client, bucket, object_key):
    """Return False for a missing object; raise other errors."""
    try:
        s3_client.head_object(Bucket=bucket, Key=object_key)
        return True
    except ClientError as error:
        status = error.response.get(
            "ResponseMetadata", {}
        ).get("HTTPStatusCode")
        code = error.response.get("Error", {}).get("Code")

        if status == 404 or code in ("404", "NoSuchKey", "NotFound"):
            return False

        raise


def read_object_body(response):
    """Read and close an S3 response body."""
    body = response["Body"]
    try:
        return body.read()
    finally:
        body.close()


def sha256_hash(data):
    """Calculate the SHA-256 digest of bytes."""
    return hashlib.sha256(data).hexdigest()


def get_object_data(s3_client, bucket, object_key):
    """Download an object's content."""
    response = s3_client.get_object(
        Bucket=bucket,
        Key=object_key,
    )
    return read_object_body(response)


def replicate_objects():
    """
    Copy missing objects from Region A to Region B.

    Identical objects are skipped. Different existing destination
    objects are reported as conflicts and are never overwritten.
    """
    if not ACCESS_KEY or not SECRET_KEY:
        print(
            "ERROR: MINIO_ROOT_USER or MINIO_ROOT_PASSWORD "
            "is missing from .env",
            file=sys.stderr,
        )
        return False

    source = create_s3_client(SOURCE_ENDPOINT)
    destination = create_s3_client(DESTINATION_ENDPOINT)

    copied = 0
    skipped = 0
    conflicts = 0
    failed = 0

    try:
        source.head_bucket(Bucket=SOURCE_BUCKET)
        destination.head_bucket(Bucket=DESTINATION_BUCKET)

        print("Connected to both MinIO regions.")
        print("Starting safe Region A -> Region B replication.\n")

        paginator = source.get_paginator("list_objects_v2")

        for page in paginator.paginate(Bucket=SOURCE_BUCKET):
            for item in page.get("Contents", []):
                key = item["Key"]

                try:
                    source_data = get_object_data(
                        source, SOURCE_BUCKET, key
                    )
                    source_hash = sha256_hash(source_data)

                    if object_exists(destination, DESTINATION_BUCKET, key):
                        destination_data = get_object_data(
                            destination, DESTINATION_BUCKET, key
                        )
                        destination_hash = sha256_hash(destination_data)

                        if source_hash == destination_hash:
                            print(f"UNCHANGED: {key}")
                            skipped += 1
                        else:
                            print(
                                f"CONFLICT: {key} "
                                "(destination preserved; not overwritten)",
                                file=sys.stderr,
                            )
                            conflicts += 1

                        continue

                    print(f"NEW: {key}")

                    destination.put_object(
                        Bucket=DESTINATION_BUCKET,
                        Key=key,
                        Body=source_data,
                    )

                    verified_data = get_object_data(
                        destination, DESTINATION_BUCKET, key
                    )

                    if sha256_hash(verified_data) != source_hash:
                        failed += 1
                        print(
                            f"ERROR: SHA-256 verification failed for {key}",
                            file=sys.stderr,
                        )
                        continue

                    print(f"COPIED AND VERIFIED: {key}")
                    copied += 1

                except (ClientError, BotoCoreError, OSError) as error:
                    failed += 1
                    print(
                        f"ERROR copying {key}: {error}",
                        file=sys.stderr,
                    )

        print("\nSynchronization run finished.")
        print(f"Objects copied and verified: {copied}")
        print(f"Objects unchanged: {skipped}")
        print(f"Conflicts detected: {conflicts}")
        print(f"Objects failed: {failed}")

        return conflicts == 0 and failed == 0

    except (ClientError, BotoCoreError, OSError) as error:
        print(
            f"ERROR: Could not complete synchronization: {error}",
            file=sys.stderr,
        )
        return False


if __name__ == "__main__":
    if not replicate_objects():
        sys.exit(1)
