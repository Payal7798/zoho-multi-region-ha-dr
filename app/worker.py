import time

from replicate import replicate_objects


POLL_INTERVAL_SECONDS = 10


def run_worker():
    """Continuously synchronize Region A with Region B."""
    print("Replication worker started.")
    print(f"Polling interval: {POLL_INTERVAL_SECONDS} seconds.")
    print("Press Ctrl+C to stop.\n")

    try:
        while True:
            print("Starting synchronization cycle...")

            try:
                success = replicate_objects()

                if success:
                    print("Synchronization cycle completed successfully.")
                else:
                    print(
                        "Synchronization reported conflicts or errors. "
                        "Review the output above. "
                        "The worker will retry in the next cycle."
                    )

            except Exception as error:
                # Keep the worker alive after an unexpected cycle error.
                print(f"Unexpected error during synchronization: {error}")
                print("Will retry in the next cycle.")

            print(f"Waiting {POLL_INTERVAL_SECONDS} seconds...\n")
            time.sleep(POLL_INTERVAL_SECONDS)

    except KeyboardInterrupt:
        print("\nReplication worker stopped.")


if __name__ == "__main__":
    run_worker()