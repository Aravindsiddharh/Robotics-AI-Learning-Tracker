
import subprocess
import unittest

from unittest.mock import patch

from scripts.configuration_git import (
    GitIntegrationError,
    run_command
)


MODULE = "scripts.configuration_git"


class TestConfigurationSecurity(unittest.TestCase):

    def setUp(self):

        self.patcher = patch(
            f"{MODULE}.subprocess.run"
        )

        self.command = self.patcher.start()

        self.addCleanup(self.patcher.stop)

        self.command.return_value = (
            subprocess.CompletedProcess(
                args=["git", "status"],
                returncode=0,
                stdout="test output",
                stderr=""
            )
        )


    def test_valid_git_command(self):

        result = run_command(
            ["git", "status"]
        )

        self.assertEqual(
            result,
            "test output"
        )


    def test_valid_github_command(self):

        run_command(
            ["gh", "auth", "status"]
        )

        self.command.assert_called_once()


    def test_empty_command_rejected(self):

        with self.assertRaises(
            GitIntegrationError
        ):

            run_command([])

        self.command.assert_not_called()


    def test_string_command_rejected(self):

        with self.assertRaises(
            GitIntegrationError
        ):

            run_command("git status")

        self.command.assert_not_called()


    def test_unsupported_executable_rejected(self):

        with self.assertRaises(
            GitIntegrationError
        ):

            run_command(["bash"])

        self.command.assert_not_called()


    def test_non_string_argument_rejected(self):

        with self.assertRaises(
            GitIntegrationError
        ):

            run_command(["git", 123])

        self.command.assert_not_called()


    def test_null_byte_argument_rejected(self):

        with self.assertRaises(
            GitIntegrationError
        ):

            run_command(
                ["git", "status\0"]
            )

        self.command.assert_not_called()


    def test_invalid_timeout_rejected(self):

        for timeout in (
            0,
            -1,
            601,
            None,
            True,
            "60",
            float("nan"),
            float("inf")
        ):

            with self.subTest(timeout=timeout):

                with self.assertRaises(
                    GitIntegrationError
                ):

                    run_command(
                        ["git", "status"],
                        timeout=timeout
                    )

        self.command.assert_not_called()


    def test_shell_execution_disabled(self):

        run_command(
            ["git", "status"]
        )

        self.assertIs(
            self.command.call_args.kwargs["shell"],
            False
        )


    def test_terminal_input_disabled(self):

        run_command(
            ["git", "status"]
        )

        self.assertEqual(
            self.command.call_args.kwargs["stdin"],
            subprocess.DEVNULL
        )


    def test_git_terminal_prompt_disabled(self):

        run_command(
            ["git", "status"]
        )

        environment = (
            self.command.call_args.kwargs["env"]
        )

        self.assertEqual(
            environment["GIT_TERMINAL_PROMPT"],
            "0"
        )


    def test_github_prompt_disabled(self):

        run_command(
            ["gh", "auth", "status"]
        )

        environment = (
            self.command.call_args.kwargs["env"]
        )

        self.assertEqual(
            environment["GH_PROMPT_DISABLED"],
            "1"
        )


    def test_credential_manager_noninteractive(self):

        run_command(
            ["git", "status"]
        )

        environment = (
            self.command.call_args.kwargs["env"]
        )

        self.assertEqual(
            environment["GCM_INTERACTIVE"],
            "Never"
        )


    def test_strict_utf8_decoding(self):

        run_command(
            ["git", "status"]
        )

        arguments = self.command.call_args.kwargs

        self.assertEqual(
            arguments["encoding"],
            "utf-8"
        )

        self.assertEqual(
            arguments["errors"],
            "strict"
        )


    def test_command_timeout_handled(self):

        self.command.side_effect = (
            subprocess.TimeoutExpired(
                cmd=["git", "status"],
                timeout=60
            )
        )

        with self.assertRaisesRegex(
            GitIntegrationError,
            "Command timed out"
        ):

            run_command(
                ["git", "status"]
            )


    def test_missing_executable_handled(self):

        self.command.side_effect = (
            FileNotFoundError()
        )

        with self.assertRaisesRegex(
            GitIntegrationError,
            "Executable unavailable"
        ):

            run_command(
                ["git", "status"]
            )


    def test_invalid_unicode_handled(self):

        self.command.side_effect = (
            UnicodeDecodeError(
                "utf-8",
                b"\xff",
                0,
                1,
                "invalid byte"
            )
        )

        with self.assertRaisesRegex(
            GitIntegrationError,
            "Invalid command output encoding"
        ):

            run_command(
                ["git", "status"]
            )


    def test_operating_system_error_handled(self):

        self.command.side_effect = OSError(
            "Operating system error"
        )

        with self.assertRaises(
            GitIntegrationError
        ):

            run_command(
                ["git", "status"]
            )


    def test_sensitive_error_output_not_exposed(self):

        self.command.return_value = (
            subprocess.CompletedProcess(
                args=["git", "status"],
                returncode=1,
                stdout="PRIVATE_TEST_STDOUT",
                stderr="PRIVATE_TEST_STDERR"
            )
        )

        with self.assertRaises(
            GitIntegrationError
        ) as context:

            run_command(
                ["git", "status"]
            )

        message = str(context.exception)

        self.assertNotIn(
            "PRIVATE_TEST_STDOUT",
            message
        )

        self.assertNotIn(
            "PRIVATE_TEST_STDERR",
            message
        )

        self.assertIn(
            "exit code 1",
            message
        )


    def test_valid_custom_timeout(self):

        run_command(
            ["git", "status"],
            timeout=120
        )

        self.assertEqual(
            self.command.call_args.kwargs["timeout"],
            120
        )


if __name__ == "__main__":
    unittest.main()
