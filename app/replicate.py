import os
import sys

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from dotenv import load_dotenv


# Load configuration from the project's .env file.
load_dotenv()

ACCESS_KEY = os.getenv("MINIO_ROOT_USER")
SECRET_KEY = os.getenv("MINIO_ROOT_PASSWORD")

SOURCE_ENDPOINT = "http://localhost:9000"
DESTINATION_ENDPOINT = "http://localhost:9010"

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
        ),
    )


def get_etag(s3_client, bucket, object_key):
    """Return an object's ETag, or None if the object does not exist."""
    try:
        response = s3_client.head_object(
            Bucket=bucket,
            Key=object_key,
        )
        return response["ETag"].strip('"')

    except ClientError as error:
        status = error.response.get(
            "ResponseMetadata", {}
        ).get("HTTPStatusCode")

        error_code = error.response.get(
            "Error", {}
        ).get("Code")

        if status == 404 or error_code in (
            "404",
            "NoSuchKey",
            "NotFound",
        ):
            return None

        # Do not treat access or server errors as missing objects.
        raise


def replicate_objects():
    """Copy new or changed objects from Region A to Region B."""
    source = create_s3_client(SOURCE_ENDPOINT)
    destination = create_s3_client(DESTINATION_ENDPOINT)

    copied = 0
    skipped = 0
    failed = 0

    try:
        # Verify access to both buckets before copying.
        source.head_bucket(Bucket=SOURCE_BUCKET)
        destination.head_bucket(Bucket=DESTINATION_BUCKET)

        print("Connected to both MinIO regions.")
        print("Starting Region A -> Region B synchronization.\n")

        # The paginator handles buckets containing many objects.
        paginator = source.get_paginator("list_objects_v2")

        for page in paginator.paginate(Bucket=SOURCE_BUCKET):
            for item in page.get("Contents", []):
                object_key = item["Key"]

                try:
                    source_etag = item["ETag"].strip('"')

                    destination_etag = get_etag(
                        destination,
                        DESTINATION_BUCKET,
                        object_key,
                    )

                    if destination_etag == source_etag:
                        print(f"UNCHANGED: {object_key}")
                        skipped += 1
                        continue

                    if destination_etag is None:
                        print(f"NEW: {object_key}")
                    else:
                        print(f"CHANGED: {object_key}")

                    # Read the source object and upload it to Region B.
                    response = source.get_object(
                        Bucket=SOURCE_BUCKET,
                        Key=object_key,
                    )

                    body = response["Body"]

                    try:
                        destination.upload_fileobj(
                            body,
                            DESTINATION_BUCKET,
                            object_key,
                        )
                    finally:
                        body.close()

                    print(f"COPIED: {object_key}")
                    copied += 1

                except (ClientError, BotoCoreError, OSError) as error:
                    failed += 1
                    print(
                        f"ERROR copying {object_key}: {error}",
                        file=sys.stderr,
                    )

        print("\nSynchronization run finished.")
        print(f"Objects copied: {copied}")
        print(f"Objects unchanged: {skipped}")
        print(f"Objects failed: {failed}")

        if failed:
            sys.exit(1)

    except (ClientError, BotoCoreError) as error:
        print(
            f"ERROR: Could not complete synchronization: {error}",
            file=sys.stderr,
        )
        sys.exit(1)


if __name__ == "__main__":
    if not ACCESS_KEY or not SECRET_KEY:
        sys.exit(
            "ERROR: MINIO_ROOT_USER or MINIO_ROOT_PASSWORD "
            "is missing from .env"
        )

    replicate_objects()
