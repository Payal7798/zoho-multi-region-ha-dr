import argparse
import sys

from botocore.exceptions import BotoCoreError, ClientError

from replicate import (
    create_s3_client,
    SOURCE_ENDPOINT,
    DESTINATION_ENDPOINT,
    SOURCE_BUCKET,
    DESTINATION_BUCKET,
    get_object_data,
    sha256_hash,
)


def list_object_keys(client, bucket):
    """Return all object keys, including buckets over 1,000 objects."""
    paginator = client.get_paginator("list_objects_v2")
    keys = set()

    for page in paginator.paginate(Bucket=bucket):
        for item in page.get("Contents", []):
            keys.add(item["Key"])

    return keys


def copy_and_verify(source, source_bucket, destination,
                    destination_bucket, key):
    """Copy a missing object and verify its content using SHA-256."""
    source_data = get_object_data(source, source_bucket, key)
    source_hash = sha256_hash(source_data)

    destination.put_object(
        Bucket=destination_bucket,
        Key=key,
        Body=source_data,
    )

    copied_data = get_object_data(destination, destination_bucket, key)

    if sha256_hash(copied_data) != source_hash:
        raise RuntimeError(f"SHA-256 verification failed for {key}")

    print(f"COPIED AND VERIFIED: {key}")


def inspect_recovery_state(apply=False):
    """Inspect regional differences; optionally copy missing objects."""
    region_a = create_s3_client(SOURCE_ENDPOINT)
    region_b = create_s3_client(DESTINATION_ENDPOINT)

    region_a.head_bucket(Bucket=SOURCE_BUCKET)
    region_b.head_bucket(Bucket=DESTINATION_BUCKET)

    keys_a = list_object_keys(region_a, SOURCE_BUCKET)
    keys_b = list_object_keys(region_b, DESTINATION_BUCKET)

    only_a = sorted(keys_a - keys_b)
    only_b = sorted(keys_b - keys_a)
    shared = sorted(keys_a & keys_b)

    print("=== Recovery Reconciliation Report ===")
    print(f"Region A objects: {len(keys_a)}")
    print(f"Region B objects: {len(keys_b)}")
    print(f"Mode: {'RECOVERY APPLY' if apply else 'READ ONLY'}")

    conflicts = []
    matching = 0
    failed = 0

    for key in shared:
        try:
            data_a = get_object_data(region_a, SOURCE_BUCKET, key)
            data_b = get_object_data(region_b, DESTINATION_BUCKET, key)

            if sha256_hash(data_a) == sha256_hash(data_b):
                matching += 1
                print(f"MATCH: {key}")
            else:
                conflicts.append(key)
                print(f"CONFLICT: {key} — neither version overwritten")

        except (ClientError, BotoCoreError, OSError, RuntimeError) as error:
            failed += 1
            print(f"ERROR inspecting {key}: {error}", file=sys.stderr)

    copied = 0

    for key in only_a:
        print(f"ONLY IN REGION A: {key}")
        if apply:
            try:
                copy_and_verify(
                    region_a, SOURCE_BUCKET,
                    region_b, DESTINATION_BUCKET, key,
                )
                copied += 1
            except (ClientError, BotoCoreError, OSError, RuntimeError) as error:
                failed += 1
                print(f"ERROR copying {key}: {error}", file=sys.stderr)

    for key in only_b:
        print(f"ONLY IN REGION B: {key}")
        if apply:
            try:
                copy_and_verify(
                    region_b, DESTINATION_BUCKET,
                    region_a, SOURCE_BUCKET, key,
                )
                copied += 1
            except (ClientError, BotoCoreError, OSError, RuntimeError) as error:
                failed += 1
                print(f"ERROR copying {key}: {error}", file=sys.stderr)

    print("\n=== Summary ===")
    print(f"Matching objects: {matching}")
    print(f"Conflicting objects: {len(conflicts)}")
    print(f"Objects copied and verified: {copied}")
    print(f"Errors: {failed}")

    if not apply:
        print("Read-only mode: no objects were modified.")
    else:
        print("Recovery run finished. Review the report above.")

    return failed == 0 and not conflicts


def main():
    parser = argparse.ArgumentParser(
        description="Inspect or reconcile objects between two MinIO regions."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Copy missing objects in either direction.",
    )
    args = parser.parse_args()

    try:
        success = inspect_recovery_state(apply=args.apply)
        sys.exit(0 if success else 1)
    except (ClientError, BotoCoreError, OSError) as error:
        print(f"ERROR: Reconciliation failed: {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
