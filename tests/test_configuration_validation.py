
import copy
import json
import tempfile
import unittest

from pathlib import Path

from scripts.configuration import (
    ConfigurationError,
    ConfigurationConflictError,
    SubmissionValidationError,
    configuration_fingerprint,
    create_submission_package,
    validate_configuration_transition,
    validate_submission_package,
    verify_submission_integrity,
    verify_submission_against_base,
    serialize_submission_package,
    load_submission
)

from scripts.tracks import TrackValidationError


class TestConfigurationValidation(unittest.TestCase):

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

        self.proposed = copy.deepcopy(
            self.original
        )

        self.proposed["tracks"][0]["minutes"] = 90

        self.submission = create_submission_package(
            self.original,
            self.proposed
        )


    # ======================================================
    # Submission package creation
    # ======================================================

    def test_submission_contains_required_fields(self):

        expected = {
            "schema_version",
            "target",
            "base_fingerprint",
            "proposed_fingerprint",
            "configuration"
        }

        self.assertEqual(
            set(self.submission),
            expected
        )


    def test_submission_schema_version(self):

        self.assertEqual(
            self.submission["schema_version"],
            1
        )


    def test_submission_target(self):

        self.assertEqual(
            self.submission["target"],
            "config/learning.json"
        )


    def test_correct_base_fingerprint(self):

        self.assertEqual(
            self.submission["base_fingerprint"],
            configuration_fingerprint(self.original)
        )


    def test_correct_proposed_fingerprint(self):

        self.assertEqual(
            self.submission["proposed_fingerprint"],
            configuration_fingerprint(self.proposed)
        )


    def test_submission_configuration_matches_proposed(self):

        self.assertEqual(
            self.submission["configuration"],
            self.proposed
        )


    def test_submission_preserves_input_configurations(self):

        original = copy.deepcopy(self.original)

        proposed = copy.deepcopy(self.proposed)

        create_submission_package(
            self.original,
            self.proposed
        )

        self.assertEqual(
            self.original,
            original
        )

        self.assertEqual(
            self.proposed,
            proposed
        )


    def test_submission_contains_independent_configuration(self):

        self.proposed["tracks"][0]["minutes"] = 120

        self.assertEqual(
            self.submission["configuration"]
            ["tracks"][0]["minutes"],
            90
        )


    def test_unchanged_configuration_rejected(self):

        with self.assertRaises(
            SubmissionValidationError
        ):

            create_submission_package(
                self.original,
                copy.deepcopy(self.original)
            )


    # ======================================================
    # Configuration transition validation
    # ======================================================

    def test_valid_transition_accepted(self):

        self.assertTrue(
            validate_configuration_transition(
                self.original,
                self.proposed
            )
        )


    def test_global_start_date_protected(self):

        changed = copy.deepcopy(self.proposed)

        changed["start_date"] = "2027-01-01"

        with self.assertRaises(
            SubmissionValidationError
        ):

            create_submission_package(
                self.original,
                changed
            )


    def test_global_timezone_protected(self):

        changed = copy.deepcopy(self.proposed)

        changed["timezone"] = "UTC"

        with self.assertRaises(
            SubmissionValidationError
        ):

            create_submission_package(
                self.original,
                changed
            )


    def test_existing_track_removal_rejected(self):

        changed = copy.deepcopy(self.proposed)

        changed["tracks"] = [
            track
            for track in changed["tracks"]
            if track["id"] != "dl"
        ]

        with self.assertRaises(
            SubmissionValidationError
        ):

            create_submission_package(
                self.original,
                changed
            )


    def test_permanent_track_identifier_protected(self):

        changed = copy.deepcopy(self.proposed)

        changed["tracks"][1]["id"] = "deep_learning"

        with self.assertRaises(
            SubmissionValidationError
        ):

            create_submission_package(
                self.original,
                changed
            )


    def test_new_global_field_rejected(self):

        changed = copy.deepcopy(self.proposed)

        changed["unexpected_setting"] = True

        with self.assertRaises(
            SubmissionValidationError
        ):

            create_submission_package(
                self.original,
                changed
            )


    def test_new_track_allowed(self):

        changed = copy.deepcopy(self.proposed)

        changed["tracks"].append({
            "id": "cv",
            "name": "Computer Vision",
            "status": "backlog",
            "minutes": 45
        })

        result = create_submission_package(
            self.original,
            changed
        )

        self.assertEqual(
            len(result["configuration"]["tracks"]),
            3
        )


    def test_track_rename_allowed(self):

        changed = copy.deepcopy(self.proposed)

        changed["tracks"][0]["name"] = (
            "Applied Machine Learning"
        )

        result = create_submission_package(
            self.original,
            changed
        )

        self.assertEqual(
            result["configuration"]["tracks"][0]["id"],
            "ml"
        )


    def test_track_archiving_allowed(self):

        changed = copy.deepcopy(self.proposed)

        changed["tracks"][1]["status"] = "archived"

        result = create_submission_package(
            self.original,
            changed
        )

        self.assertEqual(
            result["configuration"]["tracks"][1]["status"],
            "archived"
        )


    def test_track_reordering_allowed(self):

        changed = copy.deepcopy(self.original)

        changed["tracks"].reverse()

        result = create_submission_package(
            self.original,
            changed
        )

        self.assertEqual(
            result["configuration"]["tracks"][0]["id"],
            "dl"
        )


    def test_invalid_track_duration_rejected(self):

        changed = copy.deepcopy(self.proposed)

        changed["tracks"][0]["minutes"] = -30

        with self.assertRaises(
            TrackValidationError
        ):

            create_submission_package(
                self.original,
                changed
            )


    def test_circular_prerequisite_rejected(self):

        changed = copy.deepcopy(self.proposed)

        changed["tracks"][0]["prerequisite"] = "dl"

        with self.assertRaises(
            TrackValidationError
        ):

            create_submission_package(
                self.original,
                changed
            )


    # ======================================================
    # Structural submission validation
    # ======================================================

    def test_valid_submission_accepted(self):

        result = validate_submission_package(
            self.submission
        )

        self.assertEqual(
            result,
            self.submission
        )


    def test_non_object_submission_rejected(self):

        for value in (
            None,
            [],
            "submission",
            123
        ):

            with self.subTest(value=value):

                with self.assertRaises(
                    SubmissionValidationError
                ):

                    validate_submission_package(value)


    def test_missing_required_fields_rejected(self):

        for field in self.submission:

            with self.subTest(field=field):

                changed = copy.deepcopy(
                    self.submission
                )

                del changed[field]

                with self.assertRaises(
                    SubmissionValidationError
                ):

                    validate_submission_package(changed)


    def test_unexpected_submission_fields_rejected(self):

        changed = copy.deepcopy(self.submission)

        changed["unexpected"] = "invalid"

        with self.assertRaises(
            SubmissionValidationError
        ):

            validate_submission_package(changed)


    def test_unsupported_schema_versions_rejected(self):

        for version in (
            0,
            2,
            -1,
            "1",
            True,
            None
        ):

            with self.subTest(version=version):

                changed = copy.deepcopy(
                    self.submission
                )

                changed["schema_version"] = version

                with self.assertRaises(
                    SubmissionValidationError
                ):

                    validate_submission_package(changed)


    def test_invalid_submission_target_rejected(self):

        for target in (
            "README.md",
            "../config/learning.json",
            "/tmp/learning.json",
            "config/other.json",
            ""
        ):

            with self.subTest(target=target):

                changed = copy.deepcopy(
                    self.submission
                )

                changed["target"] = target

                with self.assertRaises(
                    SubmissionValidationError
                ):

                    validate_submission_package(changed)


    def test_invalid_base_fingerprint_rejected(self):

        for fingerprint in (
            "",
            "a" * 63,
            "a" * 65,
            "g" * 64,
            "A" * 64,
            None,
            123
        ):

            with self.subTest(fingerprint=fingerprint):

                changed = copy.deepcopy(
                    self.submission
                )

                changed["base_fingerprint"] = (
                    fingerprint
                )

                with self.assertRaises(
                    SubmissionValidationError
                ):

                    validate_submission_package(changed)


    def test_invalid_proposed_fingerprint_rejected(self):

        for fingerprint in (
            "",
            "z" * 64,
            "B" * 64,
            None
        ):

            with self.subTest(fingerprint=fingerprint):

                changed = copy.deepcopy(
                    self.submission
                )

                changed["proposed_fingerprint"] = (
                    fingerprint
                )

                with self.assertRaises(
                    SubmissionValidationError
                ):

                    validate_submission_package(changed)


    def test_identical_fingerprints_rejected(self):

        changed = copy.deepcopy(self.submission)

        changed["proposed_fingerprint"] = (
            changed["base_fingerprint"]
        )

        with self.assertRaises(
            SubmissionValidationError
        ):

            validate_submission_package(changed)


    def test_invalid_configuration_rejected(self):

        changed = copy.deepcopy(self.submission)

        changed["configuration"]["tracks"][0][
            "minutes"
        ] = 0

        with self.assertRaises(
            TrackValidationError
        ):

            validate_submission_package(changed)


    # ======================================================
    # Integrity and configuration conflict detection
    # ======================================================

    def test_valid_submission_integrity(self):

        self.assertTrue(
            verify_submission_integrity(
                self.submission
            )
        )


    def test_tampered_configuration_rejected(self):

        changed = copy.deepcopy(self.submission)

        changed["configuration"]["tracks"][0][
            "minutes"
        ] = 120

        with self.assertRaises(
            SubmissionValidationError
        ):

            verify_submission_integrity(changed)


    def test_tampered_proposed_fingerprint_rejected(self):

        changed = copy.deepcopy(self.submission)

        changed["proposed_fingerprint"] = "0" * 64

        with self.assertRaises(
            SubmissionValidationError
        ):

            verify_submission_integrity(changed)


    def test_valid_base_configuration_accepted(self):

        self.assertTrue(
            verify_submission_against_base(
                self.submission,
                self.original
            )
        )


    def test_stale_base_configuration_rejected(self):

        changed = copy.deepcopy(self.original)

        changed["tracks"][0]["minutes"] = 75

        with self.assertRaises(
            ConfigurationConflictError
        ):

            verify_submission_against_base(
                self.submission,
                changed
            )


    def test_tampered_base_fingerprint_rejected(self):

        changed = copy.deepcopy(self.submission)

        changed["base_fingerprint"] = "0" * 64

        with self.assertRaises(
            ConfigurationConflictError
        ):

            verify_submission_against_base(
                changed,
                self.original
            )


    def test_recomputed_hash_cannot_bypass_transition_rules(self):

        changed = copy.deepcopy(self.submission)

        changed["configuration"]["timezone"] = "UTC"

        changed["proposed_fingerprint"] = (
            configuration_fingerprint(
                changed["configuration"]
            )
        )

        # Integrity alone succeeds because the hash
        # matches the modified configuration.

        self.assertTrue(
            verify_submission_integrity(changed)
        )

        # Transition validation must still reject it.

        with self.assertRaises(
            SubmissionValidationError
        ):

            verify_submission_against_base(
                changed,
                self.original
            )


    def test_verification_preserves_input_objects(self):

        original = copy.deepcopy(self.original)

        submission = copy.deepcopy(self.submission)

        verify_submission_against_base(
            self.submission,
            self.original
        )

        self.assertEqual(
            self.original,
            original
        )

        self.assertEqual(
            self.submission,
            submission
        )


    # ======================================================
    # Submission serialization and file loading
    # ======================================================

    def test_pretty_submission_round_trip(self):

        serialized = serialize_submission_package(
            self.submission,
            pretty=True
        )

        self.assertEqual(
            json.loads(serialized),
            self.submission
        )

        self.assertTrue(
            serialized.endswith("\n")
        )


    def test_canonical_submission_round_trip(self):

        serialized = serialize_submission_package(
            self.submission,
            pretty=False
        )

        self.assertEqual(
            json.loads(serialized),
            self.submission
        )

        self.assertFalse(
            serialized.endswith("\n")
        )


    def test_submission_file_round_trip(self):

        with tempfile.TemporaryDirectory() as directory:

            path = Path(directory) / "submission.json"

            path.write_text(
                serialize_submission_package(
                    self.submission
                ),
                encoding="utf-8"
            )

            self.assertEqual(
                load_submission(path),
                self.submission
            )


    def test_tampered_submission_file_rejected(self):

        changed = copy.deepcopy(self.submission)

        changed["configuration"]["tracks"][0][
            "minutes"
        ] = 120

        with tempfile.TemporaryDirectory() as directory:

            path = Path(directory) / "submission.json"

            path.write_text(
                json.dumps(changed),
                encoding="utf-8"
            )

            with self.assertRaises(
                SubmissionValidationError
            ):

                load_submission(path)


    def test_duplicate_submission_properties_rejected(self):

        with tempfile.TemporaryDirectory() as directory:

            path = Path(directory) / "submission.json"

            path.write_text(
                '{"schema_version":1,"schema_version":2}',
                encoding="utf-8"
            )

            with self.assertRaises(
                ConfigurationError
            ):

                load_submission(path)


    def test_invalid_submission_cannot_be_serialized(self):

        changed = copy.deepcopy(self.submission)

        changed["proposed_fingerprint"] = "0" * 64

        with self.assertRaises(
            SubmissionValidationError
        ):

            serialize_submission_package(changed)


if __name__ == "__main__":
    unittest.main()
