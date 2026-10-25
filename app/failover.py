
import os

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError
from dotenv import load_dotenv

from health_check import check_all_regions


load_dotenv()

ACCESS_KEY = os.getenv("MINIO_ROOT_USER")
SECRET_KEY = os.getenv("MINIO_ROOT_PASSWORD")

# Configure endpoints for the current execution environment.
if os.getenv("RUNNING_IN_DOCKER") == "true":
    REGIONS = {
        "Region A": {
            "endpoint": "http://region-a:9000",
            "bucket": "region-a-data",
        },
        "Region B": {
            "endpoint": "http://region-b:9000",
            "bucket": "region-b-data",
        },
    }
else:
    REGIONS = {
        "Region A": {
            "endpoint": "http://localhost:9000",
            "bucket": "region-a-data",
        },
        "Region B": {
            "endpoint": "http://localhost:9010",
            "bucket": "region-b-data",
        },
    }


def create_s3_client(endpoint_url):
    """Create an authenticated S3 client for a MinIO region."""
    if not ACCESS_KEY or not SECRET_KEY:
        raise RuntimeError(
            "MINIO_ROOT_USER or MINIO_ROOT_PASSWORD is missing from .env"
        )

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


def select_active_region():
    """
    Select a healthy region, preferring Region A.

    Returns a dictionary containing the selected region, endpoint,
    bucket, and S3 client. Returns None if neither region is healthy.
    """
    health = check_all_regions()

    for region_name in ("Region A", "Region B"):
        if health.get(region_name) is True:
            configuration = REGIONS[region_name]

            return {
                "region": region_name,
                "endpoint": configuration["endpoint"],
                "bucket": configuration["bucket"],
                "client": create_s3_client(configuration["endpoint"]),
            }

    print("ERROR: Both regions are unavailable.")
    return None


def get_object_with_failover(object_key):
    """
    Retrieve an object, trying Region A first and then Region B.

    Only attempts requests against regions reported healthy by the
    initial health check. Returns the retrieved bytes and region details.
    """
    health = check_all_regions()
    errors = []

    # Keep Region A as the preferred region.
    for region_name in ("Region A", "Region B"):
        if health.get(region_name) is not True:
            continue

        configuration = REGIONS[region_name]

        try:
            client = create_s3_client(configuration["endpoint"])

            response = client.get_object(
                Bucket=configuration["bucket"],
                Key=object_key,
            )

            body = response["Body"]

            try:
                data = body.read()
            finally:
                body.close()

            print(f"Object retrieved successfully from {region_name}.")

            return {
                "region": region_name,
                "endpoint": configuration["endpoint"],
                "bucket": configuration["bucket"],
                "key": object_key,
                "data": data,
            }

        except (ClientError, BotoCoreError, OSError) as error:
            errors.append(f"{region_name}: {error}")
            print(
                f"Read failed in {region_name}; "
                "trying the next healthy region."
            )

    details = " | ".join(errors) if errors else "No healthy regions available."

    raise RuntimeError(
        f"Unable to retrieve object '{object_key}'. {details}"
    )


if __name__ == "__main__":
    selected = select_active_region()

    if selected:
        print("\n--- Selected Storage Region ---")
        print(f"Region:   {selected['region']}")
        print(f"Endpoint: {selected['endpoint']}")
        print(f"Bucket:   {selected['bucket']}")
