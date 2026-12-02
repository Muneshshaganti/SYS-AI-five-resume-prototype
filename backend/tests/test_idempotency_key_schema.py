import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from botocore.exceptions import ClientError

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

with patch("boto3.client"), patch("boto3.resource"):
    import lambda_function


def conditional_check_failed(operation):
    return ClientError(
        {"Error": {"Code": "ConditionalCheckFailedException", "Message": "Already exists"}},
        operation,
    )


class TestIdempotencyTableKeySchema(unittest.TestCase):
    """The deployed idempotency table uses processing_id as its partition key."""

    def test_claim_creates_item_with_processing_id(self):
        with (
            patch.object(lambda_function.idempotency_table, "put_item") as put_item,
            patch.object(lambda_function.time, "time", return_value=100),
            patch.object(lambda_function.uuid, "uuid4", return_value="owner-1"),
        ):
            owner = lambda_function._claim("resume-hash")

        self.assertEqual(owner, "owner-1")
        item = put_item.call_args.kwargs["Item"]
        self.assertEqual(item["processing_id"], "resume-hash")
        self.assertNotIn("resume_id", item)
        self.assertEqual(item["state"], "PROCESSING")
        self.assertEqual(put_item.call_args.kwargs["ConditionExpression"], "attribute_not_exists(processing_id)")

    def test_claim_reads_and_reclaims_expired_item_by_processing_id(self):
        with (
            patch.object(
                lambda_function.idempotency_table,
                "put_item",
                side_effect=conditional_check_failed("PutItem"),
            ),
            patch.object(
                lambda_function.idempotency_table,
                "get_item",
                return_value={"Item": {"state": "FAILED", "lease_until": 50}},
            ) as get_item,
            patch.object(lambda_function.idempotency_table, "update_item") as update_item,
            patch.object(lambda_function.time, "time", return_value=100),
            patch.object(lambda_function.uuid, "uuid4", return_value="owner-2"),
        ):
            owner = lambda_function._claim("resume-hash")

        self.assertEqual(owner, "owner-2")
        self.assertEqual(get_item.call_args.kwargs["Key"], {"processing_id": "resume-hash"})
        self.assertEqual(update_item.call_args.kwargs["Key"], {"processing_id": "resume-hash"})

    def test_claim_does_not_reclaim_active_lease(self):
        with (
            patch.object(
                lambda_function.idempotency_table,
                "put_item",
                side_effect=conditional_check_failed("PutItem"),
            ),
            patch.object(
                lambda_function.idempotency_table,
                "get_item",
                return_value={"Item": {"state": "PROCESSING", "lease_until": 150}},
            ),
            patch.object(lambda_function.idempotency_table, "update_item") as update_item,
            patch.object(lambda_function.time, "time", return_value=100),
        ):
            with self.assertRaisesRegex(RuntimeError, "already being processed"):
                lambda_function._claim("resume-hash")

        update_item.assert_not_called()

    def test_claim_returns_false_for_completed_item(self):
        with (
            patch.object(
                lambda_function.idempotency_table,
                "put_item",
                side_effect=conditional_check_failed("PutItem"),
            ),
            patch.object(
                lambda_function.idempotency_table,
                "get_item",
                return_value={"Item": {"state": "COMPLETED"}},
            ),
            patch.object(lambda_function.idempotency_table, "update_item") as update_item,
        ):
            owner = lambda_function._claim("resume-hash")

        self.assertFalse(owner)
        update_item.assert_not_called()

    def test_mark_complete_uses_processing_id(self):
        with patch.object(lambda_function.idempotency_table, "update_item") as update_item:
            lambda_function._mark_complete("resume-hash", "owner-1")

        self.assertEqual(update_item.call_args.kwargs["Key"], {"processing_id": "resume-hash"})

    def test_release_claim_uses_processing_id(self):
        with patch.object(lambda_function.idempotency_table, "update_item") as update_item:
            lambda_function._release_claim("resume-hash", "owner-1")

        self.assertEqual(update_item.call_args.kwargs["Key"], {"processing_id": "resume-hash"})

    def test_recovered_result_uses_processing_id(self):
        saved = {"resume_id": "resume-hash", "status": "COMPLETED"}
        with (
            patch.object(lambda_function, "save_screening_result") as save_result,
            patch.object(lambda_function.idempotency_table, "update_item") as update_item,
        ):
            lambda_function._complete_recovered_result(
                "resume-hash", "screening-results/resume-hash.json", saved
            )

        save_result.assert_called_once_with(
            "resume-hash", "screening-results/resume-hash.json", saved
        )
        self.assertEqual(update_item.call_args.kwargs["Key"], {"processing_id": "resume-hash"})


if __name__ == "__main__":
    unittest.main()
