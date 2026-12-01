
"""
Atomic configuration receipt persistence tests.

Verifies publication integrity, concurrent writers,
interrupted processes and synchronization failures.

All operations use temporary local directories.
"""

import copy
import json
import os
import select
import stat
import subprocess
import sys
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from scripts.configuration_receipt import (
    create_receipt,
    load_receipt,
    save_receipt
)


ROOT = Path(__file__).resolve().parents[1]

MODULE = "scripts.configuration_receipt"


CHILD_SCRIPT = """
import json
import os
import sys

from unittest.mock import patch

from scripts.configuration_receipt import save_receipt

prepared = json.loads(sys.argv[1])
destination = sys.argv[2]
mode = sys.argv[3]

original_link = os.link

def controlled_publication(source, target):

    if mode == "before":

        print("READY", flush=True)

        sys.stdin.readline()

    result = original_link(source, target)

    if mode == "after":

        print("READY", flush=True)

        sys.stdin.readline()

    return result

try:

    with patch(
        "scripts.configuration_receipt.os.link",
        side_effect=controlled_publication
    ):

        save_receipt(prepared, destination)

    print("SAVED", flush=True)

except FileExistsError:

    print("EXISTS", flush=True)

    sys.exit(3)
"""


class ConfigurationReceiptAtomicTests(
    unittest.TestCase
):

    def setUp(self):

        temporary = tempfile.TemporaryDirectory()

        self.addCleanup(temporary.cleanup)

        self.directory = Path(temporary.name)

        self.destination = (
            self.directory / "receipt.json"
        )

        self.prepared = {
            "repository":
                "Aravindsiddharh/Robotics-AI-Learning-Tracker",
            "base_branch": "main",
            "base_commit": "a" * 40,
            "submission_branch":
                "configuration/submission-" + "b" * 64,
            "commit": "c" * 40,
            "base_fingerprint": "d" * 64,
            "proposed_fingerprint": "e" * 64,
            "changed_files": [
                "config/learning.json"
            ]
        }

        self.original = copy.deepcopy(
            self.prepared
        )


    def temporary_files(self):

        return list(
            self.directory.glob(
                ".configuration-receipt-*.tmp"
            )
        )


    def start_child(self, mode, prepared=None):

        package = (
            self.prepared
            if prepared is None
            else prepared
        )

        process = subprocess.Popen(
            [
                sys.executable,
                "-c",
                CHILD_SCRIPT,
                json.dumps(package),
                str(self.destination),
                mode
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

        return process


    @staticmethod
    def cleanup_process(process):

        if process.poll() is None:

            process.kill()

        process.communicate(timeout=10)


    def wait_until_ready(self, process):

        ready, _, _ = select.select(
            [process.stdout],
            [],
            [],
            10
        )

        self.assertTrue(
            ready,
            "Child process did not reach publication"
        )

        self.assertEqual(
            process.stdout.readline().strip(),
            "READY"
        )


    # ======================================================
    # Atomic publication
    # ======================================================

    def test_final_receipt_absent_before_publication(self):

        original_link = os.link

        def publish(source, destination):

            self.assertFalse(
                os.path.lexists(destination)
            )

            return original_link(
                source,
                destination
            )

        with patch(
            f"{MODULE}.os.link",
            side_effect=publish
        ):

            save_receipt(
                self.prepared,
                self.destination
            )


    def test_complete_content_before_publication(self):

        original_link = os.link

        def publish(source, destination):

            self.assertEqual(
                load_receipt(source),
                self.prepared
            )

            return original_link(
                source,
                destination
            )

        with patch(
            f"{MODULE}.os.link",
            side_effect=publish
        ):

            save_receipt(
                self.prepared,
                self.destination
            )


    def test_temporary_file_has_private_permissions(self):

        original_link = os.link

        def publish(source, destination):

            self.assertEqual(
                stat.S_IMODE(
                    Path(source).stat().st_mode
                ),
                0o600
            )

            return original_link(
                source,
                destination
            )

        with patch(
            f"{MODULE}.os.link",
            side_effect=publish
        ):

            save_receipt(
                self.prepared,
                self.destination
            )


    def test_final_receipt_matches_expected(self):

        save_receipt(
            self.prepared,
            self.destination
        )

        self.assertEqual(
            load_receipt(self.destination),
            self.prepared
        )


    def test_temporary_file_removed_after_success(self):

        save_receipt(
            self.prepared,
            self.destination
        )

        self.assertEqual(
            self.temporary_files(),
            []
        )


    def test_atomic_save_preserves_input(self):

        save_receipt(
            self.prepared,
            self.destination
        )

        self.assertEqual(
            self.prepared,
            self.original
        )


    # ======================================================
    # Synchronization and publication failures
    # ======================================================

    def test_file_sync_occurs_before_publication(self):

        events = []

        original_fsync = os.fsync

        original_link = os.link

        def sync(descriptor):

            if stat.S_ISDIR(
                os.fstat(descriptor).st_mode
            ):

                events.append("directory_sync")

            else:

                events.append("file_sync")

            return original_fsync(descriptor)

        def publish(source, destination):

            events.append("publish")

            return original_link(
                source,
                destination
            )

        with patch(
            f"{MODULE}.os.fsync",
            side_effect=sync
        ), patch(
            f"{MODULE}.os.link",
            side_effect=publish
        ):

            save_receipt(
                self.prepared,
                self.destination
            )

        self.assertEqual(
            events,
            [
                "file_sync",
                "publish",
                "directory_sync"
            ]
        )


    def test_file_sync_failure_prevents_publication(self):

        with patch(
            f"{MODULE}.os.fsync",
            side_effect=OSError(
                "Simulated file synchronization failure"
            )
        ), patch(
            f"{MODULE}.os.link"
        ) as publish:

            with self.assertRaises(OSError):

                save_receipt(
                    self.prepared,
                    self.destination
                )

            publish.assert_not_called()

        self.assertFalse(
            self.destination.exists()
        )

        self.assertEqual(
            self.temporary_files(),
            []
        )


    def test_link_failure_removes_temporary_file(self):

        with patch(
            f"{MODULE}.os.link",
            side_effect=OSError(
                "Simulated publication failure"
            )
        ):

            with self.assertRaises(OSError):

                save_receipt(
                    self.prepared,
                    self.destination
                )

        self.assertFalse(
            self.destination.exists()
        )

        self.assertEqual(
            self.temporary_files(),
            []
        )


    def test_directory_sync_failure_preserves_receipt(self):

        original_fsync = os.fsync

        def sync(descriptor):

            if stat.S_ISDIR(
                os.fstat(descriptor).st_mode
            ):

                raise OSError(
                    "Simulated directory sync failure"
                )

            return original_fsync(descriptor)

        with patch(
            f"{MODULE}.os.fsync",
            side_effect=sync
        ):

            with self.assertRaisesRegex(
                OSError,
                "Simulated directory sync failure"
            ):

                save_receipt(
                    self.prepared,
                    self.destination
                )

        self.assertEqual(
            load_receipt(self.destination),
            self.prepared
        )

        self.assertEqual(
            self.temporary_files(),
            []
        )


    def test_destination_created_during_publication(self):

        original_link = os.link

        def publish(source, destination):

            Path(destination).write_text(
                "existing content",
                encoding="utf-8"
            )

            return original_link(
                source,
                destination
            )

        with patch(
            f"{MODULE}.os.link",
            side_effect=publish
        ):

            with self.assertRaises(FileExistsError):

                save_receipt(
                    self.prepared,
                    self.destination
                )

        self.assertEqual(
            self.destination.read_text(
                encoding="utf-8"
            ),
            "existing content"
        )

        self.assertEqual(
            self.temporary_files(),
            []
        )


    # ======================================================
    # Actual independent process verification
    # ======================================================

    def test_process_killed_before_publication(self):

        process = self.start_child("before")

        self.wait_until_ready(process)

        self.assertFalse(
            self.destination.exists()
        )

        process.kill()

        process.communicate(timeout=10)

        self.assertFalse(
            self.destination.exists()
        )


    def test_process_killed_after_publication(self):

        process = self.start_child("after")

        self.wait_until_ready(process)

        process.kill()

        process.communicate(timeout=10)

        self.assertEqual(
            load_receipt(self.destination),
            self.prepared
        )


    def test_retry_after_interrupted_publication(self):

        process = self.start_child("before")

        self.wait_until_ready(process)

        process.kill()

        process.communicate(timeout=10)

        save_receipt(
            self.prepared,
            self.destination
        )

        self.assertEqual(
            load_receipt(self.destination),
            self.prepared
        )


    def test_concurrent_writers_do_not_overwrite(self):

        first = self.start_child("before")

        second = self.start_child("before")

        self.wait_until_ready(first)

        self.wait_until_ready(second)

        first.communicate(
            input="\n",
            timeout=10
        )

        second.communicate(
            input="\n",
            timeout=10
        )

        self.assertEqual(
            first.returncode,
            0
        )

        self.assertEqual(
            second.returncode,
            3
        )

        self.assertEqual(
            load_receipt(self.destination),
            self.prepared
        )

        self.assertEqual(
            self.temporary_files(),
            []
        )


    def test_concurrent_different_receipts_preserve_winner(self):

        alternative = copy.deepcopy(
            self.prepared
        )

        alternative["commit"] = "f" * 40

        alternative["proposed_fingerprint"] = (
            "1" * 64
        )

        first = self.start_child("before")

        second = self.start_child(
            "before",
            prepared=alternative
        )

        self.wait_until_ready(first)

        self.wait_until_ready(second)

        second.communicate(
            input="\n",
            timeout=10
        )

        first.communicate(
            input="\n",
            timeout=10
        )

        self.assertEqual(
            second.returncode,
            0
        )

        self.assertEqual(
            first.returncode,
            3
        )

        self.assertEqual(
            load_receipt(self.destination),
            alternative
        )


if __name__ == "__main__":

    unittest.main()
