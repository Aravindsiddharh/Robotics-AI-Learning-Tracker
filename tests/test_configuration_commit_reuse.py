
"""
Regression tests for deterministic configuration
submission commit discovery and verified reuse.

No external Git or GitHub operations are performed.
"""

import copy
import unittest

from pathlib import Path
from unittest.mock import patch

from scripts.configuration import (
    create_submission_package
)

from scripts.configuration_identity import (
    create_deterministic_submission_branch
)

from scripts.configuration_git import (
    EXPECTED_REPOSITORY,
    ConfigurationCommitError,
    ConfigurationTransportError,
    find_local_submission_commit,
    reuse_existing_submission
)


MODULE = "scripts.configuration_git"


class ConfigurationCommitReuseTests(unittest.TestCase):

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

        proposed = copy.deepcopy(self.original)

        proposed["tracks"][0]["minutes"] = 65

        self.submission = create_submission_package(
            self.original,
            proposed
        )

        self.branch = create_deterministic_submission_branch(
            self.submission,
            EXPECTED_REPOSITORY
        )

        self.reference = f"refs/heads/{self.branch}"

        self.base_commit = "a" * 40

        self.commit = "b" * 40

        self.cwd = Path("/mock/repository")

        self.original_submission = copy.deepcopy(
            self.submission
        )

        self.command = self.start_patch(
            "run_command",
            side_effect=AssertionError(
                "Unexpected Git command"
            )
        )

        self.verify = self.start_patch(
            "verify_prepared_submission",
            return_value=True
        )


    def start_patch(self, name, **kwargs):

        patcher = patch(
            f"{MODULE}.{name}",
            **kwargs
        )

        mocked = patcher.start()

        self.addCleanup(patcher.stop)

        return mocked


    def command_output(self, output):

        self.command.side_effect = None

        self.command.return_value = output


    def lookup(self):

        return find_local_submission_commit(
            self.branch,
            cwd=self.cwd
        )


    def reuse(self, branch=None, commit=None):

        return reuse_existing_submission(
            self.submission,

            self.branch
            if branch is None
            else branch,

            self.commit
            if commit is None
            else commit,

            cwd=self.cwd
        )


    def valid_parent_output(self):

        self.command_output(
            f"{self.commit} {self.base_commit}\n"
        )


    # ======================================================
    # Local branch discovery
    # ======================================================

    def test_missing_branch_returns_none(self):

        self.command_output("")

        self.assertIsNone(self.lookup())


    def test_existing_branch_returns_commit(self):

        self.command_output(
            f"{self.reference} {self.commit}\n"
        )

        self.assertEqual(
            self.lookup(),
            self.commit
        )


    def test_lookup_uses_exact_reference(self):

        self.command_output("")

        self.lookup()

        self.command.assert_called_once_with(
            [
                "git",
                "for-each-ref",
                "--format=%(refname) %(objectname)",
                self.reference
            ],
            cwd=self.cwd
        )


    def test_unrelated_reference_ignored(self):

        self.command_output(
            f"{self.reference}/extra {self.commit}\n"
        )

        self.assertIsNone(self.lookup())


    def test_exact_reference_selected(self):

        self.command_output(
            f"{self.reference}/extra {'c' * 40}\n"
            f"{self.reference} {self.commit}\n"
        )

        self.assertEqual(
            self.lookup(),
            self.commit
        )


    def test_multiple_exact_references_rejected(self):

        self.command_output(
            f"{self.reference} {self.commit}\n"
            f"{self.reference} {'c' * 40}\n"
        )

        with self.assertRaisesRegex(
            ConfigurationCommitError,
            "Multiple matching submission references"
        ):

            self.lookup()


    def test_malformed_branch_output_rejected(self):

        self.command_output(
            "invalid-output\n"
        )

        with self.assertRaisesRegex(
            ConfigurationCommitError,
            "Invalid local branch inspection output"
        ):

            self.lookup()


    def test_invalid_branch_rejected_before_git(self):

        with self.assertRaises(
            ConfigurationCommitError
        ):

            find_local_submission_commit(
                "main",
                cwd=self.cwd
            )

        self.command.assert_not_called()


    def test_git_failure_is_not_missing_branch(self):

        self.command.side_effect = RuntimeError(
            "Simulated Git failure"
        )

        with self.assertRaisesRegex(
            RuntimeError,
            "Simulated Git failure"
        ):

            self.lookup()


    # ======================================================
    # Verified commit reuse
    # ======================================================

    def test_reuse_returns_existing_commit(self):

        self.valid_parent_output()

        result = self.reuse()

        self.assertEqual(
            result["commit"],
            self.commit
        )


    def test_reuse_preserves_original_base_commit(self):

        self.valid_parent_output()

        result = self.reuse()

        self.assertEqual(
            result["base_commit"],
            self.base_commit
        )


    def test_reuse_preserves_branch(self):

        self.valid_parent_output()

        result = self.reuse()

        self.assertEqual(
            result["submission_branch"],
            self.branch
        )


    def test_reuse_preserves_fingerprints(self):

        self.valid_parent_output()

        result = self.reuse()

        for field in (
            "base_fingerprint",
            "proposed_fingerprint"
        ):

            self.assertEqual(
                result[field],
                self.submission[field]
            )


    def test_reuse_preserves_repository_identity(self):

        self.valid_parent_output()

        result = self.reuse()

        self.assertEqual(
            result["repository"],
            EXPECTED_REPOSITORY
        )

        self.assertEqual(
            result["base_branch"],
            "main"
        )


    def test_reuse_reports_configuration_target(self):

        self.valid_parent_output()

        result = self.reuse()

        self.assertEqual(
            result["changed_files"],
            ["config/learning.json"]
        )


    def test_reuse_reports_no_remote_writes(self):

        self.valid_parent_output()

        result = self.reuse()

        self.assertFalse(result["pushed"])

        self.assertFalse(
            result["pull_request_created"]
        )


    def test_reuse_verifies_prepared_submission(self):

        self.valid_parent_output()

        result = self.reuse()

        self.verify.assert_called_once_with(
            self.submission,
            result,
            cwd=self.cwd
        )


    def test_reuse_reads_commit_parents(self):

        self.valid_parent_output()

        self.reuse()

        self.command.assert_called_once_with(
            [
                "git",
                "rev-list",
                "--parents",
                "-n",
                "1",
                self.commit
            ],
            cwd=self.cwd
        )


    def test_reuse_rejects_incorrect_identity(self):

        with self.assertRaisesRegex(
            ConfigurationCommitError,
            "Existing submission branch identity mismatch"
        ):

            self.reuse(
                branch="configuration/submission-" + "f" * 64
            )

        self.command.assert_not_called()

        self.verify.assert_not_called()


    def test_reuse_rejects_root_commit(self):

        self.command_output(
            f"{self.commit}\n"
        )

        with self.assertRaisesRegex(
            ConfigurationCommitError,
            "exactly one parent"
        ):

            self.reuse()

        self.verify.assert_not_called()


    def test_reuse_rejects_merge_commit(self):

        self.command_output(
            f"{self.commit} {self.base_commit} {'c' * 40}\n"
        )

        with self.assertRaisesRegex(
            ConfigurationCommitError,
            "exactly one parent"
        ):

            self.reuse()

        self.verify.assert_not_called()


    def test_reuse_rejects_unexpected_commit_output(self):

        self.command_output(
            f"{'c' * 40} {self.base_commit}\n"
        )

        with self.assertRaises(
            ConfigurationCommitError
        ):

            self.reuse()

        self.verify.assert_not_called()


    def test_reuse_rejects_failed_verification(self):

        self.valid_parent_output()

        self.verify.side_effect = (
            ConfigurationTransportError(
                "Configuration fingerprint mismatch"
            )
        )

        with self.assertRaisesRegex(
            ConfigurationTransportError,
            "Configuration fingerprint mismatch"
        ):

            self.reuse()


    def test_reuse_does_not_modify_submission(self):

        self.valid_parent_output()

        self.reuse()

        self.assertEqual(
            self.submission,
            self.original_submission
        )

    def test_reuse_reports_no_new_local_commit(self):

        self.valid_parent_output()

        result = self.reuse()

        self.assertIs(
            result["local_commit_created"],
            False
        )


    def test_reuse_reports_no_new_branch(self):

        self.valid_parent_output()

        result = self.reuse()

        self.assertIs(
            result["submission_branch_created"],
            False
        )


    def test_reuse_reports_existing_commit(self):

        self.valid_parent_output()

        result = self.reuse()

        self.assertIs(
            result["reused_existing_commit"],
            True
        )




if __name__ == "__main__":

    unittest.main()
