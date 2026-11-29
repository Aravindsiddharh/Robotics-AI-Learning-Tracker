
import datetime as dt
import unittest

from scripts.daily import build

from scripts.tracks import (
    add_track,
    get_track,
    get_scheduled_tracks,
    eligibility_reason,
    is_track_eligible,
    is_completed,
    load_config,
    set_track_status,
    update_track,
    validate_config,
    TrackValidationError
)


class TrackSchedulingTests(unittest.TestCase):

    def setUp(self):

        self.config = load_config()

        self.day = dt.date(2026, 12, 1)

    def scheduled_ids(self, config=None, day=None):

        return [

            track["id"]

            for track in get_scheduled_tracks(
                self.config if config is None else config,
                self.day if day is None else day
            )

        ]

    def test_original_schedule(self):

        self.assertEqual(
            self.scheduled_ids(),
            [
                "fleet",
                "ml",
                "robotics",
                "math",
                "isaac",
                "git"
            ]
        )

    def test_original_duration(self):

        tracks = get_scheduled_tracks(
            self.config,
            self.day
        )

        self.assertEqual(
            sum(t["minutes"] for t in tracks),
            480
        )

    def test_before_learning_start(self):

        self.assertEqual(
            self.scheduled_ids(
                day=dt.date(2026, 11, 30)
            ),
            []
        )

    def test_paused_track_excluded(self):

        updated = set_track_status(
            self.config,
            "ml",
            "paused"
        )

        self.assertNotIn(
            "ml",
            self.scheduled_ids(updated)
        )

    def test_resumed_track_included(self):

        updated = set_track_status(
            self.config,
            "ml",
            "paused"
        )

        updated = set_track_status(
            updated,
            "ml",
            "active"
        )

        self.assertIn(
            "ml",
            self.scheduled_ids(updated)
        )

    def test_archived_track_excluded(self):

        updated = set_track_status(
            self.config,
            "ml",
            "archived"
        )

        self.assertNotIn(
            "ml",
            self.scheduled_ids(updated)
        )

    def test_completed_track_excluded(self):

        updated = set_track_status(
            self.config,
            "ml",
            "completed"
        )

        self.assertNotIn(
            "ml",
            self.scheduled_ids(updated)
        )

    def test_blocked_track_excluded(self):

        self.assertNotIn(
            "dl",
            self.scheduled_ids()
        )

    def test_backlog_track_excluded(self):

        self.assertNotIn(
            "sdc",
            self.scheduled_ids()
        )

    def test_unfinished_prerequisite(self):

        updated = set_track_status(
            self.config,
            "dl",
            "active"
        )

        self.assertEqual(
            eligibility_reason(
                updated,
                "dl",
                self.day
            ),
            "prerequisite_pending"
        )

    def test_completed_prerequisite(self):

        updated = set_track_status(
            self.config,
            "ml",
            "completed"
        )

        updated = set_track_status(
            updated,
            "dl",
            "active"
        )

        self.assertIn(
            "dl",
            self.scheduled_ids(updated)
        )

    def test_no_automatic_activation(self):

        updated = set_track_status(
            self.config,
            "ml",
            "completed"
        )

        self.assertEqual(
            get_track(updated, "dl")["status"],
            "blocked"
        )

        self.assertNotIn(
            "dl",
            self.scheduled_ids(updated)
        )

    def test_archived_completed_prerequisite(self):

        updated = set_track_status(
            self.config,
            "ml",
            "completed"
        )

        updated = set_track_status(
            updated,
            "ml",
            "archived"
        )

        updated = set_track_status(
            updated,
            "dl",
            "active"
        )

        self.assertTrue(
            is_completed(
                get_track(updated, "ml")
            )
        )

        self.assertIn(
            "dl",
            self.scheduled_ids(updated)
        )

    def test_archived_unfinished_prerequisite(self):

        updated = set_track_status(
            self.config,
            "ml",
            "archived"
        )

        updated = set_track_status(
            updated,
            "dl",
            "active"
        )

        self.assertNotIn(
            "dl",
            self.scheduled_ids(updated)
        )

    def test_reactivation_resets_completion(self):

        updated = set_track_status(
            self.config,
            "ml",
            "completed"
        )

        updated = set_track_status(
            updated,
            "ml",
            "archived"
        )

        updated = set_track_status(
            updated,
            "ml",
            "active"
        )

        track = get_track(updated, "ml")

        self.assertFalse(
            is_completed(track)
        )

        self.assertNotIn(
            "completed_before_archive",
            track
        )

    def test_isaac_after_end_date(self):

        self.assertEqual(
            eligibility_reason(
                self.config,
                "isaac",
                dt.date(2026, 12, 14)
            ),
            "after_end"
        )

    def test_weekday_restriction(self):

        self.assertEqual(
            eligibility_reason(
                self.config,
                "isaac",
                dt.date(2026, 12, 12)
            ),
            "weekday_excluded"
        )

    def test_sunday_rest_day(self):

        self.assertEqual(
            self.scheduled_ids(
                day=dt.date(2026, 12, 6)
            ),
            []
        )

    def test_saturday_review_preserved(self):

        _, body = build(
            self.config,
            dt.date(2026, 12, 12)
        )

        self.assertIn(
            "Weekly review",
            body
        )

    def test_sunday_rest_preserved(self):

        _, body = build(
            self.config,
            dt.date(2026, 12, 6)
        )

        self.assertIn(
            "Rest / optional revision",
            body
        )

        self.assertIn(
            "Planned study: 0 minutes",
            body
        )

    def test_dynamic_track_creation(self):

        updated = add_track(
            self.config,
            {
                "id": "rl",
                "name": "Reinforcement Learning",
                "status": "active",
                "minutes": 45
            }
        )

        _, body = build(
            updated,
            self.day
        )

        self.assertIn(
            "Reinforcement Learning",
            body
        )

        self.assertIn(
            "Planned study: 525 minutes",
            body
        )

    def test_dynamic_duration_update(self):

        updated = update_track(
            self.config,
            "ml",
            {"minutes": 90}
        )

        _, body = build(
            updated,
            self.day
        )

        self.assertIn(
            "Planned study: 510 minutes",
            body
        )

    def test_invalid_config_rejected(self):

        self.config["tracks"][0]["minutes"] = -1

        with self.assertRaises(TrackValidationError):

            build(
                self.config,
                self.day
            )

    def test_unknown_track(self):

        with self.assertRaises(TrackValidationError):

            is_track_eligible(
                self.config,
                "unknown",
                self.day
            )

    def test_scheduled_tracks_are_independent(self):

        tracks = get_scheduled_tracks(
            self.config,
            self.day
        )

        tracks[0]["minutes"] = 999

        self.assertEqual(
            get_track(self.config, "fleet")["minutes"],
            90
        )

    def test_invalid_completion_flag(self):

        self.config["tracks"][0][
            "completed_before_archive"
        ] = "true"

        with self.assertRaises(TrackValidationError):

            validate_config(self.config)

    def test_completion_flag_requires_archive(self):

        self.config["tracks"][0][
            "completed_before_archive"
        ] = True

        with self.assertRaises(TrackValidationError):

            validate_config(self.config)

    def test_future_track_start(self):

        updated = update_track(
            self.config,
            "ml",
            {"start": "2026-12-10"}
        )

        self.assertEqual(
            eligibility_reason(
                updated,
                "ml",
                self.day
            ),
            "before_start"
        )

    def test_repeated_archive_preserves_completion(self):

        updated = set_track_status(
            self.config,
            "ml",
            "completed"
        )

        updated = set_track_status(
            updated,
            "ml",
            "archived"
        )

        updated = set_track_status(
            updated,
            "ml",
            "archived"
        )

        self.assertTrue(
            is_completed(
                get_track(updated, "ml")
            )
        )


if __name__ == "__main__":
    unittest.main()
