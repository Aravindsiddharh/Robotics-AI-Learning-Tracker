
import copy
import unittest
from contextlib import nullcontext
from unittest.mock import patch

from scripts.configuration import (
    ConfigurationConflictError,
    create_submission_package
)

from scripts.configuration_git import (
    ConfigurationRecoveryError,
    GitIntegrationError,
    inspect_submission_recovery,
    resume_configuration_submission
)


MODULE = "scripts.configuration_git"


class TestConfigurationRecovery(unittest.TestCase):

    def setUp(self):

        original = {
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

        proposed = copy.deepcopy(original)

        proposed["tracks"][0]["minutes"] = 90

        self.submission = create_submission_package(
            original,
            proposed
        )

        self.branch = (
            "configuration/update-"
            "20261130-120000-abcdef123456"
        )

        self.commit = "b" * 40

        self.prepared = {
            "repository":
                "Aravindsiddharh/Robotics-AI-Learning-Tracker",
            "base_branch": "main",
            "base_commit": "a" * 40,
            "submission_branch": self.branch,
            "commit": self.commit,
            "base_fingerprint":
                self.submission["base_fingerprint"],
            "proposed_fingerprint":
                self.submission["proposed_fingerprint"],
            "changed_files": [
                "config/learning.json"
            ]
        }

        self.pull_request = {
            "number": 42,
            "state": "OPEN",
            "isDraft": True,
            "headRefOid": self.commit,
            "headRefName": self.branch,
            "baseRefName": "main",
            "isCrossRepository": False,
            "url": "https://example.com/test-pr/42"
        }

        # Block actual external command execution.

        self.command = self.start_patch(
            "run_command",
            side_effect=AssertionError(
                "Unexpected external command"
            )
        )

        self.access = self.start_patch(
            "inspect_repository_access",
            return_value={
                "can_write": True,
                "visibility": "PRIVATE"
            }
        )

        self.destination = self.start_patch(
            "verify_push_destination",
            return_value=self.prepared["repository"]
        )

        self.verify = self.start_patch(
            "verify_prepared_submission",
            return_value=True
        )

        self.remote = self.start_patch(
            "get_remote_submission_commit",
            return_value=None
        )

        self.find_pr = self.start_patch(
            "find_configuration_pull_request",
            return_value=None
        )

        self.freshness = self.start_patch(
            "verify_remote_configuration_freshness",
            return_value={}
        )

        self.transport = self.start_patch(
            "_submit_prepared_configuration",
            return_value={
                "pushed": True,
                "pull_request_created": True,
                "pull_request": self.pull_request
            }
        )

        lock_patcher = patch(
            "scripts.configuration_git.configuration_operation_lock",
            side_effect=lambda *args, **kwargs: nullcontext()
        )

        self.operation_lock = lock_patcher.start()

        self.addCleanup(lock_patcher.stop)

    def start_patch(self, name, **kwargs):

        patcher = patch(
            f"{MODULE}.{name}",
            **kwargs
        )

        mocked = patcher.start()

        self.addCleanup(patcher.stop)

        return mocked


    def inspect(self):

        return inspect_submission_recovery(
            self.submission,
            self.prepared
        )


    def resume(self, apply=False):

        return resume_configuration_submission(
            self.submission,
            self.prepared,
            apply=apply
        )


    def test_local_only_state(self):

        result = self.inspect()

        self.assertEqual(
            result["state"],
            "local_only"
        )

        self.assertTrue(result["can_resume"])


    def test_pushed_state(self):

        self.remote.return_value = self.commit

        result = self.inspect()

        self.assertEqual(
            result["state"],
            "pushed"
        )

        self.assertTrue(result["can_resume"])


    def test_existing_draft_pr_state(self):

        self.remote.return_value = self.commit

        self.find_pr.return_value = self.pull_request

        result = self.inspect()

        self.assertEqual(
            result["state"],
            "draft_pr_created"
        )

        self.assertFalse(result["can_resume"])


    def test_remote_conflict_state(self):

        self.remote.return_value = "c" * 40

        result = self.inspect()

        self.assertEqual(
            result["state"],
            "remote_conflict"
        )

        self.assertFalse(result["can_resume"])


    def test_stale_configuration_state(self):

        self.freshness.side_effect = (
            ConfigurationConflictError(
                "Configuration changed"
            )
        )

        result = self.inspect()

        self.assertEqual(
            result["state"],
            "stale_configuration"
        )

        self.assertFalse(result["can_resume"])


    def test_closed_pr_requires_manual_review(self):

        self.remote.return_value = self.commit

        pr = copy.deepcopy(self.pull_request)

        pr["state"] = "CLOSED"

        self.find_pr.return_value = pr

        self.assertEqual(
            self.inspect()["state"],
            "manual_review"
        )


    def test_non_draft_pr_requires_manual_review(self):

        self.remote.return_value = self.commit

        pr = copy.deepcopy(self.pull_request)

        pr["isDraft"] = False

        self.find_pr.return_value = pr

        self.assertEqual(
            self.inspect()["state"],
            "manual_review"
        )


    def test_pr_commit_mismatch_requires_review(self):

        self.remote.return_value = self.commit

        pr = copy.deepcopy(self.pull_request)

        pr["headRefOid"] = "c" * 40

        self.find_pr.return_value = pr

        self.assertEqual(
            self.inspect()["state"],
            "manual_review"
        )


    def test_pr_without_remote_branch_requires_review(self):

        self.find_pr.return_value = self.pull_request

        self.assertEqual(
            self.inspect()["state"],
            "manual_review"
        )


    def test_missing_write_permission_rejected(self):

        self.access.return_value["can_write"] = False

        with self.assertRaises(
            ConfigurationRecoveryError
        ):

            self.inspect()


    def test_unexpected_visibility_rejected(self):

        self.access.return_value["visibility"] = "PUBLIC"

        with self.assertRaises(
            ConfigurationRecoveryError
        ):

            self.inspect()


    def test_recovery_defaults_to_preview(self):

        result = self.resume()

        self.assertTrue(result["preview"])

        self.assertFalse(result["resumed"])

        self.transport.assert_not_called()


    def test_non_boolean_authorization_is_preview(self):

        for value in ("yes", 1, None):

            with self.subTest(value=value):

                result = self.resume(apply=value)

                self.assertTrue(result["preview"])

        self.transport.assert_not_called()


    def test_local_submission_can_resume(self):

        result = self.resume(apply=True)

        self.assertTrue(result["resumed"])

        self.transport.assert_called_once_with(
            self.submission,
            self.prepared,
            cwd=unittest.mock.ANY,
            apply=True
        )


    def test_pushed_submission_can_resume(self):

        self.remote.return_value = self.commit

        result = self.resume(apply=True)

        self.assertTrue(result["resumed"])

        self.transport.assert_called_once()


    def test_existing_draft_pr_is_reused(self):

        self.remote.return_value = self.commit

        self.find_pr.return_value = self.pull_request

        result = self.resume(apply=True)

        self.assertFalse(result["resumed"])

        self.assertEqual(
            result["existing_pull_request"],
            self.pull_request
        )

        self.transport.assert_not_called()


    def test_conflicting_branch_cannot_resume(self):

        self.remote.return_value = "c" * 40

        with self.assertRaises(
            ConfigurationRecoveryError
        ):

            self.resume(apply=True)

        self.transport.assert_not_called()


    def test_stale_submission_cannot_resume(self):

        self.freshness.side_effect = (
            ConfigurationConflictError(
                "Configuration changed"
            )
        )

        with self.assertRaises(
            ConfigurationRecoveryError
        ):

            self.resume(apply=True)

        self.transport.assert_not_called()


    def test_manual_review_state_cannot_resume(self):

        self.remote.return_value = self.commit

        pr = copy.deepcopy(self.pull_request)

        pr["state"] = "CLOSED"

        self.find_pr.return_value = pr

        with self.assertRaises(
            ConfigurationRecoveryError
        ):

            self.resume(apply=True)

        self.transport.assert_not_called()


    def test_unexpected_network_error_propagates(self):

        self.freshness.side_effect = (
            GitIntegrationError(
                "Network unavailable"
            )
        )

        with self.assertRaises(
            GitIntegrationError
        ):

            self.inspect()

        self.transport.assert_not_called()


    def test_recovery_preserves_input_objects(self):

        original_submission = copy.deepcopy(
            self.submission
        )

        original_prepared = copy.deepcopy(
            self.prepared
        )

        self.inspect()

        self.assertEqual(
            self.submission,
            original_submission
        )

        self.assertEqual(
            self.prepared,
            original_prepared
        )


    def test_inspection_does_not_perform_writes(self):

        self.inspect()

        self.command.assert_not_called()

        self.transport.assert_not_called()


if __name__ == "__main__":
    unittest.main()
