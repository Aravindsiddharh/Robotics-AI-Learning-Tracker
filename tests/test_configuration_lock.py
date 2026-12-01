
"""
Regression tests for repository-level configuration locks.

Includes filesystem validation, lock contention,
independent processes and process termination recovery.

No GitHub operations are performed.
"""

import os
import select
import stat
import subprocess
import sys
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from scripts.configuration_lock import (
    ConfigurationLockError,
    submission_lock
)


ROOT = Path(__file__).resolve().parents[1]

MODULE = "scripts.configuration_lock"


CHILD_SCRIPT = """
import sys

from scripts.configuration_lock import (
    ConfigurationLockError,
    submission_lock
)

directory = sys.argv[1]
identity = sys.argv[2]
mode = sys.argv[3]

try:

    with submission_lock(directory, identity):

        print("ACQUIRED", flush=True)

        if mode == "hold":

            sys.stdin.readline()

except ConfigurationLockError as exc:

    print(str(exc), flush=True)

    sys.exit(3)
"""


class ConfigurationLockTests(unittest.TestCase):

    def setUp(self):

        temporary = tempfile.TemporaryDirectory()

        self.addCleanup(temporary.cleanup)

        self.directory = Path(temporary.name)

        self.identity = "a" * 64

        self.other_identity = "b" * 64

        self.lock_directory = (
            self.directory / "configuration-locks"
        )

        self.lock_path = (
            self.lock_directory
            / f"{self.identity}.lock"
        )


    def acquire(self, identity=None):

        return submission_lock(
            self.directory,
            self.identity
            if identity is None
            else identity
        )


    def run_child(self, identity):

        return subprocess.run(
            [
                sys.executable,
                "-c",
                CHILD_SCRIPT,
                str(self.directory),
                identity,
                "once"
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=10
        )


    def start_holder(self):

        process = subprocess.Popen(
            [
                sys.executable,
                "-c",
                CHILD_SCRIPT,
                str(self.directory),
                self.identity,
                "hold"
            ],
            cwd=ROOT,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )

        self.addCleanup(
            self.cleanup_process,
            process
        )

        ready, _, _ = select.select(
            [process.stdout],
            [],
            [],
            10
        )

        self.assertTrue(
            ready,
            "Child process did not acquire lock"
        )

        self.assertEqual(
            process.stdout.readline().strip(),
            "ACQUIRED"
        )

        return process


    @staticmethod
    def cleanup_process(process):

        if process.poll() is None:

            process.kill()

        process.communicate(timeout=10)


    # ======================================================
    # Lock lifecycle
    # ======================================================

    def test_lock_acquisition(self):

        with self.acquire() as path:

            self.assertEqual(
                path,
                self.lock_path
            )

            self.assertTrue(path.is_file())


    def test_lock_directory_created(self):

        with self.acquire():

            self.assertTrue(
                self.lock_directory.is_dir()
            )


    def test_lock_file_permissions(self):

        with self.acquire() as path:

            permissions = stat.S_IMODE(
                path.stat().st_mode
            )

            self.assertEqual(
                permissions,
                0o600
            )


    def test_lock_directory_permissions(self):

        with self.acquire():

            permissions = stat.S_IMODE(
                self.lock_directory.stat().st_mode
            )

            self.assertEqual(
                permissions,
                0o700
            )


    def test_same_identity_contention(self):

        with self.acquire():

            with self.assertRaisesRegex(
                ConfigurationLockError,
                "Another operation"
            ):

                with self.acquire():

                    self.fail(
                        "Duplicate lock acquired"
                    )


    def test_different_identity_allowed(self):

        with self.acquire():

            with self.acquire(
                self.other_identity
            ) as path:

                self.assertTrue(
                    path.is_file()
                )


    def test_lock_file_preserved(self):

        with self.acquire():

            pass

        self.assertTrue(
            self.lock_path.is_file()
        )


    def test_reacquisition_after_release(self):

        with self.acquire():

            pass

        with self.acquire():

            pass


    def test_lock_inode_preserved(self):

        with self.acquire() as path:

            first = path.stat().st_ino

        with self.acquire() as path:

            second = path.stat().st_ino

        self.assertEqual(first, second)


    def test_exception_propagated(self):

        with self.assertRaisesRegex(
            RuntimeError,
            "Simulated failure"
        ):

            with self.acquire():

                raise RuntimeError(
                    "Simulated failure"
                )


    def test_lock_released_after_exception(self):

        try:

            with self.acquire():

                raise RuntimeError(
                    "Simulated failure"
                )

        except RuntimeError:

            pass

        with self.acquire():

            pass


    # ======================================================
    # Input and filesystem validation
    # ======================================================

    def test_invalid_identity_rejected(self):

        invalid = [
            "",
            "../invalid",
            "a" * 63,
            "a" * 65,
            "g" * 64,
            "A" * 64,
            123,
            None
        ]

        for identity in invalid:

            with self.subTest(identity=identity):

                with self.assertRaises(
                    ConfigurationLockError
                ):

                    with submission_lock(
                        self.directory,
                        identity
                    ):

                        self.fail(
                            "Invalid identity accepted"
                        )


    def test_missing_common_directory(self):

        with self.assertRaisesRegex(
            ConfigurationLockError,
            "Git common directory does not exist"
        ):

            with submission_lock(
                self.directory / "missing",
                self.identity
            ):

                self.fail(
                    "Missing directory accepted"
                )


    def test_common_directory_is_file(self):

        destination = (
            self.directory / "not-directory"
        )

        destination.touch()

        with self.assertRaises(
            ConfigurationLockError
        ):

            with submission_lock(
                destination,
                self.identity
            ):

                self.fail(
                    "File accepted as directory"
                )


    def test_symlink_lock_directory_rejected(self):

        destination = (
            self.directory / "other-directory"
        )

        destination.mkdir()

        self.lock_directory.symlink_to(
            destination,
            target_is_directory=True
        )

        with self.assertRaisesRegex(
            ConfigurationLockError,
            "Invalid submission lock directory"
        ):

            with self.acquire():

                self.fail(
                    "Symlink directory accepted"
                )


    def test_symlink_lock_file_rejected(self):

        self.lock_directory.mkdir()

        destination = (
            self.directory / "protected.txt"
        )

        destination.write_text(
            "preserve this content",
            encoding="utf-8"
        )

        self.lock_path.symlink_to(destination)

        with self.assertRaisesRegex(
            ConfigurationLockError,
            "Unable to open submission lock"
        ):

            with self.acquire():

                self.fail(
                    "Symlink lock accepted"
                )

        self.assertEqual(
            destination.read_text(
                encoding="utf-8"
            ),
            "preserve this content"
        )


    def test_unsupported_platform_rejected(self):

        with patch(
            f"{MODULE}.fcntl",
            None
        ):

            with self.assertRaisesRegex(
                ConfigurationLockError,
                "not supported"
            ):

                with self.acquire():

                    self.fail(
                        "Unsupported lock acquired"
                    )


    def test_open_failure_reported(self):

        with patch(
            f"{MODULE}.os.open",
            side_effect=PermissionError(
                "Simulated permission failure"
            )
        ):

            with self.assertRaisesRegex(
                ConfigurationLockError,
                "Unable to open submission lock"
            ):

                with self.acquire():

                    self.fail(
                        "Lock unexpectedly acquired"
                    )


    def test_flock_failure_reported(self):

        with patch(
            f"{MODULE}.fcntl.flock",
            side_effect=OSError(
                "Simulated locking failure"
            )
        ):

            with self.assertRaisesRegex(
                ConfigurationLockError,
                "Unable to acquire submission lock"
            ):

                with self.acquire():

                    self.fail(
                        "Lock unexpectedly acquired"
                    )


    # ======================================================
    # Actual inter-process concurrency
    # ======================================================

    def test_child_process_rejected_while_locked(self):

        with self.acquire():

            result = self.run_child(
                self.identity
            )

            self.assertEqual(
                result.returncode,
                3,
                result.stderr
            )

            self.assertIn(
                "Another operation",
                result.stdout
            )


    def test_child_process_independent_identity(self):

        with self.acquire():

            result = self.run_child(
                self.other_identity
            )

            self.assertEqual(
                result.returncode,
                0,
                result.stderr
            )

            self.assertIn(
                "ACQUIRED",
                result.stdout
            )


    def test_parent_rejected_while_child_holds_lock(self):

        self.start_holder()

        with self.assertRaisesRegex(
            ConfigurationLockError,
            "Another operation"
        ):

            with self.acquire():

                self.fail(
                    "Parent acquired occupied lock"
                )


    def test_lock_released_after_normal_process_exit(self):

        process = self.start_holder()

        process.communicate(
            input="\n",
            timeout=10
        )

        self.assertEqual(
            process.returncode,
            0
        )

        with self.acquire():

            pass


    def test_lock_released_after_process_termination(self):

        process = self.start_holder()

        process.terminate()

        process.communicate(timeout=10)

        self.assertIsNotNone(
            process.returncode
        )

        with self.acquire():

            pass


    def test_lock_released_after_sigkill(self):

        process = self.start_holder()

        process.kill()

        process.communicate(timeout=10)

        self.assertIsNotNone(
            process.returncode
        )

        self.assertTrue(
            self.lock_path.exists()
        )

        with self.acquire():

            pass


if __name__ == "__main__":

    unittest.main()
