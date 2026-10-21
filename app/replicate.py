import hashlib
import os
import sys

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from dotenv import load_dotenv


# Load environment variables from the project's .env file.
load_dotenv()

ACCESS_KEY = os.getenv("MINIO_ROOT_USER")
SECRET_KEY = os.getenv("MINIO_ROOT_PASSWORD")

# MinIO endpoints for the two simulated regions.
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
    """
    Return an object's ETag, or None if the object does not exist.

    Other errors, such as authentication failures and server errors,
    are raised instead of being incorrectly treated as missing objects.
    """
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

        raise


def read_object_body(response):
    """Read an S3 response body and always close its stream."""
    body = response["Body"]

    try:
        return body.read()
    finally:
        body.close()


def replicate_objects():
    """
    Synchronize new or changed objects from Region A to Region B.

    Returns:
        True if the synchronization completes without reported failures.
        False if a connection, API, or object-copy error occurs.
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
    failed = 0

    try:
        # Confirm that both regions and their buckets are accessible.
        source.head_bucket(Bucket=SOURCE_BUCKET)
        destination.head_bucket(Bucket=DESTINATION_BUCKET)

        print("Connected to both MinIO regions.")
        print("Starting Region A -> Region B synchronization.\n")

        # A paginator supports buckets with more than 1,000 objects.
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

                    # Skip objects whose ETags already match.
                    if destination_etag == source_etag:
                        print(f"UNCHANGED: {object_key}")
                        skipped += 1
                        continue

                    if destination_etag is None:
                        print(f"NEW: {object_key}")
                    else:
                        print(f"CHANGED: {object_key}")

                    # Download the source object.
                    source_response = source.get_object(
                        Bucket=SOURCE_BUCKET,
                        Key=object_key,
                    )
                    source_data = read_object_body(source_response)

                    # Calculate the SHA-256 checksum of source content.
                    source_hash = hashlib.sha256(
                        source_data
                    ).hexdigest()

                    # Upload the content to Region B.
                    destination.put_object(
                        Bucket=DESTINATION_BUCKET,
                        Key=object_key,
                        Body=source_data,
                    )

                    # Read the destination object back for verification.
                    destination_response = destination.get_object(
                        Bucket=DESTINATION_BUCKET,
                        Key=object_key,
                    )
                    destination_data = read_object_body(
                        destination_response
                    )

                    destination_hash = hashlib.sha256(
                        destination_data
                    ).hexdigest()

                    # Do not report success if content differs.
                    if source_hash != destination_hash:
                        failed += 1
                        print(
                            "ERROR: SHA-256 verification failed "
                            f"for {object_key}",
                            file=sys.stderr,
                        )
                        continue

                    print(f"COPIED AND VERIFIED: {object_key}")
                    copied += 1

                except (
                    ClientError,
                    BotoCoreError,
                    OSError,
                ) as error:
                    failed += 1
                    print(
                        f"ERROR copying {object_key}: {error}",
                        file=sys.stderr,
                    )

        print("\nSynchronization run finished.")
        print(f"Objects copied and verified: {copied}")
        print(f"Objects unchanged: {skipped}")
        print(f"Objects failed: {failed}")

        return failed == 0

    except (ClientError, BotoCoreError, OSError) as error:
        print(
            f"ERROR: Could not complete synchronization: {error}",
            file=sys.stderr,
        )
        return False


if __name__ == "__main__":
    if not replicate_objects():
        sys.exit(1)