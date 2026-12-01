import copy
import json
import subprocess
import unittest

from pathlib import Path

from scripts.configuration import (
    ConfigurationError,
    ConfigurationConflictError,
    SubmissionValidationError,
    canonical_stringify,
    serialize_configuration,
    configuration_fingerprint,
    sha256,
    create_submission_package,
    verify_submission_integrity,
    verify_submission_against_base,
    serialize_submission_package
)


ROOT = Path(__file__).resolve().parents[1]
BRIDGE = ROOT / "web" / "tests" / "configuration-bridge.mjs"


class TestConfigurationCompatibility(unittest.TestCase):

    def setUp(self):

        self.original = {
            "start_date": "2026-12-01",
            "timezone": "Asia/Kolkata",
            "tracks": [
                {
                    "id": "ml",
                    "name": "Machine Learning",
                    "status": "active",
                    "minutes": 60,
                    "keywords": [
                        "machine learning",
                        "regression"
                    ]
                },
                {
                    "id": "fleet",
                    "name": "Multi-robot fleet",
                    "status": "active",
                    "minutes": 90
                },
                {
                    "id": "dl",
                    "name": "Deep Learning",
                    "status": "blocked",
                    "prerequisite": "ml",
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


    def javascript(self, operation, expect_error=False, **data):

        request = {
            "operation": operation,
            **data
        }

        try:
            process = subprocess.run(
                ["node", str(BRIDGE)],
                input=json.dumps(
                    request,
                    ensure_ascii=True,
                    allow_nan=False
                ),
                cwd=ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=30,
                check=False
            )

        except FileNotFoundError:
            self.fail(
                "Node.js is required for compatibility testing"
            )

        try:
            response = json.loads(process.stdout)

        except ValueError:
            self.fail(
                "Invalid JavaScript bridge response:\n"
                + process.stderr
            )

        if expect_error:

            self.assertNotEqual(process.returncode, 0)

            self.assertIs(response["success"], False)

            return response["error"]

        self.assertEqual(
            process.returncode,
            0,
            response.get("error", process.stderr)
        )

        self.assertIs(response["success"], True)

        return response["result"]


    def assert_canonical_match(self, value):

        self.assertEqual(
            canonical_stringify(value),
            self.javascript("canonical", value=value)
        )


    # ======================================================
    # Canonical serialization compatibility
    # ======================================================

    def test_basic_object_serialization(self):

        self.assert_canonical_match({
            "z": 1,
            "a": 2,
            "m": 3
        })


    def test_nested_object_serialization(self):

        self.assert_canonical_match({
            "z": {"b": 2, "a": 1},
            "a": [
                {"y": 1, "x": 2},
                None,
                True,
                False
            ]
        })


    def test_array_order_compatibility(self):

        self.assert_canonical_match([
            3, 1, 2, "robotics"
        ])


    def test_numeric_property_name_ordering(self):

        self.assert_canonical_match({
            "10": "ten",
            "2": "two",
            "1": "one",
            "a": "letter"
        })


    def test_unicode_serialization(self):

        self.assert_canonical_match({
            "tamil": "தமிழ்",
            "japanese": "ロボット",
            "emoji": "🤖",
            "accent": "café"
        })


    def test_utf16_property_ordering(self):

        self.assert_canonical_match({
            "\ue000": 1,
            "\U00010000": 2,
            "a": 3
        })


    def test_control_character_serialization(self):

        self.assert_canonical_match({
            "message": 'Line 1\nLine 2\t"Robot"\\',
            "null_character": "\0"
        })


    def test_safe_integer_boundaries(self):

        maximum = 9007199254740991

        self.assert_canonical_match([
            maximum,
            -maximum,
            0
        ])


    def test_unsafe_integer_rejected_by_both_languages(self):

        value = 9007199254740992

        with self.assertRaises(ConfigurationError):
            canonical_stringify(value)

        self.javascript(
            "canonical",
            expect_error=True,
            value=value
        )


    def test_fractional_number_rejected_by_both_languages(self):

        value = 1.5

        with self.assertRaises(ConfigurationError):
            canonical_stringify(value)

        self.javascript(
            "canonical",
            expect_error=True,
            value=value
        )


    def test_invalid_unicode_rejected_by_both_languages(self):

        value = "\ud800"

        with self.assertRaises(ConfigurationError):
            canonical_stringify(value)

        self.javascript(
            "canonical",
            expect_error=True,
            value=value
        )


    # ======================================================
    # SHA-256 and configuration compatibility
    # ======================================================

    def test_sha256_compatibility(self):

        value = "Robotics — AI 🤖 தமிழ்"

        self.assertEqual(
            sha256(value),
            self.javascript("sha256", value=value)
        )


    def test_configuration_canonical_serialization(self):

        self.assertEqual(
            serialize_configuration(
                self.original,
                pretty=False
            ),
            self.javascript(
                "serialize",
                configuration=self.original,
                pretty=False
            )
        )


    def test_pretty_configuration_semantic_compatibility(self):

        python_text = serialize_configuration(
            self.original,
            pretty=True
        )

        javascript_text = self.javascript(
            "serialize",
            configuration=self.original,
            pretty=True
        )

        self.assertEqual(
            json.loads(python_text),
            json.loads(javascript_text)
        )


    def test_configuration_fingerprint_compatibility(self):

        self.assertEqual(
            configuration_fingerprint(self.original),
            self.javascript(
                "fingerprint",
                configuration=self.original
            )
        )


    def test_modified_configuration_fingerprint(self):

        self.assertEqual(
            configuration_fingerprint(self.proposed),
            self.javascript(
                "fingerprint",
                configuration=self.proposed
            )
        )


    def test_unicode_configuration_fingerprint(self):

        config = copy.deepcopy(self.original)

        config["tracks"][0]["name"] = (
            "Machine Learning — தமிழ் 🤖"
        )

        self.assertEqual(
            configuration_fingerprint(config),
            self.javascript(
                "fingerprint",
                configuration=config
            )
        )


    # ======================================================
    # Bidirectional submission compatibility
    # ======================================================

    def test_submission_package_matches(self):

        javascript_submission = self.javascript(
            "create-submission",
            original=self.original,
            proposed=self.proposed
        )

        self.assertEqual(
            javascript_submission,
            self.submission
        )


    def test_javascript_submission_verified_by_python(self):

        javascript_submission = self.javascript(
            "create-submission",
            original=self.original,
            proposed=self.proposed
        )

        self.assertTrue(
            verify_submission_integrity(
                javascript_submission
            )
        )

        self.assertTrue(
            verify_submission_against_base(
                javascript_submission,
                self.original
            )
        )


    def test_python_submission_verified_by_javascript(self):

        self.assertTrue(
            self.javascript(
                "verify-integrity",
                submission=self.submission
            )
        )

        self.assertTrue(
            self.javascript(
                "verify-base",
                submission=self.submission,
                original=self.original
            )
        )


    def test_submission_canonical_serialization(self):

        self.assertEqual(
            serialize_submission_package(
                self.submission,
                pretty=False
            ),
            self.javascript(
                "serialize-submission",
                submission=self.submission,
                pretty=False
            )
        )


    def test_added_track_submission_compatibility(self):

        proposed = copy.deepcopy(self.proposed)

        proposed["tracks"].append({
            "id": "cv",
            "name": "Computer Vision",
            "status": "backlog",
            "minutes": 45,
            "weekdays": [0, 2, 4],
            "keywords": ["opencv", "vision"]
        })

        python_submission = create_submission_package(
            self.original,
            proposed
        )

        javascript_submission = self.javascript(
            "create-submission",
            original=self.original,
            proposed=proposed
        )

        self.assertEqual(
            python_submission,
            javascript_submission
        )


    # ======================================================
    # Rejection compatibility
    # ======================================================

    def test_tampered_submission_rejected_by_both(self):

        changed = copy.deepcopy(self.submission)

        changed["configuration"]["tracks"][0]["minutes"] = 120

        with self.assertRaises(SubmissionValidationError):
            verify_submission_integrity(changed)

        self.javascript(
            "verify-integrity",
            expect_error=True,
            submission=changed
        )


    def test_stale_submission_rejected_by_both(self):

        changed = copy.deepcopy(self.original)

        changed["tracks"][0]["minutes"] = 75

        with self.assertRaises(ConfigurationConflictError):
            verify_submission_against_base(
                self.submission,
                changed
            )

        self.javascript(
            "verify-base",
            expect_error=True,
            submission=self.submission,
            original=changed
        )


    def test_global_timezone_change_rejected_by_both(self):

        changed = copy.deepcopy(self.proposed)

        changed["timezone"] = "UTC"

        with self.assertRaises(SubmissionValidationError):
            create_submission_package(
                self.original,
                changed
            )

        self.javascript(
            "create-submission",
            expect_error=True,
            original=self.original,
            proposed=changed
        )


    def test_permanent_track_removal_rejected_by_both(self):

        changed = copy.deepcopy(self.proposed)

        changed["tracks"].pop()

        with self.assertRaises(SubmissionValidationError):
            create_submission_package(
                self.original,
                changed
            )

        self.javascript(
            "create-submission",
            expect_error=True,
            original=self.original,
            proposed=changed
        )


if __name__ == "__main__":
    unittest.main()
