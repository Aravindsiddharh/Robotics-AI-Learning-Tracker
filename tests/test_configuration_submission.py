
import copy
import unittest

from unittest.mock import patch

from scripts.configuration import (
    ConfigurationConflictError,
    create_submission_package,
    inspect_submission
)

from scripts.configuration_git import (
    ConfigurationTransportError,
    GitHubAuthenticationError,
    submit_configuration,
    format_configuration_submission_result
)


MODULE = "scripts.configuration_git"


class TestConfigurationSubmission(unittest.TestCase):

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

        self.proposed = copy.deepcopy(self.original)

        self.proposed["tracks"][0]["minutes"] = 90

        self.submission = create_submission_package(
            self.original,
            self.proposed
        )

        self.original_submission = copy.deepcopy(
            self.submission
        )

        self.branch = (
            "configuration/update-"
            "20261130-120000-abcdef123456"
        )

        self.preview = {
            "repository":
                "Aravindsiddharh/Robotics-AI-Learning-Tracker",

            "username": "test-user",

            "base_branch": "main",

            "base_commit": "a" * 40,

            "base_fingerprint":
                self.submission["base_fingerprint"],

            "proposed_fingerprint":
                self.submission["proposed_fingerprint"],

            "inspection": inspect_submission(
                self.submission,
                self.original
            ),

            "preview": True,

            "local_commit_created": False,

            "submission_branch_created": False,

            "pushed": False,

            "pull_request_created": False
        }

        self.prepared = {
            "base_commit": "a" * 40,
            "submission_branch": self.branch,
            "commit": "b" * 40,
            "local_commit_created": True,
            "submission_branch_created": True,
            "reused_existing_commit": False,
        }

        self.transport = {
            "pushed": True,
            "pull_request_created": True,
            "pull_request": {
                "number": 1,
                "url": "https://example.com/test-pr/1",
                "state": "OPEN",
                "isDraft": True
            }
        }


    def test_default_preview(self):

        with patch(
            f"{MODULE}.preview_configuration_submission",
            return_value=copy.deepcopy(self.preview)
        ):

            result = submit_configuration(
                self.submission
            )

        self.assertTrue(result["preview"])


    def test_preview_does_not_prepare_commit(self):

        with patch(
            f"{MODULE}.preview_configuration_submission",
            return_value=copy.deepcopy(self.preview)
        ), patch(
            f"{MODULE}.prepare_configuration_commit"
        ) as prepare:

            submit_configuration(self.submission)

            prepare.assert_not_called()


    def test_preview_does_not_submit_transport(self):

        with patch(
            f"{MODULE}.preview_configuration_submission",
            return_value=copy.deepcopy(self.preview)
        ), patch(
            f"{MODULE}.submit_prepared_configuration"
        ) as transport:

            submit_configuration(self.submission)

            transport.assert_not_called()


    def test_explicit_false_remains_preview(self):

        with patch(
            f"{MODULE}.preview_configuration_submission",
            return_value=copy.deepcopy(self.preview)
        ), patch(
            f"{MODULE}.prepare_configuration_commit"
        ) as prepare:

            result = submit_configuration(
                self.submission,
                apply=False
            )

            self.assertTrue(result["preview"])

            prepare.assert_not_called()


    def test_string_authorization_remains_preview(self):

        with patch(
            f"{MODULE}.preview_configuration_submission",
            return_value=copy.deepcopy(self.preview)
        ), patch(
            f"{MODULE}.prepare_configuration_commit"
        ) as prepare:

            result = submit_configuration(
                self.submission,
                apply="yes"
            )

            self.assertTrue(result["preview"])

            prepare.assert_not_called()


    def test_integer_authorization_remains_preview(self):

        with patch(
            f"{MODULE}.preview_configuration_submission",
            return_value=copy.deepcopy(self.preview)
        ), patch(
            f"{MODULE}.prepare_configuration_commit"
        ) as prepare:

            result = submit_configuration(
                self.submission,
                apply=1
            )

            self.assertTrue(result["preview"])

            prepare.assert_not_called()


    def test_explicit_apply_success(self):

        with patch(
            f"{MODULE}.preview_configuration_submission",
            return_value=copy.deepcopy(self.preview)
        ), patch(
            f"{MODULE}.prepare_configuration_commit",
            return_value=copy.deepcopy(self.prepared)
        ) as prepare, patch(
            f"{MODULE}.submit_prepared_configuration",
            return_value=copy.deepcopy(self.transport)
        ) as transport:

            result = submit_configuration(
                self.submission,
                apply=True
            )

            prepare.assert_called_once()

            transport.assert_called_once()

            self.assertIs(
                transport.call_args.kwargs["apply"],
                True
            )

        self.assertFalse(result["preview"])

        self.assertTrue(result["local_commit_created"])

        self.assertTrue(result["pushed"])

        self.assertTrue(result["pull_request_created"])

        self.assertEqual(
            result["submission_branch"],
            self.branch
        )


    def test_authentication_failure_prevents_writes(self):

        with patch(
            f"{MODULE}.preview_configuration_submission",
            side_effect=GitHubAuthenticationError(
                "Authentication failed"
            )
        ), patch(
            f"{MODULE}.prepare_configuration_commit"
        ) as prepare, patch(
            f"{MODULE}.submit_prepared_configuration"
        ) as transport:

            with self.assertRaises(
                GitHubAuthenticationError
            ):

                submit_configuration(
                    self.submission,
                    apply=True
                )

            prepare.assert_not_called()

            transport.assert_not_called()


    def test_stale_configuration_prevents_writes(self):

        with patch(
            f"{MODULE}.preview_configuration_submission",
            side_effect=ConfigurationConflictError(
                "Configuration changed"
            )
        ), patch(
            f"{MODULE}.prepare_configuration_commit"
        ) as prepare, patch(
            f"{MODULE}.submit_prepared_configuration"
        ) as transport:

            with self.assertRaises(
                ConfigurationConflictError
            ):

                submit_configuration(
                    self.submission,
                    apply=True
                )

            prepare.assert_not_called()

            transport.assert_not_called()


    def test_commit_failure_prevents_transport(self):

        with patch(
            f"{MODULE}.preview_configuration_submission",
            return_value=copy.deepcopy(self.preview)
        ), patch(
            f"{MODULE}.prepare_configuration_commit",
            side_effect=ConfigurationTransportError(
                "Commit preparation failed"
            )
        ), patch(
            f"{MODULE}.submit_prepared_configuration"
        ) as transport:

            with self.assertRaises(
                ConfigurationTransportError
            ):

                submit_configuration(
                    self.submission,
                    apply=True
                )

            transport.assert_not_called()


    def test_transport_failure_propagates(self):

        with patch(
            f"{MODULE}.preview_configuration_submission",
            return_value=copy.deepcopy(self.preview)
        ), patch(
            f"{MODULE}.prepare_configuration_commit",
            return_value=copy.deepcopy(self.prepared)
        ), patch(
            f"{MODULE}.submit_prepared_configuration",
            side_effect=ConfigurationTransportError(
                "Transport failed"
            )
        ):

            with self.assertRaises(
                ConfigurationTransportError
            ):

                submit_configuration(
                    self.submission,
                    apply=True
                )


    def test_submission_remains_unchanged(self):

        with patch(
            f"{MODULE}.preview_configuration_submission",
            return_value=copy.deepcopy(self.preview)
        ):

            submit_configuration(self.submission)

        self.assertEqual(
            self.submission,
            self.original_submission
        )


    def test_preview_format_contains_safety_information(self):

        output = format_configuration_submission_result(
            self.preview
        )

        self.assertIn(
            "Submission mode: PREVIEW",
            output
        )

        self.assertIn(
            "GitHub push: No",
            output
        )

        self.assertIn(
            "Pull request created: No",
            output
        )

        self.assertIn(
            "Repository changes: None",
            output
        )


    def test_preview_format_contains_configuration_change(self):

        output = format_configuration_submission_result(
            self.preview
        )

        self.assertIn(
            '"minutes": 60 -> 90',
            output
        )


    def test_applied_result_format(self):

        result = copy.deepcopy(self.preview)

        result.update({
            "preview": False,
            "local_commit_created": True,
            "submission_branch_created": True,
            "reused_existing_commit": False,
            "submission_branch": self.branch,
            "submission_commit": "b" * 40,
            "pushed": True,
            "pull_request_created": True,
            "pull_request": self.transport["pull_request"]
        })

        output = format_configuration_submission_result(
            result
        )

        self.assertIn(
            "Submission mode: APPLIED",
            output
        )

        self.assertIn(
            "Draft pull request created: Yes",
            output
        )

        self.assertIn(
            self.transport["pull_request"]["url"],
            output
        )


    def test_new_submission_reporting(self):

        with patch(
            f"{MODULE}.preview_configuration_submission",
            return_value=copy.deepcopy(self.preview)
        ), patch(
            f"{MODULE}.prepare_configuration_commit",
            return_value=copy.deepcopy(self.prepared)
        ), patch(
            f"{MODULE}.submit_prepared_configuration",
            return_value=copy.deepcopy(self.transport)
        ):

            result = submit_configuration(
                self.submission,
                apply=True
            )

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


    def test_reused_submission_reporting(self):

        prepared = copy.deepcopy(self.prepared)

        prepared.update({
            "local_commit_created": False,
            "submission_branch_created": False,
            "reused_existing_commit": True
        })

        with patch(
            f"{MODULE}.preview_configuration_submission",
            return_value=copy.deepcopy(self.preview)
        ), patch(
            f"{MODULE}.prepare_configuration_commit",
            return_value=prepared
        ), patch(
            f"{MODULE}.submit_prepared_configuration",
            return_value=copy.deepcopy(self.transport)
        ):

            result = submit_configuration(
                self.submission,
                apply=True
            )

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


if __name__ == "__main__":
    unittest.main()
