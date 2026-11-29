
import unittest

from scripts.tracks import (
    validate_track,
    validate_config,
    add_track,
    TrackValidationError
)


class ReservedTrackIDTests(unittest.TestCase):

    def setUp(self):

        self.track = {
            "id": "ml",
            "name": "Machine Learning",
            "status": "active",
            "minutes": 60
        }

        self.config = {
            "start_date": "2026-12-01",
            "timezone": "Asia/Kolkata",
            "tracks": [self.track]
        }

    def test_reserved_rest_id(self):

        with self.assertRaisesRegex(
            TrackValidationError,
            "Reserved track ID"
        ):

            validate_track({
                **self.track,
                "id": "rest"
            })

    def test_reserved_review_id(self):

        with self.assertRaisesRegex(
            TrackValidationError,
            "Reserved track ID"
        ):

            validate_track({
                **self.track,
                "id": "review"
            })

    def test_reserved_other_id(self):

        with self.assertRaisesRegex(
            TrackValidationError,
            "Reserved track ID"
        ):

            validate_track({
                **self.track,
                "id": "other"
            })

    def test_reserved_ids_rejected_during_creation(self):

        for track_id in ["rest", "review", "other"]:

            with self.subTest(track_id=track_id):

                with self.assertRaises(
                    TrackValidationError
                ):

                    add_track(
                        self.config,
                        {
                            **self.track,
                            "id": track_id
                        }
                    )

    def test_similar_ids_remain_valid(self):

        for track_id in [
            "rest-day",
            "weekly-review",
            "other_subject",
            "review2"
        ]:

            with self.subTest(track_id=track_id):

                result = validate_track({
                    **self.track,
                    "id": track_id
                })

                self.assertEqual(
                    result["id"],
                    track_id
                )

    def test_configuration_rejects_reserved_id(self):

        config = {
            **self.config,
            "tracks": [
                {
                    **self.track,
                    "id": "rest"
                }
            ]
        }

        with self.assertRaises(
            TrackValidationError
        ):

            validate_config(config)

    def test_existing_configuration_remains_valid(self):

        self.assertEqual(
            validate_config(self.config),
            self.config
        )


if __name__ == "__main__":

    unittest.main()
