"""
Regression tests for receipt-based configuration CLI operations.

All GitHub operations are mocked. These tests verify local
receipt persistence, authorization, recovery delegation,
locking and duplicate preparation protection.
"""

import copy
import select
import subprocess
import sys
import json
import os
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from scripts.configuration import (
    ConfigurationError,
    create_submission_package
)

from scripts.configuration_receipt import (
    save_receipt,
    load_receipt,
    create_receipt
)

from scripts.configuration_recovery_cli import (
    ConfigurationRecoveryCLIError,
    receipt_destination_lock,
    prepare_submission_receipt,
    recover_submission_receipt,
    resume_submission_receipt
)


MODULE = "scripts.configuration_recovery_cli"


class ConfigurationRecoveryCLITests(unittest.TestCase):

    def setUp(self):

        temporary = tempfile.TemporaryDirectory()

        self.addCleanup(temporary.cleanup)

        self.directory = Path(temporary.name)

        self.receipt = self.directory / "receipt.json"

        self.lock = self.directory / "receipt.json.lock"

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

        self.prepared = {
            "repository":
                "Aravindsiddharh/Robotics-AI-Learning-Tracker",

            "base_branch": "main",

            "base_commit": "a" * 40,

            "submission_branch":
                "configuration/update-20261201-120000-abcdef123456",

            "commit": "b" * 40,

            "base_fingerprint":
                self.submission["base_fingerprint"],

            "proposed_fingerprint":
                self.submission["proposed_fingerprint"],

            "changed_files": [
                "config/learning.json"
            ],

            "pushed": False,

            "pull_request_created": False,
            "local_commit_created": True,
            "submission_branch_created": True,
            "reused_existing_commit": False,
        }

        self.preview = self.start_patch(
            "preview_configuration_submission",
            return_value={"preview": True}
        )

        self.prepare = self.start_patch(
            "prepare_configuration_commit",
            return_value=copy.deepcopy(
                self.prepared
            )
        )

        self.inspect = self.start_patch(
            "inspect_submission_recovery",
            return_value={
                "state": "local_only",
                "can_resume": True,
                "repository_changes": False
            }
        )

        self.resume = self.start_patch(
            "resume_configuration_submission",
            return_value={
                "preview": True,
                "resumed": False,
                "pushed": False,
                "pull_request_created": False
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


    def prepare_operation(self, path=None):

        return prepare_submission_receipt(
            self.submission,
            path or self.receipt,
            cwd=self.directory
        )


    def recover_operation(self):

        return recover_submission_receipt(
            self.submission,
            self.receipt,
            cwd=self.directory
        )


    def resume_operation(self, apply=False):

        return resume_submission_receipt(
            self.submission,
            self.receipt,
            cwd=self.directory,
            apply=apply
        )


    def assert_lock_available(self):
        self.assertTrue(self.lock.is_file())
        with receipt_destination_lock(self.receipt):
            pass

    def create_existing_receipt(self):

        save_receipt(
            self.prepared,
            self.receipt
        )


    # ======================================================
    # Preparation
    # ======================================================

    def test_prepare_creates_receipt(self):

        self.prepare_operation()

        self.assertTrue(
            self.receipt.is_file()
        )


    def test_prepare_preserves_commit_metadata(self):

        self.prepare_operation()

        expected = create_receipt(
            self.prepared
        )["prepared"]

        self.assertEqual(
            load_receipt(self.receipt),
            expected
        )


    def test_prepare_validates_remote_first(self):

        def prepare_side_effect(*args, **kwargs):

            self.preview.assert_called_once()

            return self.prepared

        self.prepare.side_effect = (
            prepare_side_effect
        )

        self.prepare_operation()


    def test_prepare_delegates_correct_arguments(self):

        self.prepare_operation()

        self.prepare.assert_called_once_with(
            self.submission,
            cwd=self.directory
        )


    def test_prepare_reports_local_commit(self):

        result = self.prepare_operation()

        self.assertTrue(
            result["local_commit_created"]
        )

        self.assertTrue(
            result["submission_branch_created"]
        )


    def test_prepare_reports_no_remote_writes(self):

        result = self.prepare_operation()

        self.assertFalse(result["pushed"])

        self.assertFalse(
            result["pull_request_created"]
        )


    def test_prepare_does_not_resume_submission(self):

        self.prepare_operation()

        self.resume.assert_not_called()


    def test_prepare_releases_lock_after_success(self):

        self.prepare_operation()

        self.assert_lock_available()


    def test_prepare_lock_exists_during_commit(self):

        def prepare_side_effect(*args, **kwargs):

            self.assertTrue(
                self.lock.is_file()
            )

            with self.assertRaises(ConfigurationRecoveryCLIError):
                with receipt_destination_lock(self.receipt):
                    self.fail("Reservation was not held")

            return self.prepared

        self.prepare.side_effect = (
            prepare_side_effect
        )

        self.prepare_operation()


    # ======================================================
    # Duplicate prevention
    # ======================================================

    def test_existing_receipt_rejected(self):

        self.create_existing_receipt()

        with self.assertRaises(
            ConfigurationRecoveryCLIError
        ):

            self.prepare_operation()


    def test_existing_receipt_prevents_new_commit(self):

        self.create_existing_receipt()

        with self.assertRaises(
            ConfigurationRecoveryCLIError
        ):

            self.prepare_operation()

        self.prepare.assert_not_called()

        self.preview.assert_not_called()


    def test_existing_receipt_preserved(self):

        self.create_existing_receipt()

        original = self.receipt.read_bytes()

        with self.assertRaises(
            ConfigurationRecoveryCLIError
        ):

            self.prepare_operation()

        self.assertEqual(
            self.receipt.read_bytes(),
            original
        )


    def test_active_lock_rejected(self):
        with receipt_destination_lock(self.receipt):
            with self.assertRaises(ConfigurationRecoveryCLIError):
                self.prepare_operation()

        self.prepare.assert_not_called()
        self.preview.assert_not_called()

    def test_unlocked_legacy_reservation_reusable(self):
        self.lock.touch(mode=0o600)
        inode = self.lock.stat().st_ino
        self.prepare_operation()
        self.assertEqual(self.lock.stat().st_ino, inode)
        self.assert_lock_available()

    def test_existing_lock_preserved(self):

        self.lock.write_text(
            "existing operation",
            encoding="utf-8"
        )

        with self.assertRaises(
            ConfigurationRecoveryCLIError
        ):

            self.prepare_operation()

        self.assertEqual(
            self.lock.read_text(encoding="utf-8"),
            "existing operation"
        )


    def test_dangling_receipt_symlink_rejected(self):

        self.receipt.symlink_to(
            self.directory / "missing.json"
        )

        with self.assertRaises(
            ConfigurationRecoveryCLIError
        ):

            self.prepare_operation()

        self.prepare.assert_not_called()


    def test_missing_receipt_parent_rejected(self):

        destination = (
            self.directory
            / "missing"
            / "receipt.json"
        )

        with self.assertRaises(
            ConfigurationRecoveryCLIError
        ):

            self.prepare_operation(destination)

        self.prepare.assert_not_called()


    # ======================================================
    # Failure handling
    # ======================================================

    def test_preview_failure_prevents_commit(self):

        self.preview.side_effect = (
            ConfigurationError(
                "Simulated validation failure"
            )
        )

        with self.assertRaises(ConfigurationError):

            self.prepare_operation()

        self.prepare.assert_not_called()

        self.assertFalse(
            self.receipt.exists()
        )


    def test_preview_failure_releases_lock(self):

        self.preview.side_effect = (
            ConfigurationError(
                "Simulated validation failure"
            )
        )

        with self.assertRaises(ConfigurationError):

            self.prepare_operation()

        self.assert_lock_available()


    def test_commit_failure_releases_lock(self):

        self.prepare.side_effect = (
            ConfigurationError(
                "Simulated commit failure"
            )
        )

        with self.assertRaises(ConfigurationError):

            self.prepare_operation()

        self.assert_lock_available()

        self.assertFalse(self.receipt.exists())


    def test_receipt_save_failure_reports_commit(self):

        with patch(
            f"{MODULE}.save_receipt",
            side_effect=OSError(
                "Simulated filesystem failure"
            )
        ):

            with self.assertRaises(
                ConfigurationRecoveryCLIError
            ) as context:

                self.prepare_operation()

        message = str(context.exception)

        self.assertIn(
            self.prepared["submission_branch"],
            message
        )

        self.assertIn(
            self.prepared["commit"],
            message
        )


    def test_receipt_save_failure_releases_lock(self):

        with patch(
            f"{MODULE}.save_receipt",
            side_effect=OSError(
                "Simulated filesystem failure"
            )
        ):

            with self.assertRaises(
                ConfigurationRecoveryCLIError
            ):

                self.prepare_operation()

        self.assert_lock_available()


    # ======================================================
    # Recovery inspection
    # ======================================================

    def test_recover_uses_existing_receipt(self):

        self.create_existing_receipt()

        result = self.recover_operation()

        self.assertEqual(
            result["state"],
            "local_only"
        )

        self.inspect.assert_called_once_with(
            self.submission,
            load_receipt(self.receipt),
            cwd=self.directory
        )


    def test_recover_does_not_prepare_commit(self):

        self.create_existing_receipt()

        self.recover_operation()

        self.prepare.assert_not_called()

        self.resume.assert_not_called()


    def test_recover_missing_receipt_rejected(self):

        with self.assertRaises(ConfigurationError):

            self.recover_operation()

        self.inspect.assert_not_called()


    def test_recover_invalid_receipt_rejected(self):

        self.receipt.write_text(
            "{}",
            encoding="utf-8"
        )

        with self.assertRaises(ConfigurationError):

            self.recover_operation()

        self.inspect.assert_not_called()


    # ======================================================
    # Resume authorization
    # ======================================================

    def test_resume_defaults_to_preview(self):

        self.create_existing_receipt()

        self.resume_operation()

        self.resume.assert_called_once_with(
            self.submission,
            load_receipt(self.receipt),
            cwd=self.directory,
            apply=False
        )


    def test_resume_explicit_apply(self):

        self.create_existing_receipt()

        self.resume_operation(apply=True)

        self.resume.assert_called_once_with(
            self.submission,
            load_receipt(self.receipt),
            cwd=self.directory,
            apply=True
        )


    def test_resume_rejects_truthy_nonboolean_apply(self):

        self.create_existing_receipt()

        self.resume_operation(apply=1)

        self.resume.assert_called_once_with(
            self.submission,
            load_receipt(self.receipt),
            cwd=self.directory,
            apply=False
        )


    def test_resume_does_not_prepare_new_commit(self):

        self.create_existing_receipt()

        self.resume_operation(apply=True)

        self.prepare.assert_not_called()


    def test_resume_preserves_receipt(self):

        self.create_existing_receipt()

        original = self.receipt.read_bytes()

        self.resume_operation(apply=True)

        self.assertEqual(
            self.receipt.read_bytes(),
            original
        )


    def test_resume_missing_receipt_rejected(self):

        with self.assertRaises(ConfigurationError):

            self.resume_operation(apply=True)

        self.resume.assert_not_called()


    def test_resume_invalid_receipt_rejected(self):

        self.receipt.write_text(
            '{"receipt_schema_version":99}',
            encoding="utf-8"
        )

        with self.assertRaises(ConfigurationError):

            self.resume_operation(apply=True)

        self.resume.assert_not_called()


    def test_prepare_reports_new_commit_metadata(self):

        result = self.prepare_operation()

        self.assertIs(
            result["local_commit_created"],
            True
        )

        self.assertIs(
            result["submission_branch_created"],
            True
        )

        self.assertIs(
            result["reused_existing_commit"],
            False
        )


    def test_prepare_reports_reused_commit_metadata(self):

        self.prepared.update({
            "local_commit_created": False,
            "submission_branch_created": False,
            "reused_existing_commit": True
        })

        with patch(
            "scripts.configuration_recovery_cli."
            "prepare_configuration_commit",
            return_value=self.prepared
        ):

            result = self.prepare_operation()

        self.assertIs(
            result["local_commit_created"],
            False
        )

        self.assertIs(
            result["submission_branch_created"],
            False
        )

        self.assertIs(
            result["reused_existing_commit"],
            True
        )

        self.assertIs(result["pushed"], False)

        self.assertIs(
            result["pull_request_created"],
            False
        )



    def test_lock_symlink_rejected(self):
        target = self.directory / "target"
        target.write_text("preserve", encoding="utf-8")
        self.lock.symlink_to(target)
        with self.assertRaises(ConfigurationRecoveryCLIError):
            self.prepare_operation()
        self.assertEqual(target.read_text(encoding="utf-8"), "preserve")
        self.preview.assert_not_called()

    def test_lock_held_during_receipt_publication(self):
        def publish(prepared, destination):
            with self.assertRaises(ConfigurationRecoveryCLIError):
                with receipt_destination_lock(destination):
                    self.fail("Reservation was not held")
            return save_receipt(prepared, destination)

        with patch(f"{MODULE}.save_receipt", side_effect=publish):
            self.prepare_operation()
        self.assert_lock_available()

    def test_process_termination_releases_reservation(self):
        child = subprocess.Popen(
            [sys.executable, "-c",
             "import sys; from scripts.configuration_recovery_cli import "
             "receipt_destination_lock; "
             "\nwith receipt_destination_lock(sys.argv[1]): "
             "\n print('READY', flush=True)\n sys.stdin.readline()",
             str(self.receipt)],
            cwd=Path(__file__).resolve().parents[1],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True,
        )
        try:
            ready, _, _ = select.select([child.stdout], [], [], 10)
            self.assertTrue(ready, "Child did not acquire reservation")
            self.assertEqual(child.stdout.readline().strip(), "READY")
            with self.assertRaises(ConfigurationRecoveryCLIError):
                self.prepare_operation()
            self.prepare.assert_not_called()
            child.kill()
            child.communicate(timeout=10)
            self.assert_lock_available()
            self.prepare_operation()
            self.assertTrue(self.receipt.is_file())
        finally:
            if child.poll() is None:
                child.kill()
            child.communicate(timeout=10)

    def test_independent_destination_locks(self):
        with receipt_destination_lock(self.receipt):
            with receipt_destination_lock(self.directory / "other.json"):
                pass


if __name__ == "__main__":

    unittest.main()
