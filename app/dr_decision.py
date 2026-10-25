
from health_check import check_all_regions


def decide_recovery_action(health_results):
    """
    Decide the recommended disaster recovery state based on
    the health status of Region A and Region B.

    Args:
        health_results (dict):
            A dictionary containing the health status of each region.

    Returns:
        str: The recommended system state.
    """

    # Step 1: Verify that both regions have valid health results.
    required_regions = ("Region A", "Region B")

    for region in required_regions:
        if region not in health_results:
            return "HEALTH_STATUS_UNKNOWN"

        if health_results[region] is None:
            return "HEALTH_STATUS_UNKNOWN"

        if not isinstance(health_results[region], bool):
            return "HEALTH_STATUS_UNKNOWN"

    # Step 2: Read the validated health results.
    region_a_healthy = health_results["Region A"]
    region_b_healthy = health_results["Region B"]

    # Step 3: Determine the recommended recovery state.
    if region_a_healthy and region_b_healthy:
        return "NORMAL_OPERATION"

    elif region_a_healthy and not region_b_healthy:
        return "REGION_B_UNAVAILABLE"

    elif not region_a_healthy and region_b_healthy:
        return "REGION_A_FAILURE_REQUIRES_FAILOVER_REVIEW"

    else:
        return "BOTH_REGIONS_UNAVAILABLE"


def main():
    print("Checking regional health...\n")

    health_results = check_all_regions()

    decision = decide_recovery_action(health_results)

    print("\n--- Disaster Recovery Decision ---")
    print(f"Decision: {decision}")


if __name__ == "__main__":
    main()
