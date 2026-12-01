
"""
Regression tests for deterministic configuration
submission identities.

These tests require no Git or GitHub operations.
"""

import copy
import unittest

from scripts.configuration import (
    create_submission_package
)

from scripts.configuration_identity import (
    ConfigurationIdentityError,
    create_submission_identity,
    create_deterministic_submission_branch,
    is_deterministic_submission_branch
)


class ConfigurationIdentityTests(unittest.TestCase):

    def setUp(self):

        self.repository = (
            "Aravindsiddharh/Robotics-AI-Learning-Tracker"
        )

        self.original = {
            "start_date": "2026-12-01",
            "timezone": "Asia/Kolkata",
            "tracks": [
                {
                    "id": "ml",
                    "name": "Machine Learning",
                    "status": "active",
                    "minutes": 60
                }
            ]
        }

        self.proposed = copy.deepcopy(
            self.original
        )

        self.proposed["tracks"][0]["minutes"] = 65

        self.submission = create_submission_package(
            self.original,
            self.proposed
        )

        self.original_submission = copy.deepcopy(
            self.submission
        )


    def identity(self, submission=None, repository=None):

        return create_submission_identity(
            self.submission
            if submission is None
            else submission,

            self.repository
            if repository is None
            else repository
        )


    # ======================================================
    # Deterministic identity
    # ======================================================

    def test_identity_is_sha256(self):

        self.assertRegex(
            self.identity(),
            r"^[a-f0-9]{64}$"
        )


    def test_identical_submission_same_identity(self):

        self.assertEqual(
            self.identity(),
            self.identity(
                copy.deepcopy(self.submission)
            )
        )


    def test_repeated_generation_same_identity(self):

        identities = {
            self.identity()
            for _ in range(100)
        }

        self.assertEqual(
            len(identities),
            1
        )


    def test_repository_case_normalization(self):

        self.assertEqual(
            self.identity(),
            self.identity(
                repository=self.repository.upper()
            )
        )

        self.assertEqual(
            self.identity(),
            self.identity(
                repository=self.repository.lower()
            )
        )


    def test_submission_key_order_independence(self):

        reordered = dict(
            reversed(
                list(self.submission.items())
            )
        )

        self.assertEqual(
            self.identity(),
            self.identity(reordered)
        )


    def test_identity_does_not_modify_submission(self):

        self.identity()

        self.assertEqual(
            self.submission,
            self.original_submission
        )


    # ======================================================
    # Submission identity separation
    # ======================================================

    def test_different_repository_changes_identity(self):

        self.assertNotEqual(
            self.identity(),
            self.identity(
                repository="OtherOwner/OtherRepository"
            )
        )


    def test_different_base_changes_identity(self):

        changed = copy.deepcopy(
            self.submission
        )

        changed["base_fingerprint"] = "a" * 64

        self.assertNotEqual(
            self.identity(),
            self.identity(changed)
        )


    def test_different_proposal_changes_identity(self):

        proposed = copy.deepcopy(
            self.original
        )

        proposed["tracks"][0]["minutes"] = 90

        changed = create_submission_package(
            self.original,
            proposed
        )

        self.assertNotEqual(
            self.identity(),
            self.identity(changed)
        )


    def test_reversed_fingerprints_change_identity(self):

        changed = copy.deepcopy(
            self.submission
        )

        changed["base_fingerprint"], \
        changed["proposed_fingerprint"] = (
            changed["proposed_fingerprint"],
            changed["base_fingerprint"]
        )

        self.assertNotEqual(
            self.identity(),
            self.identity(changed)
        )


    # ======================================================
    # Invalid submission identities
    # ======================================================

    def test_invalid_submission_type(self):

        with self.assertRaises(
            ConfigurationIdentityError
        ):

            self.identity([])


    def test_invalid_repository(self):

        invalid = [
            "",
            "repository",
            "owner/repository/extra",
            "owner repo/repository",
            "https://github.com/owner/repository",
            123
        ]

        for repository in invalid:

            with self.subTest(repository=repository):

                with self.assertRaises(
                    ConfigurationIdentityError
                ):

                    self.identity(
                        repository=repository
                    )


    def test_invalid_target(self):

        changed = copy.deepcopy(
            self.submission
        )

        changed["target"] = "README.md"

        with self.assertRaises(
            ConfigurationIdentityError
        ):

            self.identity(changed)


    def test_missing_target(self):

        changed = copy.deepcopy(
            self.submission
        )

        del changed["target"]

        with self.assertRaises(
            ConfigurationIdentityError
        ):

            self.identity(changed)


    def test_missing_base_fingerprint(self):

        changed = copy.deepcopy(
            self.submission
        )

        del changed["base_fingerprint"]

        with self.assertRaises(
            ConfigurationIdentityError
        ):

            self.identity(changed)


    def test_missing_proposed_fingerprint(self):

        changed = copy.deepcopy(
            self.submission
        )

        del changed["proposed_fingerprint"]

        with self.assertRaises(
            ConfigurationIdentityError
        ):

            self.identity(changed)


    def test_invalid_base_fingerprint(self):

        changed = copy.deepcopy(
            self.submission
        )

        changed["base_fingerprint"] = "invalid"

        with self.assertRaises(
            ConfigurationIdentityError
        ):

            self.identity(changed)


    def test_invalid_proposed_fingerprint(self):

        changed = copy.deepcopy(
            self.submission
        )

        changed["proposed_fingerprint"] = "invalid"

        with self.assertRaises(
            ConfigurationIdentityError
        ):

            self.identity(changed)


    def test_identical_fingerprints_rejected(self):

        changed = copy.deepcopy(
            self.submission
        )

        changed["proposed_fingerprint"] = (
            changed["base_fingerprint"]
        )

        with self.assertRaises(
            ConfigurationIdentityError
        ):

            self.identity(changed)


    # ======================================================
    # Deterministic branch generation
    # ======================================================

    def test_branch_contains_identity(self):

        branch = create_deterministic_submission_branch(
            self.submission,
            self.repository
        )

        self.assertEqual(
            branch,
            "configuration/submission-" + self.identity()
        )


    def test_repeated_branch_generation(self):

        first = create_deterministic_submission_branch(
            self.submission,
            self.repository
        )

        second = create_deterministic_submission_branch(
            copy.deepcopy(self.submission),
            self.repository
        )

        self.assertEqual(first, second)


    def test_valid_deterministic_branch(self):

        branch = create_deterministic_submission_branch(
            self.submission,
            self.repository
        )

        self.assertTrue(
            is_deterministic_submission_branch(branch)
        )


    def test_invalid_deterministic_branches(self):

        invalid = [
            "main",
            "develop",
            "configuration/submission-",
            "configuration/submission-" + "a" * 63,
            "configuration/submission-" + "a" * 65,
            "configuration/submission-" + "g" * 64,
            "configuration/submission-" + "A" * 64,
            "configuration/submission-" + "a" * 64 + "/extra",
            None,
            123
        ]

        for branch in invalid:

            with self.subTest(branch=branch):

                self.assertFalse(
                    is_deterministic_submission_branch(
                        branch
                    )
                )


    def test_legacy_branch_not_deterministic(self):

        self.assertFalse(
            is_deterministic_submission_branch(
                "configuration/update-"
                "20261201-120000-abcdef123456"
            )
        )


if __name__ == "__main__":

    unittest.main()
