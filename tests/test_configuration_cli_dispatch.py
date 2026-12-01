
"""
Regression tests for configuration CLI command dispatch.

Verify argument parsing, command delegation, JSON output,
receipt requirements and explicit write authorization.

No real GitHub operations are permitted.
"""

import contextlib
import io
import json
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

from scripts.configuration import (
    ConfigurationError,
    main
)


CONFIGURATION_MODULE = "scripts.configuration"

GIT_MODULE = "scripts.configuration_git"

RECOVERY_MODULE = "scripts.configuration_recovery_cli"


class ConfigurationCLIDispatchTests(unittest.TestCase):

    def setUp(self):

        temporary = tempfile.TemporaryDirectory()

        self.addCleanup(temporary.cleanup)

        self.directory = Path(temporary.name)

        self.submission_path = str(
            self.directory / "submission.json"
        )

        self.receipt_path = str(
            self.directory / "receipt.json"
        )

        self.submission = {
            "schema_version": 1,
            "target": "config/learning.json"
        }

        self.load = self.start_patch(
            f"{CONFIGURATION_MODULE}.load_submission",
            return_value=self.submission
        )

        self.submit = self.start_patch(
            f"{GIT_MODULE}.submit_configuration",
            return_value={"preview": True}
        )

        self.prepare = self.start_patch(
            f"{RECOVERY_MODULE}.prepare_submission_receipt",
            return_value={
                "operation": "prepare",
                "pushed": False
            }
        )

        self.recover = self.start_patch(
            f"{RECOVERY_MODULE}.recover_submission_receipt",
            return_value={
                "state": "local_only",
                "can_resume": True
            }
        )

        self.resume = self.start_patch(
            f"{RECOVERY_MODULE}.resume_submission_receipt",
            return_value={
                "preview": True,
                "resumed": False
            }
        )

        self.command = self.start_patch(
            f"{GIT_MODULE}.run_command",
            side_effect=AssertionError(
                "Unexpected external command"
            )
        )


    def start_patch(self, target, **kwargs):

        patcher = patch(target, **kwargs)

        mocked = patcher.start()

        self.addCleanup(patcher.stop)

        return mocked


    def execute(self, arguments):

        stdout = io.StringIO()

        stderr = io.StringIO()

        with contextlib.redirect_stdout(stdout):

            with contextlib.redirect_stderr(stderr):

                try:

                    code = main(arguments)

                except SystemExit as exc:

                    code = exc.code

        return (
            code,
            stdout.getvalue(),
            stderr.getvalue()
        )


    def recovery_arguments(self, command, *extra):

        return [
            command,
            self.submission_path,
            "--receipt",
            self.receipt_path,
            *extra
        ]


    # ======================================================
    # Existing submit command
    # ======================================================

    def test_submit_defaults_to_preview(self):

        code, stdout, stderr = self.execute([
            "submit",
            self.submission_path,
            "--json"
        ])

        self.assertEqual(code, 0, stderr)

        self.submit.assert_called_once_with(
            self.submission,
            apply=False
        )

        self.assertTrue(
            json.loads(stdout)["preview"]
        )


    def test_legacy_apply_is_rejected(self):

        code, stdout, stderr = self.execute([
            "submit",
            self.submission_path,
            "--apply"
        ])

        self.assertEqual(code, 1)

        self.assertIn(
            "Direct submit --apply is disabled",
            stderr
        )


    def test_legacy_apply_rejected_before_loading(self):

        self.execute([
            "submit",
            self.submission_path,
            "--apply"
        ])

        self.load.assert_not_called()

        self.submit.assert_not_called()

        self.prepare.assert_not_called()

        self.resume.assert_not_called()


    # ======================================================
    # Prepare command
    # ======================================================

    def test_prepare_dispatch(self):

        code, stdout, stderr = self.execute(
            self.recovery_arguments(
                "prepare",
                "--json"
            )
        )

        self.assertEqual(code, 0, stderr)

        self.prepare.assert_called_once_with(
            self.submission,
            self.receipt_path
        )


    def test_prepare_json_output(self):

        code, stdout, stderr = self.execute(
            self.recovery_arguments(
                "prepare",
                "--json"
            )
        )

        self.assertEqual(code, 0, stderr)

        result = json.loads(stdout)

        self.assertEqual(
            result["operation"],
            "prepare"
        )

        self.assertFalse(result["pushed"])


    def test_prepare_requires_receipt(self):

        code, stdout, stderr = self.execute([
            "prepare",
            self.submission_path
        ])

        self.assertEqual(code, 2)

        self.assertIn("--receipt", stderr)

        self.prepare.assert_not_called()


    def test_prepare_rejects_apply(self):

        code, stdout, stderr = self.execute(
            self.recovery_arguments(
                "prepare",
                "--apply"
            )
        )

        self.assertEqual(code, 2)

        self.prepare.assert_not_called()


    # ======================================================
    # Recover command
    # ======================================================

    def test_recover_dispatch(self):

        code, stdout, stderr = self.execute(
            self.recovery_arguments(
                "recover",
                "--json"
            )
        )

        self.assertEqual(code, 0, stderr)

        self.recover.assert_called_once_with(
            self.submission,
            self.receipt_path
        )


    def test_recover_json_output(self):

        code, stdout, stderr = self.execute(
            self.recovery_arguments(
                "recover",
                "--json"
            )
        )

        self.assertEqual(code, 0, stderr)

        result = json.loads(stdout)

        self.assertEqual(
            result["state"],
            "local_only"
        )

        self.assertTrue(result["can_resume"])


    def test_recover_requires_receipt(self):

        code, stdout, stderr = self.execute([
            "recover",
            self.submission_path
        ])

        self.assertEqual(code, 2)

        self.recover.assert_not_called()


    def test_recover_rejects_apply(self):

        code, stdout, stderr = self.execute(
            self.recovery_arguments(
                "recover",
                "--apply"
            )
        )

        self.assertEqual(code, 2)

        self.recover.assert_not_called()


    # ======================================================
    # Resume command
    # ======================================================

    def test_resume_defaults_to_preview(self):

        code, stdout, stderr = self.execute(
            self.recovery_arguments(
                "resume",
                "--json"
            )
        )

        self.assertEqual(code, 0, stderr)

        self.resume.assert_called_once_with(
            self.submission,
            self.receipt_path,
            apply=False
        )


    def test_resume_explicit_apply(self):

        code, stdout, stderr = self.execute(
            self.recovery_arguments(
                "resume",
                "--apply",
                "--json"
            )
        )

        self.assertEqual(code, 0, stderr)

        self.resume.assert_called_once_with(
            self.submission,
            self.receipt_path,
            apply=True
        )


    def test_resume_requires_receipt(self):

        code, stdout, stderr = self.execute([
            "resume",
            self.submission_path,
            "--apply"
        ])

        self.assertEqual(code, 2)

        self.resume.assert_not_called()


    def test_resume_does_not_prepare(self):

        self.execute(
            self.recovery_arguments(
                "resume",
                "--apply",
                "--json"
            )
        )

        self.prepare.assert_not_called()

        self.submit.assert_not_called()


    # ======================================================
    # Error handling and output
    # ======================================================

    def test_submission_loading_failure(self):

        self.load.side_effect = ConfigurationError(
            "Invalid submission package"
        )

        code, stdout, stderr = self.execute(
            self.recovery_arguments("prepare")
        )

        self.assertEqual(code, 1)

        self.assertIn(
            "Invalid submission package",
            stderr
        )

        self.prepare.assert_not_called()


    def test_prepare_error_reported(self):

        self.prepare.side_effect = ConfigurationError(
            "Receipt already exists"
        )

        code, stdout, stderr = self.execute(
            self.recovery_arguments("prepare")
        )

        self.assertEqual(code, 1)

        self.assertIn(
            "Receipt already exists",
            stderr
        )


    def test_recover_error_reported(self):

        self.recover.side_effect = ConfigurationError(
            "Invalid receipt"
        )

        code, stdout, stderr = self.execute(
            self.recovery_arguments("recover")
        )

        self.assertEqual(code, 1)

        self.assertIn(
            "Invalid receipt",
            stderr
        )


    def test_resume_error_reported(self):

        self.resume.side_effect = ConfigurationError(
            "Submission requires manual review"
        )

        code, stdout, stderr = self.execute(
            self.recovery_arguments(
                "resume",
                "--apply"
            )
        )

        self.assertEqual(code, 1)

        self.assertIn(
            "Submission requires manual review",
            stderr
        )


    def test_human_readable_output(self):

        code, stdout, stderr = self.execute(
            self.recovery_arguments("recover")
        )

        self.assertEqual(code, 0, stderr)

        self.assertIn(
            "Configuration operation: recover",
            stdout
        )


if __name__ == "__main__":

    unittest.main()
