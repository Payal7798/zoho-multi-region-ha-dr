
import os
import urllib.error
import urllib.request


# Use Docker Compose service names inside containers.
# Use localhost and published ports when running directly on Ubuntu.
if os.getenv("RUNNING_IN_DOCKER") == "true":
    REGIONS = {
        "Region A": "http://region-a:9000/minio/health/ready",
        "Region B": "http://region-b:9000/minio/health/ready",
    }
else:
    REGIONS = {
        "Region A": "http://localhost:9000/minio/health/ready",
        "Region B": "http://localhost:9010/minio/health/ready",
    }

TIMEOUT_SECONDS = 3


def check_region(region_name, health_url):
    """Check whether a MinIO region is ready to serve requests."""
    try:
        request = urllib.request.Request(
            health_url,
            method="GET",
        )

        with urllib.request.urlopen(
            request,
            timeout=TIMEOUT_SECONDS,
        ) as response:
            if response.status == 200:
                print(f"HEALTHY   | {region_name} | HTTP {response.status}")
                return True

            print(f"UNHEALTHY | {region_name} | HTTP {response.status}")
            return False

    except urllib.error.HTTPError as error:
        print(f"UNHEALTHY | {region_name} | HTTP {error.code}")
        return False

    except (
        urllib.error.URLError,
        TimeoutError,
        OSError,
    ) as error:
        print(f"UNHEALTHY | {region_name} | {error}")
        return False


def check_all_regions():
    """Check every configured region and return its health status."""
    results = {}

    for region_name, health_url in REGIONS.items():
        results[region_name] = check_region(
            region_name,
            health_url,
        )

    print("\n--- Health Check Summary ---")

    for region_name, is_healthy in results.items():
        status = "HEALTHY" if is_healthy else "UNHEALTHY"
        print(f"{region_name}: {status}")

    return results


if __name__ == "__main__":
    check_all_regions()
