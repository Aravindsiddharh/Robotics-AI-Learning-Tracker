
"""
Integration regression tests for deterministic
configuration submission identities.

All external Git and GitHub operations are mocked.
"""

import copy
import json
import unittest

from pathlib import Path
from contextlib import nullcontext
from unittest.mock import patch

from scripts.configuration import (
    create_submission_package
)

from scripts.configuration_identity import (
    create_deterministic_submission_branch
)

from scripts.configuration_git import (
    EXPECTED_REPOSITORY,
    ConfigurationTransportError,
    prepare_configuration_commit,
    verify_prepared_submission
)


MODULE = "scripts.configuration_git"


class ConfigurationIdentityIntegrationTests(
    unittest.TestCase
):

    def setUp(self):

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

        self.branch = (
            create_deterministic_submission_branch(
                self.submission,
                EXPECTED_REPOSITORY
            )
        )

        self.base_commit = "a" * 40

        self.commit = "b" * 40

        self.cwd = Path("/mock/repository")

        self.worktree = Path("/mock/worktree")

        self.prepared = {
            "repository": EXPECTED_REPOSITORY,
            "base_branch": "main",
            "base_commit": self.base_commit,
            "submission_branch": self.branch,
            "commit": self.commit,

            "base_fingerprint":
                self.submission["base_fingerprint"],

            "proposed_fingerprint":
                self.submission["proposed_fingerprint"],

            "changed_files": [
                "config/learning.json"
            ],

            "pushed": False,

            "pull_request_created": False
        }

        self.original_submission = copy.deepcopy(
            self.submission
        )

        self.original_prepared = copy.deepcopy(
            self.prepared
        )

        # Block unexpected external commands.

        self.command = self.start_patch(
            "run_command",
            side_effect=AssertionError(
                "Unexpected external Git command"
            )
        )


    def start_patch(self, name, **kwargs):

        patcher = patch(
            f"{MODULE}.{name}",
            **kwargs
        )

        mocked = patcher.start()

        self.addCleanup(patcher.stop)

        return mocked


    def mock_preparation(self):

        self.start_patch(
            "inspect_repository_access",
            return_value={
                "can_write": True
            }
        )

        self.start_patch(
            "fetch_remote_main",
            return_value=self.base_commit
        )

        self.start_patch(
            "get_remote_configuration_snapshot",
            return_value={
                "commit": self.base_commit,
                "configuration": self.original
            }
        )

        self.start_patch(
            "verify_local_commit",
            return_value=self.base_commit
        )

        self.existing_commit = self.start_patch(
            "find_local_submission_commit",
            return_value=None
        )

        self.start_patch(
            "isolated_worktree",
            side_effect=lambda *args, **kwargs:
                nullcontext(self.worktree)
        )

        self.create_branch = self.start_patch(
            "create_submission_branch"
        )

        self.start_patch(
            "apply_submission_configuration"
        )

        self.start_patch(
            "stage_submission_configuration"
        )

        self.start_patch(
            "commit_submission_configuration",
            return_value=self.commit
        )

        self.legacy_generator = self.start_patch(
            "generate_submission_branch",
            side_effect=AssertionError(
                "Legacy branch generator must not be used"
            )
        )

        self.operation_lock = self.start_patch(
            "configuration_operation_lock",
            side_effect=lambda *args, **kwargs:
                nullcontext()
        )

    def mock_verification(self):

        self.local_commit = self.start_patch(
            "get_local_submission_commit",
            return_value=self.commit
        )

        self.command.side_effect = None

        self.command.return_value = json.dumps(
            self.original
        )

        self.commit_verification = self.start_patch(
            "verify_configuration_commit",
            return_value=True
        )


    # ======================================================
    # Deterministic preparation
    # ======================================================

    def test_prepare_uses_deterministic_branch(self):

        self.mock_preparation()

        result = prepare_configuration_commit(
            self.submission,
            cwd=self.cwd
        )

        self.assertEqual(
            result["submission_branch"],
            self.branch
        )


    def test_prepare_creates_expected_branch(self):

        self.mock_preparation()

        prepare_configuration_commit(
            self.submission,
            cwd=self.cwd
        )

        self.create_branch.assert_called_once_with(
            self.branch,
            self.worktree,
            cwd=self.cwd
        )


    def test_prepare_does_not_use_legacy_generator(self):

        self.mock_preparation()

        prepare_configuration_commit(
            self.submission,
            cwd=self.cwd
        )

        self.legacy_generator.assert_not_called()


    def test_repeated_preparation_has_same_branch_name(self):

        self.mock_preparation()

        first = prepare_configuration_commit(
            self.submission,
            cwd=self.cwd
        )

        second = prepare_configuration_commit(
            self.submission,
            cwd=self.cwd
        )

        self.assertEqual(
            first["submission_branch"],
            second["submission_branch"]
        )


    def test_prepare_different_proposal_has_different_branch(self):

        self.mock_preparation()

        proposed = copy.deepcopy(
            self.original
        )

        proposed["tracks"][0]["minutes"] = 90

        changed = create_submission_package(
            self.original,
            proposed
        )

        result = prepare_configuration_commit(
            changed,
            cwd=self.cwd
        )

        self.assertNotEqual(
            result["submission_branch"],
            self.branch
        )


    def test_prepare_preserves_submission(self):

        self.mock_preparation()

        prepare_configuration_commit(
            self.submission,
            cwd=self.cwd
        )

        self.assertEqual(
            self.submission,
            self.original_submission
        )


    # ======================================================
    # Submission identity binding
    # ======================================================

    def test_verify_accepts_matching_identity(self):

        self.mock_verification()

        self.assertTrue(
            verify_prepared_submission(
                self.submission,
                self.prepared,
                cwd=self.cwd
            )
        )


    def test_verify_rejects_incorrect_identity(self):

        self.prepared["submission_branch"] = (
            "configuration/submission-" + "f" * 64
        )

        with self.assertRaisesRegex(
            ConfigurationTransportError,
            "Prepared submission branch identity mismatch"
        ):

            verify_prepared_submission(
                self.submission,
                self.prepared,
                cwd=self.cwd
            )


    def test_identity_mismatch_rejected_before_git(self):

        self.prepared["submission_branch"] = (
            "configuration/submission-" + "f" * 64
        )

        local_commit = self.start_patch(
            "get_local_submission_commit"
        )

        with self.assertRaises(
            ConfigurationTransportError
        ):

            verify_prepared_submission(
                self.submission,
                self.prepared,
                cwd=self.cwd
            )

        local_commit.assert_not_called()

        self.command.assert_not_called()


    def test_verify_rejects_branch_for_another_proposal(self):

        proposed = copy.deepcopy(
            self.original
        )

        proposed["tracks"][0]["minutes"] = 90

        different = create_submission_package(
            self.original,
            proposed
        )

        self.prepared["submission_branch"] = (
            create_deterministic_submission_branch(
                different,
                EXPECTED_REPOSITORY
            )
        )

        with self.assertRaisesRegex(
            ConfigurationTransportError,
            "Prepared submission branch identity mismatch"
        ):

            verify_prepared_submission(
                self.submission,
                self.prepared,
                cwd=self.cwd
            )


    def test_verify_preserves_legacy_compatibility(self):

        self.mock_verification()

        self.prepared["submission_branch"] = (
            "configuration/update-"
            "20261201-120000-abcdef123456"
        )

        self.assertTrue(
            verify_prepared_submission(
                self.submission,
                self.prepared,
                cwd=self.cwd
            )
        )


    def test_verify_checks_actual_local_commit(self):

        self.mock_verification()

        self.local_commit.return_value = "c" * 40

        with self.assertRaisesRegex(
            ConfigurationTransportError,
            "Local submission branch has changed"
        ):

            verify_prepared_submission(
                self.submission,
                self.prepared,
                cwd=self.cwd
            )


    def test_verify_checks_configuration_commit(self):

        self.mock_verification()

        verify_prepared_submission(
            self.submission,
            self.prepared,
            cwd=self.cwd
        )

        self.commit_verification.assert_called_once_with(
            self.commit,
            self.base_commit,
            self.submission["proposed_fingerprint"],
            cwd=self.cwd
        )


    def test_verify_does_not_modify_inputs(self):

        self.mock_verification()

        verify_prepared_submission(
            self.submission,
            self.prepared,
            cwd=self.cwd
        )

        self.assertEqual(
            self.submission,
            self.original_submission
        )

        self.assertEqual(
            self.prepared,
            self.original_prepared
        )


    # ======================================================
    # Existing deterministic commit reuse
    # ======================================================

    def test_prepare_reuses_existing_commit(self):

        self.mock_preparation()

        self.existing_commit.return_value = self.commit

        reuse = self.start_patch(
            "reuse_existing_submission",
            return_value=self.prepared
        )

        result = prepare_configuration_commit(
            self.submission,
            cwd=self.cwd
        )

        self.assertEqual(result, self.prepared)

        reuse.assert_called_once_with(
            self.submission,
            self.branch,
            self.commit,
            cwd=self.cwd
        )


    def test_existing_commit_prevents_new_worktree(self):

        self.mock_preparation()

        self.existing_commit.return_value = self.commit

        self.start_patch(
            "reuse_existing_submission",
            return_value=self.prepared
        )

        worktree = self.start_patch(
            "isolated_worktree",
            side_effect=AssertionError(
                "Unexpected worktree creation"
            )
        )

        prepare_configuration_commit(
            self.submission,
            cwd=self.cwd
        )

        worktree.assert_not_called()

        self.create_branch.assert_not_called()


    def test_existing_commit_verification_failure_is_not_retried(self):

        self.mock_preparation()

        self.existing_commit.return_value = self.commit

        self.start_patch(
            "reuse_existing_submission",
            side_effect=ConfigurationTransportError(
                "Existing commit verification failed"
            )
        )

        with self.assertRaisesRegex(
            ConfigurationTransportError,
            "Existing commit verification failed"
        ):

            prepare_configuration_commit(
                self.submission,
                cwd=self.cwd
            )

        self.create_branch.assert_not_called()


    def test_missing_commit_uses_normal_preparation(self):

        self.mock_preparation()

        self.existing_commit.return_value = None

        reuse = self.start_patch(
            "reuse_existing_submission"
        )

        result = prepare_configuration_commit(
            self.submission,
            cwd=self.cwd
        )

        reuse.assert_not_called()

        self.create_branch.assert_called_once()

        self.assertEqual(
            result["submission_branch"],
            self.branch
        )

    def test_new_preparation_reports_created_commit(self):

        self.mock_preparation()

        result = prepare_configuration_commit(
            self.submission,
            cwd=self.cwd
        )

        self.assertIs(
            result["local_commit_created"],
            True
        )


    def test_new_preparation_reports_created_branch(self):

        self.mock_preparation()

        result = prepare_configuration_commit(
            self.submission,
            cwd=self.cwd
        )

        self.assertIs(
            result["submission_branch_created"],
            True
        )


    def test_new_preparation_reports_no_reuse(self):

        self.mock_preparation()

        result = prepare_configuration_commit(
            self.submission,
            cwd=self.cwd
        )

        self.assertIs(
            result["reused_existing_commit"],
            False
        )


if __name__ == "__main__":

    unittest.main()
