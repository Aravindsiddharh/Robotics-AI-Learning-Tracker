
"""
Regression tests for configuration submission receipts.

These tests exercise receipt validation, serialization,
filesystem persistence and overwrite protection without
accessing GitHub or modifying the production configuration.
"""

import copy
import json
import stat
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from scripts.configuration import ConfigurationError

from scripts.configuration_receipt import (
    ConfigurationReceiptError,
    create_receipt,
    validate_receipt,
    validate_prepared_receipt,
    save_receipt,
    load_receipt
)


class ConfigurationReceiptTests(unittest.TestCase):

    def setUp(self):

        self.prepared = {
            "repository":
                "Aravindsiddharh/Robotics-AI-Learning-Tracker",

            "base_branch": "main",

            "base_commit": "a" * 40,

            "submission_branch":
                "configuration/update-20261201-120000-abcdef123456",

            "commit": "b" * 40,

            "base_fingerprint": "c" * 64,

            "proposed_fingerprint": "d" * 64,

            "changed_files": [
                "config/learning.json"
            ],

            "pushed": False,

            "pull_request_created": False
        }

        self.original = copy.deepcopy(
            self.prepared
        )

        temporary = tempfile.TemporaryDirectory()

        self.addCleanup(temporary.cleanup)

        self.directory = Path(
            temporary.name
        )

        self.path = (
            self.directory / "receipt.json"
        )


    def write_json(self, content):

        self.path.write_text(
            json.dumps(content),
            encoding="utf-8"
        )


    # ======================================================
    # Prepared submission validation
    # ======================================================

    def test_valid_prepared_submission(self):

        self.assertTrue(
            validate_prepared_receipt(
                self.prepared
            )
        )


    def test_invalid_prepared_type(self):

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            validate_prepared_receipt([])


    def test_missing_required_field(self):

        del self.prepared["commit"]

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            validate_prepared_receipt(
                self.prepared
            )


    def test_unexpected_prepared_field(self):

        self.prepared["unexpected"] = True

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            validate_prepared_receipt(
                self.prepared
            )


    def test_invalid_repository(self):

        self.prepared["repository"] = ""

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            validate_prepared_receipt(
                self.prepared
            )


    def test_invalid_base_branch(self):

        self.prepared["base_branch"] = "develop"

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            validate_prepared_receipt(
                self.prepared
            )


    def test_invalid_base_commit(self):

        self.prepared["base_commit"] = "invalid"

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            validate_prepared_receipt(
                self.prepared
            )


    def test_invalid_submission_commit(self):

        self.prepared["commit"] = "invalid"

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            validate_prepared_receipt(
                self.prepared
            )


    def test_commit_matches_base(self):

        self.prepared["commit"] = (
            self.prepared["base_commit"]
        )

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            validate_prepared_receipt(
                self.prepared
            )


    def test_invalid_submission_branch(self):

        self.prepared["submission_branch"] = "main"

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            validate_prepared_receipt(
                self.prepared
            )


    def test_invalid_base_fingerprint(self):

        self.prepared["base_fingerprint"] = (
            "invalid"
        )

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            validate_prepared_receipt(
                self.prepared
            )


    def test_invalid_proposed_fingerprint(self):

        self.prepared["proposed_fingerprint"] = (
            "invalid"
        )

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            validate_prepared_receipt(
                self.prepared
            )


    def test_identical_fingerprints(self):

        self.prepared["proposed_fingerprint"] = (
            self.prepared["base_fingerprint"]
        )

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            validate_prepared_receipt(
                self.prepared
            )


    def test_invalid_changed_files(self):

        self.prepared["changed_files"] = [
            "README.md"
        ]

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            validate_prepared_receipt(
                self.prepared
            )


    def test_additional_changed_files(self):

        self.prepared["changed_files"].append(
            "README.md"
        )

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            validate_prepared_receipt(
                self.prepared
            )


    def test_invalid_optional_boolean(self):

        self.prepared["pushed"] = 1

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            validate_prepared_receipt(
                self.prepared
            )


    # ======================================================
    # Receipt creation and schema validation
    # ======================================================

    def test_create_receipt(self):

        receipt = create_receipt(
            self.prepared
        )

        self.assertEqual(
            receipt["receipt_schema_version"],
            1
        )

        self.assertTrue(
            validate_receipt(receipt)
        )


    def test_receipt_excludes_transport_flags(self):

        receipt = create_receipt(
            self.prepared
        )

        self.assertNotIn(
            "pushed",
            receipt["prepared"]
        )

        self.assertNotIn(
            "pull_request_created",
            receipt["prepared"]
        )


    def test_creation_does_not_modify_input(self):

        create_receipt(self.prepared)

        self.assertEqual(
            self.prepared,
            self.original
        )


    def test_receipt_does_not_share_changed_files(self):

        receipt = create_receipt(
            self.prepared
        )

        receipt["prepared"]["changed_files"].append(
            "README.md"
        )

        self.assertEqual(
            self.prepared,
            self.original
        )


    def test_invalid_receipt_type(self):

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            validate_receipt([])


    def test_invalid_receipt_fields(self):

        receipt = create_receipt(
            self.prepared
        )

        receipt["unexpected"] = True

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            validate_receipt(receipt)


    def test_unsupported_receipt_version(self):

        receipt = create_receipt(
            self.prepared
        )

        receipt["receipt_schema_version"] = 99

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            validate_receipt(receipt)


    def test_boolean_schema_version(self):

        receipt = create_receipt(
            self.prepared
        )

        receipt["receipt_schema_version"] = True

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            validate_receipt(receipt)


    # ======================================================
    # Filesystem persistence
    # ======================================================

    def test_save_receipt(self):

        destination = save_receipt(
            self.prepared,
            self.path
        )

        self.assertEqual(
            destination,
            self.path
        )

        self.assertTrue(
            self.path.is_file()
        )


    def test_receipt_round_trip(self):

        expected = create_receipt(
            self.prepared
        )["prepared"]

        save_receipt(
            self.prepared,
            self.path
        )

        self.assertEqual(
            load_receipt(self.path),
            expected
        )


    def test_receipt_permissions(self):

        save_receipt(
            self.prepared,
            self.path
        )

        permissions = stat.S_IMODE(
            self.path.stat().st_mode
        )

        self.assertEqual(
            permissions,
            0o600
        )


    def test_existing_receipt_not_overwritten(self):

        save_receipt(
            self.prepared,
            self.path
        )

        original = self.path.read_bytes()

        with self.assertRaises(FileExistsError):

            save_receipt(
                self.prepared,
                self.path
            )

        self.assertEqual(
            self.path.read_bytes(),
            original
        )


    def test_existing_symlink_not_overwritten(self):

        target = self.directory / "target.json"

        target.write_text(
            "protected content",
            encoding="utf-8"
        )

        self.path.symlink_to(target)

        with self.assertRaises(FileExistsError):

            save_receipt(
                self.prepared,
                self.path
            )

        self.assertEqual(
            target.read_text(encoding="utf-8"),
            "protected content"
        )

        self.assertTrue(
            self.path.is_symlink()
        )


    def test_missing_receipt(self):

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            load_receipt(self.path)


    def test_malformed_json(self):

        self.path.write_text(
            "{invalid",
            encoding="utf-8"
        )

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            load_receipt(self.path)


    def test_duplicate_json_keys(self):

        self.path.write_text(
            '{"receipt_schema_version":1,'
            '"receipt_schema_version":2}',
            encoding="utf-8"
        )

        with self.assertRaises(
            ConfigurationError
        ):

            load_receipt(self.path)


    def test_invalid_json_constant(self):

        self.path.write_text(
            '{"receipt_schema_version":NaN}',
            encoding="utf-8"
        )

        with self.assertRaises(
            ConfigurationError
        ):

            load_receipt(self.path)


    def test_invalid_nested_prepared_receipt(self):

        receipt = create_receipt(
            self.prepared
        )

        receipt["prepared"]["commit"] = "invalid"

        self.write_json(receipt)

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            load_receipt(self.path)


    def test_save_failure_removes_partial_receipt(self):

        with patch(
            "scripts.configuration_receipt.os.fsync",
            side_effect=OSError(
                "Simulated filesystem failure"
            )
        ):

            with self.assertRaises(OSError):

                save_receipt(
                    self.prepared,
                    self.path
                )

        self.assertFalse(
            self.path.exists()
        )


    def test_invalid_receipt_not_written(self):

        self.prepared["commit"] = "invalid"

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            save_receipt(
                self.prepared,
                self.path
            )

        self.assertFalse(
            self.path.exists()
        )


    def test_receipt_accepts_preparation_metadata(self):

        prepared = dict(self.prepared)

        prepared.update({
            "local_commit_created": True,
            "submission_branch_created": True,
            "reused_existing_commit": False
        })

        validate_prepared_receipt(prepared)


    def test_receipt_excludes_preparation_metadata(self):

        prepared = dict(self.prepared)

        prepared.update({
            "local_commit_created": True,
            "submission_branch_created": True,
            "reused_existing_commit": False
        })

        receipt = create_receipt(prepared)

        for field in (
            "local_commit_created",
            "submission_branch_created",
            "reused_existing_commit"
        ):

            self.assertNotIn(
                field,
                receipt["prepared"]
            )


    def test_receipt_rejects_nonboolean_preparation_metadata(self):

        for field in (
            "local_commit_created",
            "submission_branch_created",
            "reused_existing_commit"
        ):

            for value in (
                1,
                0,
                "true",
                "false",
                None
            ):

                with self.subTest(
                    field=field,
                    value=value
                ):

                    prepared = dict(self.prepared)

                    prepared[field] = value

                    with self.assertRaises(
                        ConfigurationReceiptError
                    ):

                        validate_prepared_receipt(
                            prepared
                        )



if __name__ == "__main__":

    unittest.main()
