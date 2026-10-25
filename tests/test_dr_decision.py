
import sys
import unittest
from pathlib import Path

# Make the project's app directory available for imports.
APP_DIR = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP_DIR))

from dr_decision import decide_recovery_action


class TestDisasterRecoveryDecision(unittest.TestCase):

    def test_both_regions_healthy(self):
        results = {
            "Region A": True,
            "Region B": True,
        }

        self.assertEqual(
            decide_recovery_action(results),
            "NORMAL_OPERATION",
        )

    def test_region_b_unavailable(self):
        results = {
            "Region A": True,
            "Region B": False,
        }

        self.assertEqual(
            decide_recovery_action(results),
            "REGION_B_UNAVAILABLE",
        )

    def test_region_a_unavailable(self):
        results = {
            "Region A": False,
            "Region B": True,
        }

        self.assertEqual(
            decide_recovery_action(results),
            "REGION_A_FAILURE_REQUIRES_FAILOVER_REVIEW",
        )

    def test_both_regions_unavailable(self):
        results = {
            "Region A": False,
            "Region B": False,
        }

        self.assertEqual(
            decide_recovery_action(results),
            "BOTH_REGIONS_UNAVAILABLE",
        )

    def test_region_a_status_missing(self):
        results = {
            "Region B": True,
        }

        self.assertEqual(
            decide_recovery_action(results),
            "HEALTH_STATUS_UNKNOWN",
        )

    def test_region_b_status_missing(self):
        results = {
            "Region A": True,
        }

        self.assertEqual(
            decide_recovery_action(results),
            "HEALTH_STATUS_UNKNOWN",
        )

    def test_region_a_status_none(self):
        results = {
            "Region A": None,
            "Region B": True,
        }

        self.assertEqual(
            decide_recovery_action(results),
            "HEALTH_STATUS_UNKNOWN",
        )

    def test_region_b_status_none(self):
        results = {
            "Region A": True,
            "Region B": None,
        }

        self.assertEqual(
            decide_recovery_action(results),
            "HEALTH_STATUS_UNKNOWN",
        )


if __name__ == "__main__":
    unittest.main()
