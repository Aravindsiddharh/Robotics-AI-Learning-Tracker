
import copy
import unittest

from scripts.tracks import (
    load_config,
    validate_config,
    validate_track,
    TrackValidationError
)


class TrackTests(unittest.TestCase):

    def setUp(self):

        self.config = {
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
                    "minutes": 60,
                    "prerequisite": "ml"
                }
            ]
        }

    def test_existing_configuration(self):

        config = load_config()

        self.assertIsInstance(
            config["tracks"],
            list
        )

        self.assertTrue(config["tracks"])

    def test_valid_configuration(self):

        self.assertEqual(
            validate_config(self.config),
            self.config
        )

    def test_validation_does_not_modify_config(self):

        original = copy.deepcopy(self.config)

        validate_config(self.config)

        self.assertEqual(
            self.config,
            original
        )

    def test_duplicate_track_id(self):

        duplicate = copy.deepcopy(
            self.config["tracks"][0]
        )

        self.config["tracks"].append(duplicate)

        with self.assertRaises(TrackValidationError):
            validate_config(self.config)

    def test_invalid_track_id(self):

        track = self.config["tracks"][0]

        track["id"] = "Invalid ID"

        with self.assertRaises(TrackValidationError):
            validate_track(track)

    def test_missing_required_field(self):

        track = self.config["tracks"][0]

        del track["name"]

        with self.assertRaises(TrackValidationError):
            validate_track(track)

    def test_empty_name(self):

        track = self.config["tracks"][0]

        track["name"] = " "

        with self.assertRaises(TrackValidationError):
            validate_track(track)

    def test_invalid_status(self):

        track = self.config["tracks"][0]

        track["status"] = "unknown"

        with self.assertRaises(TrackValidationError):
            validate_track(track)

    def test_supported_statuses(self):

        track = self.config["tracks"][0]

        for status in (
            "active",
            "blocked",
            "backlog",
            "completed",
            "paused",
            "archived"
        ):

            with self.subTest(status=status):

                track["status"] = status

                validate_track(track)

    def test_invalid_minutes(self):

        track = self.config["tracks"][0]

        for value in (0, -10, True, 1.5, "60"):

            with self.subTest(value=value):

                track["minutes"] = value

                with self.assertRaises(
                    TrackValidationError
                ):
                    validate_track(track)

    def test_invalid_date(self):

        track = self.config["tracks"][0]

        track["start"] = "2026-02-30"

        with self.assertRaises(TrackValidationError):
            validate_track(track)

    def test_invalid_date_range(self):

        track = self.config["tracks"][0]

        track["start"] = "2026-12-15"
        track["end"] = "2026-12-01"

        with self.assertRaises(TrackValidationError):
            validate_track(track)

    def test_valid_weekdays(self):

        track = self.config["tracks"][0]

        track["weekdays"] = [0, 1, 2, 3, 4]

        validate_track(track)

    def test_invalid_weekdays(self):

        track = self.config["tracks"][0]

        for value in (
            [7],
            [-1],
            ["1"],
            [True],
            [1, 1],
            []
        ):

            with self.subTest(value=value):

                track["weekdays"] = value

                with self.assertRaises(
                    TrackValidationError
                ):
                    validate_track(track)

    def test_unknown_prerequisite(self):

        self.config["tracks"][1][
            "prerequisite"
        ] = "unknown"

        with self.assertRaises(TrackValidationError):
            validate_config(self.config)

    def test_self_dependency(self):

        self.config["tracks"][0][
            "prerequisite"
        ] = "ml"

        with self.assertRaises(TrackValidationError):
            validate_config(self.config)

    def test_circular_dependency(self):

        self.config["tracks"][0][
            "prerequisite"
        ] = "dl"

        with self.assertRaises(TrackValidationError):
            validate_config(self.config)

    def test_invalid_timezone(self):

        self.config["timezone"] = "Invalid/Timezone"

        with self.assertRaises(TrackValidationError):
            validate_config(self.config)

    def test_valid_keywords(self):

        track = self.config["tracks"][0]

        track["keywords"] = [
            "machine learning",
            "regression"
        ]

        validate_track(track)

    def test_duplicate_keywords(self):

        track = self.config["tracks"][0]

        track["keywords"] = [
            "regression",
            "Regression"
        ]

        with self.assertRaises(TrackValidationError):
            validate_track(track)


if __name__ == "__main__":
    unittest.main()
