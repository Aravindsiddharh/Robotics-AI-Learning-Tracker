
"""
Regression tests for configuration backend import compatibility.

Verify that package-relative and standalone execution modes
expose the dependencies required by configuration submission.
"""

import os
import subprocess
import sys
import unittest

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

REQUIRED_IMPORTS = (
    "ConfigurationError",
    "ConfigurationConflictError",
    "CONFIGURATION_TARGET",
    "canonical_stringify",
    "reject_duplicate_keys",
    "reject_invalid_constant",
    "configuration_fingerprint",
    "inspect_submission",
    "load_configuration",
    "serialize_configuration",
    "verify_submission_against_base",
    "validate_config"
)


class ConfigurationImportTests(unittest.TestCase):

    def run_python(self, arguments, cwd=ROOT):

        environment = os.environ.copy()

        environment.pop("PYTHONPATH", None)

        result = subprocess.run(
            [sys.executable, *arguments],
            cwd=cwd,
            env=environment,
            capture_output=True,
            text=True,
            timeout=30,
            check=False
        )

        self.assertEqual(
            result.returncode,
            0,
            msg=result.stdout + "\n" + result.stderr
        )

        return result.stdout


    def test_package_relative_imports(self):

        source = f"""
from scripts import configuration_git as backend

for name in {REQUIRED_IMPORTS!r}:
    assert hasattr(backend, name), name
"""

        self.run_python(
            ["-c", source]
        )


    def test_standalone_imports(self):

        source = f"""
import configuration_git as backend

for name in {REQUIRED_IMPORTS!r}:
    assert hasattr(backend, name), name
"""

        self.run_python(
            ["-c", source],
            cwd=ROOT / "scripts"
        )


    def test_package_cli_submit_help(self):

        output = self.run_python([
            "-m",
            "scripts.configuration",
            "submit",
            "--help"
        ])

        self.assertIn("--apply", output)

        self.assertIn("--json", output)


    def test_standalone_cli_submit_help(self):

        output = self.run_python([
            str(ROOT / "scripts" / "configuration.py"),
            "submit",
            "--help"
        ])

        self.assertIn("--apply", output)

        self.assertIn("--json", output)


if __name__ == "__main__":

    unittest.main()
