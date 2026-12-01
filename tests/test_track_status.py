
import copy
import datetime as dt
import unittest

from scripts.dashboard import (
    effective_status,
    generate_tracks
)


class TrackStatusTests(unittest.TestCase):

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
                },
                {
                    "id": "isaac",
                    "name": "Isaac Sim",
                    "status": "active",
                    "minutes": 240,
                    "start": "2026-12-01",
                    "end": "2026-12-13",
                    "weekdays": [0, 1, 2, 3, 4]
                }
            ]
        }

        self.active = {
            "id": "robotics",
            "name": "Robotics",
            "status": "active",
            "minutes": 45
        }

    def status(
        self,
        track=None,
        date="2026-12-01",
        config=None
    ):

        config = self.config if config is None else config

        track = self.active if track is None else track

        return effective_status(
            track,
            dt.date.fromisoformat(date),
            config["tracks"],
            start_date=config["start_date"]
        )

    def test_before_global_start(self):

        self.assertEqual(
            self.status(date="2026-11-29"),
            "Scheduled"
        )

    def test_on_global_start(self):

        self.assertEqual(
            self.status(),
            "Active"
        )

    def test_before_individual_start(self):

        track = {
            **self.active,
            "start": "2026-12-10"
        }

        self.assertEqual(
            self.status(track),
            "Scheduled"
        )

    def test_on_individual_start(self):

        track = {
            **self.active,
            "start": "2026-12-10"
        }

        self.assertEqual(
            self.status(track, "2026-12-10"),
            "Active"
        )

    def test_global_start_takes_precedence(self):

        track = {
            **self.active,
            "start": "2026-11-01"
        }

        self.assertEqual(
            self.status(track, "2026-11-29"),
            "Scheduled"
        )

    def test_after_track_end(self):

        track = self.config["tracks"][2]

        self.assertEqual(
            self.status(track, "2026-12-14"),
            "Schedule ended"
        )

    def test_on_track_end(self):

        track = self.config["tracks"][2]

        self.assertEqual(
            self.status(track, "2026-12-13"),
            "Active"
        )

    def test_paused_status_preserved(self):

        track = {
            **self.active,
            "status": "paused",
            "prerequisite": "ml"
        }

        self.assertEqual(
            self.status(track),
            "Paused"
        )

    def test_archived_status_preserved(self):

        track = {
            **self.active,
            "status": "archived",
            "prerequisite": "ml"
        }

        self.assertEqual(
            self.status(track),
            "Archived"
        )

    def test_completed_status_preserved(self):

        track = {
            **self.active,
            "status": "completed"
        }

        self.assertEqual(
            self.status(track, "2026-11-29"),
            "Completed"
        )

    def test_blocked_status_preserved(self):

        track = {
            **self.active,
            "status": "blocked"
        }

        self.assertEqual(
            self.status(track),
            "Blocked"
        )

    def test_backlog_status_preserved(self):

        track = {
            **self.active,
            "status": "backlog"
        }

        self.assertEqual(
            self.status(track),
            "Backlog"
        )

    def test_incomplete_prerequisite(self):

        track = {
            **self.active,
            "prerequisite": "ml"
        }

        self.assertEqual(
            self.status(track),
            "Blocked"
        )

    def test_missing_prerequisite(self):

        track = {
            **self.active,
            "prerequisite": "unknown"
        }

        self.assertEqual(
            self.status(track),
            "Blocked"
        )

    def test_completed_prerequisite(self):

        config = copy.deepcopy(self.config)

        config["tracks"][0]["status"] = "completed"

        track = {
            **self.active,
            "prerequisite": "ml"
        }

        self.assertEqual(
            self.status(track, config=config),
            "Active"
        )

    def test_archived_completed_prerequisite(self):

        config = copy.deepcopy(self.config)

        config["tracks"][0].update({
            "status": "archived",
            "completed_before_archive": True
        })

        track = {
            **self.active,
            "prerequisite": "ml"
        }

        self.assertEqual(
            self.status(track, config=config),
            "Active"
        )

    def test_archived_unfinished_prerequisite(self):

        config = copy.deepcopy(self.config)

        config["tracks"][0].update({
            "status": "archived",
            "completed_before_archive": False
        })

        track = {
            **self.active,
            "prerequisite": "ml"
        }

        self.assertEqual(
            self.status(track, config=config),
            "Blocked"
        )

    def test_archived_prerequisite_without_flag(self):

        config = copy.deepcopy(self.config)

        config["tracks"][0]["status"] = "archived"

        track = {
            **self.active,
            "prerequisite": "ml"
        }

        self.assertEqual(
            self.status(track, config=config),
            "Blocked"
        )

    def test_no_automatic_activation(self):

        config = copy.deepcopy(self.config)

        config["tracks"][0]["status"] = "completed"

        track = config["tracks"][1]

        self.assertEqual(
            self.status(track, config=config),
            "Blocked"
        )

    def test_sunday_lifecycle_status(self):

        self.assertEqual(
            self.status(date="2026-12-06"),
            "Active"
        )

    def test_weekday_restriction_is_not_lifecycle_status(self):

        track = self.config["tracks"][2]

        self.assertEqual(
            self.status(track, "2026-12-05"),
            "Active"
        )

    def test_status_does_not_modify_configuration(self):

        original = copy.deepcopy(self.config)

        self.status(self.config["tracks"][1])

        self.assertEqual(
            self.config,
            original
        )

    def test_legacy_status_call(self):

        self.assertEqual(
            effective_status(
                self.active,
                dt.date(2026, 12, 1),
                self.config["tracks"]
            ),
            "Active"
        )

    def test_readme_uses_global_start(self):

        analytics = {
            "as_of_date": "2026-11-29",
            "learning_tracks": {}
        }

        result = generate_tracks(
            analytics,
            self.config
        )

        self.assertIn(
            "| Machine Learning | Scheduled |",
            result
        )

        self.assertIn(
            "| Deep Learning | Blocked |",
            result
        )

        self.assertIn(
            "| Isaac Sim | Scheduled |",
            result
        )

    def test_readme_preserves_archived_progress(self):

        config = copy.deepcopy(self.config)

        config["tracks"][0]["status"] = "archived"

        analytics = {
            "as_of_date": "2026-12-14",
            "learning_tracks": {
                "ml": {
                    "total_tasks": 4,
                    "completed_tasks": 3,
                    "completion_percentage": 75.0
                }
            }
        }

        result = generate_tracks(
            analytics,
            config
        )

        self.assertIn(
            "| Machine Learning | Archived |",
            result
        )

        self.assertIn(
            "3/4",
            result
        )

        self.assertIn(
            "75.0%",
            result
        )


if __name__ == "__main__":

    unittest.main()
