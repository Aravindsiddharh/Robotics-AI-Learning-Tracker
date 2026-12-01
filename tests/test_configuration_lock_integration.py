
"""
Backend integration tests for configuration operation locks.

Uses real filesystem locks with mocked GitHub operations.

Verifies preparation, authorized transport, recovery,
shared identity, preview safety and lock release.
"""

import copy
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from scripts.configuration import (
    create_submission_package
)

from scripts.configuration_identity import (
    create_submission_identity
)

from scripts.configuration_lock import (
    ConfigurationLockError,
    submission_lock
)

from scripts.configuration_git import (
    EXPECTED_REPOSITORY,
    GitIntegrationError,
    ConfigurationRecoveryError,
    configuration_operation_lock,
    get_git_common_directory,
    prepare_configuration_commit,
    submit_prepared_configuration,
    resume_configuration_submission
)


MODULE = "scripts.configuration_git"


class ConfigurationLockIntegrationTests(
    unittest.TestCase
):

    def setUp(self):

        temporary = tempfile.TemporaryDirectory()

        self.addCleanup(temporary.cleanup)

        self.directory = Path(temporary.name)

        self.common_directory = (
            self.directory / ".git"
        )

        self.common_directory.mkdir()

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

        self.identity = create_submission_identity(
            self.submission,
            EXPECTED_REPOSITORY
        )

        self.prepared = {
            "repository": EXPECTED_REPOSITORY,
            "commit": "b" * 40
        }

        self.original_submission = copy.deepcopy(
            self.submission
        )

        self.original_prepared = copy.deepcopy(
            self.prepared
        )

        self.command = self.start_patch(
            "run_command",
            side_effect=AssertionError(
                "Unexpected external command"
            )
        )

        self.common = self.start_patch(
            "get_git_common_directory",
            return_value=self.common_directory
        )

        self.prepare = self.start_patch(
            "_prepare_configuration_commit",
            return_value=self.prepared
        )

        self.transport = self.start_patch(
            "_submit_prepared_configuration",
            return_value={
                "preview": True,
                "pushed": False,
                "pull_request_created": False
            }
        )

        self.recovery = self.start_patch(
            "inspect_submission_recovery",
            return_value={
                "state": "local_only",
                "can_resume": True,
                "pull_request": None
            }
        )


    def start_patch(self, name, **kwargs):

        patcher = patch(
            f"{MODULE}.{name}",
            **kwargs
        )

        mocked = patcher.start()

        self.addCleanup(patcher.stop)

        return mocked


    def acquire(self):

        return submission_lock(
            self.common_directory,
            self.identity
        )


    def assert_lock_held(self):

        with self.assertRaisesRegex(
            ConfigurationLockError,
            "Another operation"
        ):

            with self.acquire():

                self.fail(
                    "Expected submission lock to be held"
                )


    def assert_lock_released(self):

        with self.acquire():

            pass


    def prepare_operation(self):

        return prepare_configuration_commit(
            self.submission,
            cwd=self.directory
        )


    def transport_operation(self, apply=False):

        return submit_prepared_configuration(
            self.submission,
            self.prepared,
            cwd=self.directory,
            apply=apply
        )


    def resume_operation(self, apply=False):

        return resume_configuration_submission(
            self.submission,
            self.prepared,
            cwd=self.directory,
            apply=apply
        )


    # ======================================================
    # Shared lock identity
    # ======================================================

    def test_operation_lock_uses_submission_identity(self):

        with configuration_operation_lock(
            self.submission,
            cwd=self.directory
        ):

            self.assert_lock_held()

        self.common.assert_called_once_with(
            cwd=self.directory
        )


    def test_operation_lock_released(self):

        with configuration_operation_lock(
            self.submission,
            cwd=self.directory
        ):

            pass

        self.assert_lock_released()


    # ======================================================
    # Preparation locking
    # ======================================================

    def test_prepare_holds_lock(self):

        def operation(*args, **kwargs):

            self.assert_lock_held()

            return self.prepared

        self.prepare.side_effect = operation

        self.prepare_operation()

        self.prepare.assert_called_once()


    def test_prepare_rejected_during_contention(self):

        with self.acquire():

            with self.assertRaises(
                ConfigurationLockError
            ):

                self.prepare_operation()

        self.prepare.assert_not_called()


    def test_prepare_releases_lock_after_success(self):

        self.prepare_operation()

        self.assert_lock_released()


    def test_prepare_releases_lock_after_failure(self):

        self.prepare.side_effect = RuntimeError(
            "Simulated preparation failure"
        )

        with self.assertRaises(RuntimeError):

            self.prepare_operation()

        self.assert_lock_released()


    def test_prepare_preserves_submission(self):

        self.prepare_operation()

        self.assertEqual(
            self.submission,
            self.original_submission
        )


    # ======================================================
    # Transport locking
    # ======================================================

    def test_transport_preview_does_not_lock(self):

        with self.acquire():

            result = self.transport_operation()

        self.assertTrue(result["preview"])

        self.common.assert_not_called()

        self.transport.assert_called_once_with(
            self.submission,
            self.prepared,
            cwd=self.directory,
            apply=False
        )


    def test_transport_truthy_value_remains_preview(self):

        with self.acquire():

            self.transport_operation(apply=1)

        self.common.assert_not_called()

        self.transport.assert_called_once_with(
            self.submission,
            self.prepared,
            cwd=self.directory,
            apply=False
        )


    def test_authorized_transport_holds_lock(self):

        def operation(*args, **kwargs):

            self.assert_lock_held()

            return {
                "preview": False,
                "pushed": True,
                "pull_request_created": True
            }

        self.transport.side_effect = operation

        self.transport_operation(apply=True)


    def test_authorized_transport_rejects_contention(self):

        with self.acquire():

            with self.assertRaises(
                ConfigurationLockError
            ):

                self.transport_operation(apply=True)

        self.transport.assert_not_called()


    def test_transport_releases_lock_after_success(self):

        self.transport_operation(apply=True)

        self.assert_lock_released()


    def test_transport_releases_lock_after_failure(self):

        self.transport.side_effect = RuntimeError(
            "Simulated transport failure"
        )

        with self.assertRaises(RuntimeError):

            self.transport_operation(apply=True)

        self.assert_lock_released()


    # ======================================================
    # Recovery locking
    # ======================================================

    def test_resume_preview_does_not_lock(self):

        with self.acquire():

            result = self.resume_operation()

        self.assertTrue(result["preview"])

        self.common.assert_not_called()

        self.transport.assert_not_called()


    def test_resume_truthy_value_remains_preview(self):

        with self.acquire():

            result = self.resume_operation(apply=1)

        self.assertTrue(result["preview"])

        self.common.assert_not_called()

        self.transport.assert_not_called()


    def test_authorized_resume_inspects_under_lock(self):

        def inspect(*args, **kwargs):

            self.assert_lock_held()

            return {
                "state": "local_only",
                "can_resume": True,
                "pull_request": None
            }

        self.recovery.side_effect = inspect

        self.transport.return_value = {
            "pushed": True,
            "pull_request_created": True,
            "pull_request": {"number": 1}
        }

        self.resume_operation(apply=True)


    def test_resume_transport_runs_under_same_lock(self):

        def transport(*args, **kwargs):

            self.assert_lock_held()

            return {
                "pushed": True,
                "pull_request_created": True,
                "pull_request": {"number": 1}
            }

        self.transport.side_effect = transport

        result = self.resume_operation(apply=True)

        self.assertTrue(result["resumed"])

        self.common.assert_called_once_with(
            cwd=self.directory
        )


    def test_resume_does_not_reacquire_public_lock(self):

        self.transport.return_value = {
            "pushed": True,
            "pull_request_created": True,
            "pull_request": {"number": 1}
        }

        with patch(
            f"{MODULE}.submit_prepared_configuration",
            side_effect=AssertionError(
                "Nested public transport call"
            )
        ) as public_transport:

            self.resume_operation(apply=True)

            public_transport.assert_not_called()


    def test_authorized_resume_rejects_contention(self):

        with self.acquire():

            with self.assertRaises(
                ConfigurationLockError
            ):

                self.resume_operation(apply=True)

        self.recovery.assert_not_called()

        self.transport.assert_not_called()


    def test_resume_reuses_existing_draft(self):

        self.recovery.return_value = {
            "state": "draft_pr_created",
            "can_resume": False,
            "pull_request": {"number": 1}
        }

        result = self.resume_operation(apply=True)

        self.assertEqual(
            result["existing_pull_request"],
            {"number": 1}
        )

        self.transport.assert_not_called()

        self.assert_lock_released()


    def test_unsafe_resume_releases_lock(self):

        self.recovery.return_value = {
            "state": "remote_conflict",
            "can_resume": False,
            "pull_request": None
        }

        with self.assertRaises(
            ConfigurationRecoveryError
        ):

            self.resume_operation(apply=True)

        self.transport.assert_not_called()

        self.assert_lock_released()


    def test_resume_releases_lock_after_transport_failure(self):

        self.transport.side_effect = RuntimeError(
            "Simulated transport failure"
        )

        with self.assertRaises(RuntimeError):

            self.resume_operation(apply=True)

        self.assert_lock_released()


    def test_resume_preserves_inputs(self):

        self.resume_operation()

        self.assertEqual(
            self.submission,
            self.original_submission
        )

        self.assertEqual(
            self.prepared,
            self.original_prepared
        )


    # ======================================================
    # Git common directory discovery
    # ======================================================

    def test_common_directory_resolution(self):

        self.command.side_effect = None

        self.command.return_value = (
            str(self.common_directory) + "\n"
        )

        self.assertEqual(
            get_git_common_directory(
                cwd=self.directory
            ),
            self.common_directory.resolve()
        )


    def test_empty_common_directory_rejected(self):

        self.command.side_effect = None

        self.command.return_value = ""

        with self.assertRaises(GitIntegrationError):

            get_git_common_directory(
                cwd=self.directory
            )


    def test_relative_common_directory_rejected(self):

        self.command.side_effect = None

        self.command.return_value = ".git"

        with self.assertRaises(GitIntegrationError):

            get_git_common_directory(
                cwd=self.directory
            )


    def test_missing_common_directory_rejected(self):

        self.command.side_effect = None

        self.command.return_value = str(
            self.directory / "missing"
        )

        with self.assertRaises(GitIntegrationError):

            get_git_common_directory(
                cwd=self.directory
            )


if __name__ == "__main__":

    unittest.main()
