
import copy
import json
import unittest

from scripts.configuration import (
    ConfigurationConflictError,
    SubmissionValidationError,
    create_submission_package,
    inspect_configuration_changes,
    inspect_submission,
    format_submission_preview
)


class TestConfigurationInspection(unittest.TestCase):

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


    def inspect(self, proposed=None):

        if proposed is None:

            proposed = self.proposed

        return inspect_configuration_changes(
            self.original,
            proposed
        )


    # ======================================================
    # Configuration summary
    # ======================================================

    def test_original_track_count(self):

        result = self.inspect()

        self.assertEqual(
            result["summary"]["original_tracks"],
            3
        )


    def test_proposed_track_count(self):

        result = self.inspect()

        self.assertEqual(
            result["summary"]["proposed_tracks"],
            3
        )


    def test_modified_track_count(self):

        result = self.inspect()

        self.assertEqual(
            result["summary"]["modified"],
            1
        )


    def test_unchanged_track_count(self):

        result = self.inspect()

        self.assertEqual(
            result["summary"]["unchanged"],
            2
        )


    def test_modified_field_count(self):

        result = self.inspect()

        self.assertEqual(
            result["summary"]["changed_fields"],
            1
        )


    def test_no_added_tracks(self):

        result = self.inspect()

        self.assertEqual(
            result["summary"]["added"],
            0
        )

        self.assertEqual(
            result["added"],
            []
        )


    def test_unchanged_configuration_inspection(self):

        result = self.inspect(
            copy.deepcopy(self.original)
        )

        self.assertEqual(
            result["summary"]["modified"],
            0
        )

        self.assertEqual(
            result["summary"]["unchanged"],
            3
        )

        self.assertEqual(
            result["summary"]["changed_fields"],
            0
        )

        self.assertFalse(
            result["summary"]["order_changed"]
        )


    # ======================================================
    # Modified track inspection
    # ======================================================

    def test_modified_track_identifier(self):

        result = self.inspect()

        self.assertEqual(
            result["modified"][0]["id"],
            "ml"
        )


    def test_modified_track_name(self):

        result = self.inspect()

        self.assertEqual(
            result["modified"][0]["name"],
            "Machine Learning"
        )


    def test_duration_change_details(self):

        result = self.inspect()

        change = result["modified"][0]["changes"][0]

        self.assertEqual(
            change["field"],
            "minutes"
        )

        self.assertEqual(
            change["operation"],
            "modified"
        )

        self.assertEqual(change["before"], 60)

        self.assertEqual(change["after"], 90)


    def test_multiple_modified_fields(self):

        proposed = copy.deepcopy(self.proposed)

        proposed["tracks"][0]["status"] = "paused"

        proposed["tracks"][0]["name"] = (
            "Applied Machine Learning"
        )

        result = self.inspect(proposed)

        self.assertEqual(
            result["summary"]["modified"],
            1
        )

        self.assertEqual(
            result["summary"]["changed_fields"],
            3
        )

        fields = {
            change["field"]
            for change in result["modified"][0]["changes"]
        }

        self.assertEqual(
            fields,
            {"minutes", "status", "name"}
        )


    def test_multiple_modified_tracks(self):

        proposed = copy.deepcopy(self.proposed)

        proposed["tracks"][1]["minutes"] = 120

        result = self.inspect(proposed)

        self.assertEqual(
            result["summary"]["modified"],
            2
        )

        self.assertEqual(
            result["summary"]["unchanged"],
            1
        )

        identifiers = {
            track["id"]
            for track in result["modified"]
        }

        self.assertEqual(
            identifiers,
            {"ml", "fleet"}
        )


    def test_unchanged_track_identifiers(self):

        result = self.inspect()

        self.assertEqual(
            set(result["unchanged"]),
            {"fleet", "dl"}
        )


    # ======================================================
    # Added track inspection
    # ======================================================

    def test_added_track_detected(self):

        proposed = copy.deepcopy(self.original)

        proposed["tracks"].append({
            "id": "cv",
            "name": "Computer Vision",
            "status": "backlog",
            "minutes": 45
        })

        result = self.inspect(proposed)

        self.assertEqual(
            result["summary"]["added"],
            1
        )

        self.assertEqual(
            result["summary"]["proposed_tracks"],
            4
        )

        self.assertEqual(
            result["added"][0]["id"],
            "cv"
        )


    def test_added_track_contains_complete_configuration(self):

        proposed = copy.deepcopy(self.original)

        new_track = {
            "id": "cv",
            "name": "Computer Vision",
            "status": "backlog",
            "minutes": 45,
            "keywords": ["opencv", "vision"],
            "weekdays": [0, 2, 4]
        }

        proposed["tracks"].append(new_track)

        result = self.inspect(proposed)

        self.assertEqual(
            result["added"][0],
            new_track
        )


    def test_added_and_modified_tracks(self):

        proposed = copy.deepcopy(self.proposed)

        proposed["tracks"].append({
            "id": "cv",
            "name": "Computer Vision",
            "status": "backlog",
            "minutes": 45
        })

        result = self.inspect(proposed)

        self.assertEqual(
            result["summary"]["added"],
            1
        )

        self.assertEqual(
            result["summary"]["modified"],
            1
        )

        self.assertEqual(
            result["summary"]["unchanged"],
            2
        )


    # ======================================================
    # Optional field inspection
    # ======================================================

    def test_added_optional_field(self):

        proposed = copy.deepcopy(self.original)

        proposed["tracks"][1]["weekdays"] = [
            0, 2, 4
        ]

        result = self.inspect(proposed)

        change = result["modified"][0]["changes"][0]

        self.assertEqual(
            change["field"],
            "weekdays"
        )

        self.assertEqual(
            change["operation"],
            "added"
        )

        self.assertIsNone(change["before"])

        self.assertEqual(
            change["after"],
            [0, 2, 4]
        )


    def test_removed_optional_field(self):

        proposed = copy.deepcopy(self.original)

        del proposed["tracks"][0]["keywords"]

        result = self.inspect(proposed)

        change = result["modified"][0]["changes"][0]

        self.assertEqual(
            change["field"],
            "keywords"
        )

        self.assertEqual(
            change["operation"],
            "removed"
        )

        self.assertEqual(
            change["before"],
            ["machine learning", "regression"]
        )

        self.assertIsNone(change["after"])


    def test_modified_optional_array(self):

        proposed = copy.deepcopy(self.original)

        proposed["tracks"][0]["keywords"].append(
            "classification"
        )

        result = self.inspect(proposed)

        change = result["modified"][0]["changes"][0]

        self.assertEqual(
            change["field"],
            "keywords"
        )

        self.assertEqual(
            change["operation"],
            "modified"
        )

        self.assertEqual(
            change["before"],
            ["machine learning", "regression"]
        )

        self.assertEqual(
            change["after"],
            [
                "machine learning",
                "regression",
                "classification"
            ]
        )


    def test_removed_prerequisite_detected(self):

        proposed = copy.deepcopy(self.original)

        del proposed["tracks"][2]["prerequisite"]

        result = self.inspect(proposed)

        change = result["modified"][0]["changes"][0]

        self.assertEqual(
            change["field"],
            "prerequisite"
        )

        self.assertEqual(
            change["operation"],
            "removed"
        )

        self.assertEqual(change["before"], "ml")

        self.assertIsNone(change["after"])


    # ======================================================
    # Track ordering
    # ======================================================

    def test_unchanged_track_order(self):

        result = self.inspect()

        self.assertFalse(
            result["summary"]["order_changed"]
        )

        self.assertFalse(
            result["ordering"]["changed"]
        )


    def test_reordered_tracks_detected(self):

        proposed = copy.deepcopy(self.original)

        proposed["tracks"].reverse()

        result = self.inspect(proposed)

        self.assertTrue(
            result["summary"]["order_changed"]
        )

        self.assertTrue(
            result["ordering"]["changed"]
        )

        self.assertEqual(
            result["ordering"]["before"],
            ["ml", "fleet", "dl"]
        )

        self.assertEqual(
            result["ordering"]["after"],
            ["dl", "fleet", "ml"]
        )


    def test_reordering_does_not_count_as_field_modification(self):

        proposed = copy.deepcopy(self.original)

        proposed["tracks"].reverse()

        result = self.inspect(proposed)

        self.assertEqual(
            result["summary"]["modified"],
            0
        )

        self.assertEqual(
            result["summary"]["changed_fields"],
            0
        )

        self.assertTrue(
            result["summary"]["order_changed"]
        )


    def test_new_track_does_not_reorder_existing_tracks(self):

        proposed = copy.deepcopy(self.original)

        proposed["tracks"].insert(1, {
            "id": "cv",
            "name": "Computer Vision",
            "status": "backlog",
            "minutes": 45
        })

        result = self.inspect(proposed)

        self.assertFalse(
            result["summary"]["order_changed"]
        )

        self.assertEqual(
            result["ordering"]["after"],
            ["ml", "cv", "fleet", "dl"]
        )


    # ======================================================
    # Submission inspection and validation
    # ======================================================

    def test_submission_metadata_preserved(self):

        result = inspect_submission(
            self.submission,
            self.original
        )

        for field in (
            "schema_version",
            "target",
            "base_fingerprint",
            "proposed_fingerprint"
        ):

            with self.subTest(field=field):

                self.assertEqual(
                    result[field],
                    self.submission[field]
                )


    def test_stale_submission_inspection_rejected(self):

        changed = copy.deepcopy(self.original)

        changed["tracks"][0]["minutes"] = 75

        with self.assertRaises(
            ConfigurationConflictError
        ):

            inspect_submission(
                self.submission,
                changed
            )


    def test_tampered_submission_inspection_rejected(self):

        changed = copy.deepcopy(self.submission)

        changed["configuration"]["tracks"][0][
            "minutes"
        ] = 120

        with self.assertRaises(
            SubmissionValidationError
        ):

            inspect_submission(
                changed,
                self.original
            )


    def test_track_deletion_inspection_rejected(self):

        proposed = copy.deepcopy(self.original)

        proposed["tracks"].pop()

        with self.assertRaises(
            SubmissionValidationError
        ):

            self.inspect(proposed)


    def test_global_setting_change_inspection_rejected(self):

        proposed = copy.deepcopy(self.original)

        proposed["timezone"] = "UTC"

        with self.assertRaises(
            SubmissionValidationError
        ):

            self.inspect(proposed)


    # ======================================================
    # Preview formatting
    # ======================================================

    def test_preview_contains_modified_duration(self):

        result = inspect_submission(
            self.submission,
            self.original
        )

        output = format_submission_preview(result)

        self.assertIn(
            '"minutes": 60 -> 90',
            output
        )


    def test_preview_contains_validation_status(self):

        result = inspect_submission(
            self.submission,
            self.original
        )

        output = format_submission_preview(result)

        self.assertIn(
            "Submission validation: PASSED",
            output
        )


    def test_preview_contains_read_only_status(self):

        result = inspect_submission(
            self.submission,
            self.original
        )

        output = format_submission_preview(result)

        self.assertIn(
            "Preview mode: Read-only",
            output
        )

        self.assertIn(
            "Repository changes: None",
            output
        )


    def test_preview_contains_fingerprints(self):

        result = inspect_submission(
            self.submission,
            self.original
        )

        output = format_submission_preview(result)

        self.assertIn(
            self.submission["base_fingerprint"],
            output
        )

        self.assertIn(
            self.submission["proposed_fingerprint"],
            output
        )


    def test_inspection_json_round_trip(self):

        result = inspect_submission(
            self.submission,
            self.original
        )

        encoded = json.dumps(
            result,
            ensure_ascii=True,
            allow_nan=False
        )

        self.assertEqual(
            json.loads(encoded),
            result
        )


    # ======================================================
    # Data preservation
    # ======================================================

    def test_inspection_preserves_input_configurations(self):

        original = copy.deepcopy(self.original)

        proposed = copy.deepcopy(self.proposed)

        self.inspect()

        self.assertEqual(
            self.original,
            original
        )

        self.assertEqual(
            self.proposed,
            proposed
        )


    def test_inspection_preserves_submission_package(self):

        original = copy.deepcopy(self.submission)

        inspect_submission(
            self.submission,
            self.original
        )

        self.assertEqual(
            self.submission,
            original
        )


    def test_inspection_returns_independent_array_values(self):

        proposed = copy.deepcopy(self.original)

        proposed["tracks"][0]["keywords"].append(
            "classification"
        )

        result = self.inspect(proposed)

        change = result["modified"][0]["changes"][0]

        change["before"].append("test-before")

        change["after"].append("test-after")

        self.assertNotIn(
            "test-before",
            self.original["tracks"][0]["keywords"]
        )

        self.assertNotIn(
            "test-after",
            proposed["tracks"][0]["keywords"]
        )


    def test_added_track_inspection_is_independent(self):

        proposed = copy.deepcopy(self.original)

        proposed["tracks"].append({
            "id": "cv",
            "name": "Computer Vision",
            "status": "backlog",
            "minutes": 45
        })

        result = self.inspect(proposed)

        result["added"][0]["minutes"] = 120

        self.assertEqual(
            proposed["tracks"][-1]["minutes"],
            45
        )


if __name__ == "__main__":
    unittest.main()
