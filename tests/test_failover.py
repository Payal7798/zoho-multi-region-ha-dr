
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

APP_DIR = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP_DIR))

import failover


class TestFailover(unittest.TestCase):

    def setUp(self):
        self.region_a_client = MagicMock()
        self.region_b_client = MagicMock()

        self.client_patcher = patch(
            "failover.create_s3_client"
        )
        self.mock_create_client = self.client_patcher.start()

        def create_client(endpoint):
            if endpoint == failover.REGIONS["Region A"]["endpoint"]:
                return self.region_a_client
            if endpoint == failover.REGIONS["Region B"]["endpoint"]:
                return self.region_b_client
            raise ValueError(f"Unexpected endpoint: {endpoint}")

        self.mock_create_client.side_effect = create_client

        self.health_patcher = patch(
            "failover.check_all_regions"
        )
        self.mock_health = self.health_patcher.start()

    def tearDown(self):
        self.client_patcher.stop()
        self.health_patcher.stop()

    def test_reads_from_region_a_when_both_are_healthy(self):
        self.mock_health.return_value = {
            "Region A": True,
            "Region B": True,
        }

        body = MagicMock()
        body.read.return_value = b"test content"
        self.region_a_client.get_object.return_value = {
            "Body": body
        }

        result = failover.get_object_with_failover("test.txt")

        self.assertEqual(result["region"], "Region A")
        self.assertEqual(result["bucket"], "region-a-data")
        self.assertEqual(result["data"], b"test content")

        self.region_a_client.get_object.assert_called_once_with(
            Bucket="region-a-data",
            Key="test.txt",
        )
        self.region_b_client.get_object.assert_not_called()
        body.close.assert_called_once()

    def test_reads_from_region_b_when_region_a_is_unhealthy(self):
        self.mock_health.return_value = {
            "Region A": False,
            "Region B": True,
        }

        body = MagicMock()
        body.read.return_value = b"backup content"
        self.region_b_client.get_object.return_value = {
            "Body": body
        }

        result = failover.get_object_with_failover("test.txt")

        self.assertEqual(result["region"], "Region B")
        self.assertEqual(result["bucket"], "region-b-data")
        self.assertEqual(result["data"], b"backup content")

        self.region_a_client.get_object.assert_not_called()
        self.region_b_client.get_object.assert_called_once_with(
            Bucket="region-b-data",
            Key="test.txt",
        )

    def test_retries_region_b_when_region_a_read_fails(self):
        self.mock_health.return_value = {
            "Region A": True,
            "Region B": True,
        }

        self.region_a_client.get_object.side_effect = OSError(
            "Simulated connection failure"
        )

        body = MagicMock()
        body.read.return_value = b"backup content"
        self.region_b_client.get_object.return_value = {
            "Body": body
        }

        result = failover.get_object_with_failover("test.txt")

        self.assertEqual(result["region"], "Region B")
        self.assertEqual(result["bucket"], "region-b-data")
        self.assertEqual(result["data"], b"backup content")

        self.region_a_client.get_object.assert_called_once()
        self.region_b_client.get_object.assert_called_once()

    def test_fails_when_both_regions_are_unhealthy(self):
        self.mock_health.return_value = {
            "Region A": False,
            "Region B": False,
        }

        with self.assertRaisesRegex(
            RuntimeError,
            "No healthy regions available",
        ):
            failover.get_object_with_failover("test.txt")

        self.mock_create_client.assert_not_called()

    def test_fails_when_both_reads_fail(self):
        self.mock_health.return_value = {
            "Region A": True,
            "Region B": True,
        }

        self.region_a_client.get_object.side_effect = OSError(
            "Region A unavailable"
        )
        self.region_b_client.get_object.side_effect = OSError(
            "Region B unavailable"
        )

        with self.assertRaisesRegex(
            RuntimeError,
            "Unable to retrieve object",
        ):
            failover.get_object_with_failover("test.txt")

        self.region_a_client.get_object.assert_called_once()
        self.region_b_client.get_object.assert_called_once()


if __name__ == "__main__":
    unittest.main()
