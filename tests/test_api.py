
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

APP_DIR = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP_DIR))

from api import app


client = TestClient(app)


class TestAPI(unittest.TestCase):

    def test_root_endpoint(self):
        response = client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "running")
        self.assertEqual(response.json()["docs"], "/docs")

    def test_application_health_endpoint(self):
        response = client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "healthy")

    @patch("api.check_all_regions")
    def test_regions_endpoint(self, mock_health):
        mock_health.return_value = {
            "Region A": True,
            "Region B": True,
        }

        response = client.get("/regions")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["regions"],
            {"Region A": True, "Region B": True},
        )

    @patch("api.decide_recovery_action")
    @patch("api.check_all_regions")
    def test_recovery_status_endpoint(
        self,
        mock_health,
        mock_decision,
    ):
        mock_health.return_value = {
            "Region A": True,
            "Region B": True,
        }
        mock_decision.return_value = "NORMAL_OPERATION"

        response = client.get("/recovery/status")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["decision"],
            "NORMAL_OPERATION",
        )

    @patch("api.get_object_with_failover")
    def test_object_endpoint_returns_object_and_headers(
        self,
        mock_get_object,
    ):
        mock_get_object.return_value = {
            "region": "Region B",
            "endpoint": "http://localhost:9010",
            "bucket": "region-b-data",
            "key": "example.txt",
            "data": b"test object content",
        }

        response = client.get("/objects/example.txt")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.content, b"test object content")
        self.assertEqual(
            response.headers["x-storage-region"],
            "Region B",
        )
        self.assertEqual(
            response.headers["x-storage-bucket"],
            "region-b-data",
        )
        self.assertEqual(
            response.headers["x-object-key"],
            "example.txt",
        )

    @patch("api.get_object_with_failover")
    def test_object_endpoint_reports_failure(
        self,
        mock_get_object,
    ):
        mock_get_object.side_effect = RuntimeError(
            "Both regions failed"
        )

        response = client.get("/objects/missing.txt")

        self.assertEqual(response.status_code, 503)
        self.assertIn(
            "Object retrieval failed",
            response.json()["detail"],
        )


if __name__ == "__main__":
    unittest.main()
