
"""
Regression tests for legacy and deterministic
configuration submission branch compatibility.
"""

import copy
import unittest

from scripts.configuration_git import (
    ConfigurationCommitError,
    validate_submission_branch
)

from scripts.configuration_receipt import (
    ConfigurationReceiptError,
    create_receipt,
    validate_prepared_receipt
)


LEGACY_BRANCH = (
    "configuration/update-"
    "20261201-120000-abcdef123456"
)

DETERMINISTIC_BRANCH = (
    "configuration/submission-" + "a" * 64
)


class ConfigurationBranchCompatibilityTests(
    unittest.TestCase
):

    def setUp(self):

        self.prepared = {
            "repository":
                "Aravindsiddharh/Robotics-AI-Learning-Tracker",

            "base_branch": "main",

            "base_commit": "a" * 40,

            "submission_branch": LEGACY_BRANCH,

            "commit": "b" * 40,

            "base_fingerprint": "c" * 64,

            "proposed_fingerprint": "d" * 64,

            "changed_files": [
                "config/learning.json"
            ]
        }


    # ======================================================
    # Backend branch validation
    # ======================================================

    def test_backend_accepts_legacy_branch(self):

        self.assertEqual(
            validate_submission_branch(
                LEGACY_BRANCH
            ),
            LEGACY_BRANCH
        )


    def test_backend_accepts_deterministic_branch(self):

        self.assertEqual(
            validate_submission_branch(
                DETERMINISTIC_BRANCH
            ),
            DETERMINISTIC_BRANCH
        )


    def test_backend_rejects_main(self):

        with self.assertRaises(
            ConfigurationCommitError
        ):

            validate_submission_branch("main")


    def test_backend_rejects_invalid_hash_length(self):

        for length in (0, 63, 65):

            with self.subTest(length=length):

                with self.assertRaises(
                    ConfigurationCommitError
                ):

                    validate_submission_branch(
                        "configuration/submission-"
                        + "a" * length
                    )


    def test_backend_rejects_nonhexadecimal_hash(self):

        with self.assertRaises(
            ConfigurationCommitError
        ):

            validate_submission_branch(
                "configuration/submission-"
                + "g" * 64
            )


    def test_backend_rejects_uppercase_hash(self):

        with self.assertRaises(
            ConfigurationCommitError
        ):

            validate_submission_branch(
                "configuration/submission-"
                + "A" * 64
            )


    def test_backend_rejects_branch_suffix(self):

        with self.assertRaises(
            ConfigurationCommitError
        ):

            validate_submission_branch(
                DETERMINISTIC_BRANCH + "/extra"
            )


    def test_backend_rejects_invalid_type(self):

        for branch in (None, 123, []):

            with self.subTest(branch=branch):

                with self.assertRaises(
                    ConfigurationCommitError
                ):

                    validate_submission_branch(
                        branch
                    )


    # ======================================================
    # Receipt branch validation
    # ======================================================

    def test_receipt_accepts_legacy_branch(self):

        self.assertTrue(
            validate_prepared_receipt(
                self.prepared
            )
        )


    def test_receipt_accepts_deterministic_branch(self):

        self.prepared["submission_branch"] = (
            DETERMINISTIC_BRANCH
        )

        self.assertTrue(
            validate_prepared_receipt(
                self.prepared
            )
        )


    def test_receipt_preserves_deterministic_branch(self):

        self.prepared["submission_branch"] = (
            DETERMINISTIC_BRANCH
        )

        receipt = create_receipt(
            self.prepared
        )

        self.assertEqual(
            receipt["prepared"]["submission_branch"],
            DETERMINISTIC_BRANCH
        )


    def test_receipt_rejects_invalid_hash_length(self):

        self.prepared["submission_branch"] = (
            "configuration/submission-"
            + "a" * 63
        )

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            validate_prepared_receipt(
                self.prepared
            )


    def test_receipt_rejects_nonhexadecimal_hash(self):

        self.prepared["submission_branch"] = (
            "configuration/submission-"
            + "g" * 64
        )

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            validate_prepared_receipt(
                self.prepared
            )


    def test_receipt_rejects_branch_suffix(self):

        self.prepared["submission_branch"] = (
            DETERMINISTIC_BRANCH + "/extra"
        )

        with self.assertRaises(
            ConfigurationReceiptError
        ):

            validate_prepared_receipt(
                self.prepared
            )


    def test_backend_and_receipt_agree(self):

        candidates = [
            LEGACY_BRANCH,
            DETERMINISTIC_BRANCH,
            "main",
            "develop",
            "configuration/submission-",
            "configuration/submission-" + "g" * 64,
            DETERMINISTIC_BRANCH + "/extra",
            None
        ]

        for branch in candidates:

            with self.subTest(branch=branch):

                prepared = copy.deepcopy(
                    self.prepared
                )

                prepared["submission_branch"] = branch

                try:

                    validate_submission_branch(
                        branch
                    )

                    backend_valid = True

                except ConfigurationCommitError:

                    backend_valid = False

                try:

                    validate_prepared_receipt(
                        prepared
                    )

                    receipt_valid = True

                except ConfigurationReceiptError:

                    receipt_valid = False

                self.assertEqual(
                    backend_valid,
                    receipt_valid
                )


if __name__ == "__main__":

    unittest.main()
