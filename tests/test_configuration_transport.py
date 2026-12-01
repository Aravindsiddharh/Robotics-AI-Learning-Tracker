
import copy
import unittest
from contextlib import nullcontext
from unittest.mock import patch

from scripts.configuration import (
    ConfigurationConflictError,
    create_submission_package
)

from scripts.configuration_git import (
    ConfigurationTransportError,
    GitIntegrationError,
    push_configuration_branch,
    create_configuration_pull_request,
    submit_prepared_configuration
)


MODULE = "scripts.configuration_git"


class TestConfigurationTransport(unittest.TestCase):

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

        self.proposed["tracks"][0]["minutes"] = 90

        self.submission = create_submission_package(
            self.original,
            self.proposed
        )

        self.repository = (
            "Aravindsiddharh/Robotics-AI-Learning-Tracker"
        )

        self.branch = (
            "configuration/update-"
            "20261130-120000-abcdef123456"
        )

        self.base_commit = "a" * 40

        self.commit = "b" * 40

        self.other_commit = "c" * 40

        self.reference = (
            f"refs/heads/{self.branch}"
        )

        self.prepared = {
            "repository": self.repository,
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
            ]
        }

        self.preview = {
            "preview": True,
            "pushed": False,
            "pull_request_created": False
        }

        self.pull_request = {
            "number": 42,
            "url": (
                f"https://github.com/"
                f"{self.repository}/pull/42"
            ),
            "state": "OPEN",
            "isDraft": True,
            "headRefName": self.branch,
            "headRefOid": self.commit,
            "baseRefName": "main",
            "isCrossRepository": False
        }


        # Mock all external Git and GitHub operations.
        # No real network or repository writes are allowed.

        self.command = self.start_patch(
            "run_command",
            return_value=""
        )

        self.preview_transport = self.start_patch(
            "preview_configuration_transport",
            return_value=copy.deepcopy(self.preview)
        )

        self.remote_commit = self.start_patch(
            "get_remote_submission_commit",
            return_value=None
        )

        self.freshness = self.start_patch(
            "verify_remote_configuration_freshness",
            return_value={}
        )

        self.destination = self.start_patch(
            "verify_push_destination",
            return_value=self.repository
        )

        self.find_pr = self.start_patch(
            "find_configuration_pull_request",
            return_value=None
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


    def push(self, apply=True):

        return push_configuration_branch(
            self.submission,
            self.prepared,
            apply=apply
        )


    def create_pr(self, apply=True):

        return create_configuration_pull_request(
            self.submission,
            self.prepared,
            apply=apply
        )


    # ======================================================
    # Push authorization
    # ======================================================

    def test_push_requires_explicit_authorization(self):

        with self.assertRaises(
            ConfigurationTransportError
        ):
            push_configuration_branch(
                self.submission,
                self.prepared
            )

        self.command.assert_not_called()


    def test_false_authorization_rejected(self):

        with self.assertRaises(
            ConfigurationTransportError
        ):
            self.push(apply=False)

        self.command.assert_not_called()


    def test_non_boolean_authorization_rejected(self):

        for value in ("yes", 1, None):

            with self.subTest(value=value):

                with self.assertRaises(
                    ConfigurationTransportError
                ):
                    self.push(apply=value)

        self.command.assert_not_called()


    # ======================================================
    # Successful push and command safety
    # ======================================================

    def test_successful_push(self):

        self.remote_commit.side_effect = [
            None,
            self.commit
        ]

        result = self.push()

        self.assertEqual(result, self.commit)

        self.command.assert_called_once()


    def test_push_uses_exact_commit_identifier(self):

        self.remote_commit.side_effect = [
            None,
            self.commit
        ]

        self.push()

        arguments = self.command.call_args.args[0]

        self.assertIn(
            f"{self.commit}:{self.reference}",
            arguments
        )


    def test_push_uses_create_only_lease(self):

        self.remote_commit.side_effect = [
            None,
            self.commit
        ]

        self.push()

        arguments = self.command.call_args.args[0]

        self.assertIn(
            f"--force-with-lease={self.reference}:",
            arguments
        )

        self.assertNotIn("--force", arguments)

        self.assertNotIn("--mirror", arguments)


    def test_push_does_not_target_main(self):

        self.remote_commit.side_effect = [
            None,
            self.commit
        ]

        self.push()

        arguments = self.command.call_args.args[0]

        self.assertEqual(
            arguments[-1],
            f"{self.commit}:{self.reference}"
        )

        self.assertNotIn(
            "refs/heads/main",
            arguments
        )

        self.assertIn(
            "--no-follow-tags",
            arguments
        )


    # ======================================================
    # Existing remote branch handling
    # ======================================================

    def test_identical_remote_branch_reused(self):

        self.remote_commit.return_value = self.commit

        result = self.push()

        self.assertEqual(result, self.commit)

        self.command.assert_not_called()


    def test_different_remote_branch_rejected(self):

        self.remote_commit.return_value = (
            self.other_commit
        )

        with self.assertRaises(
            ConfigurationTransportError
        ):
            self.push()

        self.command.assert_not_called()


    def test_push_destination_failure_prevents_push(self):

        self.destination.side_effect = (
            ConfigurationTransportError(
                "Unexpected push destination"
            )
        )

        with self.assertRaises(
            ConfigurationTransportError
        ):
            self.push()

        self.command.assert_not_called()


    # ======================================================
    # Configuration freshness
    # ======================================================

    def test_stale_configuration_prevents_push(self):

        self.freshness.side_effect = (
            ConfigurationConflictError(
                "Configuration changed"
            )
        )

        with self.assertRaises(
            ConfigurationConflictError
        ):
            self.push()

        self.command.assert_not_called()


    # ======================================================
    # Push failure handling
    # ======================================================

    def test_push_command_failure_propagates(self):

        self.command.side_effect = GitIntegrationError(
            "Push failed"
        )

        with self.assertRaises(
            GitIntegrationError
        ):
            self.push()


    def test_remote_commit_mismatch_after_push(self):

        self.remote_commit.side_effect = [
            None,
            self.other_commit
        ]

        with self.assertRaises(
            ConfigurationTransportError
        ):
            self.push()


    # ======================================================
    # Pull request creation
    # ======================================================

    def test_pr_requires_explicit_authorization(self):

        with self.assertRaises(
            ConfigurationTransportError
        ):
            create_configuration_pull_request(
                self.submission,
                self.prepared
            )

        self.command.assert_not_called()


    def test_pr_requires_verified_remote_branch(self):

        self.remote_commit.return_value = None

        with self.assertRaises(
            ConfigurationTransportError
        ):
            self.create_pr()

        self.command.assert_not_called()


    def test_successful_draft_pr_creation(self):

        self.remote_commit.return_value = self.commit

        self.find_pr.side_effect = [
            None,
            self.pull_request
        ]

        result = self.create_pr()

        self.assertEqual(
            result,
            self.pull_request
        )

        self.command.assert_called_once()

        arguments = self.command.call_args.args[0]

        self.assertEqual(
            arguments[:3],
            ["gh", "pr", "create"]
        )

        self.assertIn("--draft", arguments)

        self.assertEqual(
            arguments[
                arguments.index("--base") + 1
            ],
            "main"
        )

        self.assertEqual(
            arguments[
                arguments.index("--head") + 1
            ],
            self.branch
        )

        self.assertEqual(
            arguments[
                arguments.index("--repo") + 1
            ],
            self.repository
        )


    def test_pr_creation_failure_propagates(self):

        self.remote_commit.return_value = self.commit

        self.command.side_effect = GitIntegrationError(
            "Pull request creation failed"
        )

        with self.assertRaises(
            GitIntegrationError
        ):
            self.create_pr()


    # ======================================================
    # Existing pull request handling
    # ======================================================

    def test_existing_valid_draft_pr_reused(self):

        self.remote_commit.return_value = self.commit

        self.find_pr.return_value = self.pull_request

        result = self.create_pr()

        self.assertEqual(
            result,
            self.pull_request
        )

        self.command.assert_not_called()


    def test_existing_closed_pr_rejected(self):

        self.remote_commit.return_value = self.commit

        result = copy.deepcopy(self.pull_request)

        result["state"] = "CLOSED"

        self.find_pr.return_value = result

        with self.assertRaises(
            ConfigurationTransportError
        ):
            self.create_pr()

        self.command.assert_not_called()


    def test_existing_non_draft_pr_rejected(self):

        self.remote_commit.return_value = self.commit

        result = copy.deepcopy(self.pull_request)

        result["isDraft"] = False

        self.find_pr.return_value = result

        with self.assertRaises(
            ConfigurationTransportError
        ):
            self.create_pr()

        self.command.assert_not_called()


    def test_existing_pr_commit_mismatch_rejected(self):

        self.remote_commit.return_value = self.commit

        result = copy.deepcopy(self.pull_request)

        result["headRefOid"] = self.other_commit

        self.find_pr.return_value = result

        with self.assertRaises(
            ConfigurationTransportError
        ):
            self.create_pr()

        self.command.assert_not_called()


    # ======================================================
    # Combined transport workflow
    # ======================================================

    def test_combined_transport_defaults_to_preview(self):

        with patch(
            f"{MODULE}.push_configuration_branch"
        ) as push, patch(
            f"{MODULE}.create_configuration_pull_request"
        ) as create_pr:

            result = submit_prepared_configuration(
                self.submission,
                self.prepared
            )

            self.assertTrue(result["preview"])

            push.assert_not_called()

            create_pr.assert_not_called()


    def test_combined_transport_success(self):

        with patch(
            f"{MODULE}.push_configuration_branch",
            return_value=self.commit
        ) as push, patch(
            f"{MODULE}.create_configuration_pull_request",
            return_value=self.pull_request
        ) as create_pr:

            result = submit_prepared_configuration(
                self.submission,
                self.prepared,
                apply=True
            )

            push.assert_called_once()

            create_pr.assert_called_once()

            self.assertFalse(result["preview"])

            self.assertTrue(result["pushed"])

            self.assertTrue(
                result["pull_request_created"]
            )

            self.assertEqual(
                result["pull_request"],
                self.pull_request
            )


    def test_push_failure_prevents_pr_creation(self):

        with patch(
            f"{MODULE}.push_configuration_branch",
            side_effect=GitIntegrationError(
                "Push failed"
            )
        ), patch(
            f"{MODULE}.create_configuration_pull_request"
        ) as create_pr:

            with self.assertRaises(
                GitIntegrationError
            ):
                submit_prepared_configuration(
                    self.submission,
                    self.prepared,
                    apply=True
                )

            create_pr.assert_not_called()


    def test_push_disables_mirror_configuration(self):

        self.remote_commit.side_effect = [
            None,
            self.commit
        ]

        self.push()

        arguments = self.command.call_args.args[0]

        self.assertIn(
            "remote.origin.mirror=false",
            arguments
        )


    def test_push_disables_submodule_push(self):

        self.remote_commit.side_effect = [
            None,
            self.commit
        ]

        self.push()

        arguments = self.command.call_args.args[0]

        self.assertIn(
            "push.recurseSubmodules=no",
            arguments
        )


    def test_push_disables_client_hooks(self):

        self.remote_commit.side_effect = [
            None,
            self.commit
        ]

        self.push()

        arguments = self.command.call_args.args[0]

        self.assertIn(
            "core.hooksPath=/dev/null",
            arguments
        )


    def test_push_disables_automatic_tags(self):

        self.remote_commit.side_effect = [
            None,
            self.commit
        ]

        self.push()

        arguments = self.command.call_args.args[0]

        self.assertIn(
            "push.followTags=false",
            arguments
        )

if __name__ == "__main__":
    unittest.main()
