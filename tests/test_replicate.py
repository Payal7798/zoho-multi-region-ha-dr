import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch
from botocore.exceptions import ClientError

APP_DIR = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP_DIR))

import replicate


class TestReplication(unittest.TestCase):

    def setUp(self):
        self.credentials_patcher = patch.multiple(
            "replicate",
            ACCESS_KEY="test-access-key",
            SECRET_KEY="test-secret-key"
        )
        self.credentials_patcher.start()
        self.addCleanup(self.credentials_patcher.stop)

        self.source = MagicMock()
        self.destination = MagicMock()

        self.client_patcher = patch("replicate.create_s3_client")
        self.mock_create_client = self.client_patcher.start()
        self.addCleanup(self.client_patcher.stop)

        def create_client(endpoint):
            if endpoint == replicate.SOURCE_ENDPOINT:
                return self.source
            return self.destination

        self.mock_create_client.side_effect = create_client

        self.source.get_paginator.return_value.paginate.return_value = [
            {"Contents": [{"Key": "test.txt"}]}
        ]

        self.source.get_object.return_value = {
            "Body": MagicMock()
        }

        self.source.get_object.return_value["Body"].read.return_value = b"test content"

        self.destination.head_object.return_value = {}

        self.destination.get_object.return_value = {
            "Body": MagicMock()
        }

        self.destination.get_object.return_value["Body"].read.return_value = b"test content"

    def test_identical_object_is_skipped(self):
        result = replicate.replicate_objects()

        self.assertTrue(result)
        self.destination.put_object.assert_not_called()

    def test_conflicting_object_is_not_overwritten(self):
        self.destination.get_object.return_value["Body"].read.return_value = b"different content"

        result = replicate.replicate_objects()

        self.assertFalse(result)
        self.destination.put_object.assert_not_called()

    def test_missing_object_is_copied_and_verified(self):
        self.destination.head_object.side_effect = ClientError(
            {"Error": {"Code": "404", "Message": "Not Found"}},
            "HeadObject"
        )

        self.destination.get_object.return_value = {
            "Body": MagicMock()
        }

        self.destination.get_object.return_value["Body"].read.return_value = b"test content"

        result = replicate.replicate_objects()

        self.assertTrue(result)
        self.destination.put_object.assert_called_once()

    def test_checksum_mismatch_fails_verification(self):
        self.destination.head_object.side_effect = ClientError(
            {"Error": {"Code": "404", "Message": "Not Found"}},
            "HeadObject"
        )

        self.destination.get_object.return_value = {
            "Body": MagicMock()
        }

        self.destination.get_object.return_value["Body"].read.return_value = b"incorrect content"

        result = replicate.replicate_objects()

        self.assertFalse(result)


if __name__ == "__main__":
    unittest.main()
