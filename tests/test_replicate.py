
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

APP_DIR = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP_DIR))

import replicate


class TestReplication(unittest.TestCase):

    def setUp(self):
        self.source = MagicMock()
        self.destination = MagicMock()

        self.client_patcher = patch(
            "replicate.create_s3_client"
        )
        self.mock_create_client = self.client_patcher.start()

        def create_client(endpoint):
            if endpoint == replicate.SOURCE_ENDPOINT:
                return self.source
            return self.destination

        self.mock_create_client.side_effect = create_client

        self.source.get_paginator.return_value.paginate.return_value = [
            {
                "Contents": [
                    {"Key": "test.txt"}
                ]
            }
        ]

        self.source_data = b"test content"
        self.destination_data = b"test content"

        self.source.get_object.return_value = {
            "Body": MagicMock(
                read=MagicMock(return_value=self.source_data)
            )
        }

        self.destination.get_object.return_value = {
            "Body": MagicMock(
                read=MagicMock(return_value=self.destination_data)
            )
        }

    def tearDown(self):
        self.client_patcher.stop()

    def test_identical_object_is_skipped(self):
        self.destination.head_object.return_value = {}

        result = replicate.replicate_objects()

        self.assertTrue(result)
        self.destination.put_object.assert_not_called()

    def test_conflicting_object_is_not_overwritten(self):
        self.destination.head_object.return_value = {}
        self.destination.get_object.return_value = {
            "Body": MagicMock(
                read=MagicMock(return_value=b"different content")
            )
        }

        result = replicate.replicate_objects()

        self.assertFalse(result)
        self.destination.put_object.assert_not_called()

    def test_missing_object_is_copied_and_verified(self):
        self.destination.head_object.side_effect = replicate.ClientError(
            {
                "Error": {
                    "Code": "404",
                    "Message": "Not Found",
                },
                "ResponseMetadata": {
                    "HTTPStatusCode": 404,
                },
            },
            "HeadObject",
        )

        self.destination.get_object.return_value = {
            "Body": MagicMock(
                read=MagicMock(return_value=self.source_data)
            )
        }

        result = replicate.replicate_objects()

        self.assertTrue(result)
        self.destination.put_object.assert_called_once_with(
            Bucket=replicate.DESTINATION_BUCKET,
            Key="test.txt",
            Body=self.source_data,
        )

    def test_checksum_mismatch_returns_failure(self):
        self.destination.head_object.side_effect = replicate.ClientError(
            {
                "Error": {
                    "Code": "404",
                    "Message": "Not Found",
                },
                "ResponseMetadata": {
                    "HTTPStatusCode": 404,
                },
            },
            "HeadObject",
        )

        self.destination.get_object.return_value = {
            "Body": MagicMock(
                read=MagicMock(return_value=b"incorrect content")
            )
        }

        result = replicate.replicate_objects()

        self.assertFalse(result)


if __name__ == "__main__":
    unittest.main()
