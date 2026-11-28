
import datetime as dt
import sys
import unittest

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "scripts"))

from dashboard import (
    format_percentage,
    progress_bar,
    effective_status,
    generate_dashboard,
    generate_repositories,
    update_readme,
    START_MARKER,
    END_MARKER
)


class DashboardTests(unittest.TestCase):

    def setUp(self):

        self.analytics = {
            "as_of_date": "2026-11-28",
            "learning": {
                "total_tasks": 0,
                "completed_tasks": 0,
                "pending_tasks": 0
            },
            "consistency": {},
            "time_management": {},
            "learning_tracks": {},
            "technical_development": {
                "total_commits": 0,
                "by_repository": {}
            },
            "backlog": [],
            "daily_activity": [],
            "data_quality": {}
        }

        self.learning = {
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
                },
                {
                    "id": "isaac",
                    "name": "Isaac Sim",
                    "status": "active",
                    "minutes": 240,
                    "start": "2026-12-01",
                    "end": "2026-12-13"
                }
            ]
        }

        self.repositories = {
            "owner": "example",
            "repositories": [
                {
                    "name": "Linear-Regression",
                    "track": "ml",
                    "branches": ["main"],
                    "enabled": True
                },
                {
                    "name": "Disabled-repository",
                    "track": "ml",
                    "branches": ["main"],
                    "enabled": False
                }
            ]
        }

    def test_format_percentage(self):

        self.assertEqual(
            format_percentage(75.5),
            "75.5%"
        )

        self.assertEqual(
            format_percentage(None),
            "N/A"
        )

    def test_progress_bar(self):

        self.assertEqual(
            progress_bar(50),
            "█████░░░░░ 50.0%"
        )

        self.assertEqual(
            progress_bar(None),
            "░░░░░░░░░░ N/A"
        )

    def test_temporary_track_before_start(self):

        track = self.learning["tracks"][2]

        self.assertEqual(
            effective_status(
                track,
                dt.date(2026, 11, 28),
                self.learning["tracks"]
            ),
            "Scheduled"
        )

    def test_temporary_track_after_end(self):

        track = self.learning["tracks"][2]

        self.assertEqual(
            effective_status(
                track,
                dt.date(2026, 12, 14),
                self.learning["tracks"]
            ),
            "Schedule ended"
        )

    def test_blocked_prerequisite(self):

        track = {
            **self.learning["tracks"][1],
            "status": "active"
        }

        self.assertEqual(
            effective_status(
                track,
                dt.date(2026, 12, 1),
                self.learning["tracks"]
            ),
            "Blocked"
        )

    def test_empty_dashboard(self):

        result = generate_dashboard(
            self.analytics,
            self.learning,
            self.repositories
        )

        self.assertIn(
            "Learning begins on 01 December 2026",
            result
        )

        self.assertIn("Machine Learning", result)

        self.assertIn("N/A", result)

    def test_disabled_repository(self):

        result = generate_repositories(
            self.analytics,
            self.repositories
        )

        self.assertIn(
            "Linear-Regression",
            result
        )

        self.assertNotIn(
            "Disabled-repository",
            result
        )

    def test_preserve_readme(self):

        original = (
            "# Original title\n\n"
            + START_MARKER
            + "\nOld dashboard\n"
            + END_MARKER
            + "\n\n## Existing documentation\n"
        )

        result = update_readme(
            original,
            "New dashboard"
        )

        self.assertIn(
            "# Original title",
            result
        )

        self.assertIn(
            "## Existing documentation",
            result
        )

        self.assertIn(
            "New dashboard",
            result
        )

        self.assertNotIn(
            "Old dashboard",
            result
        )

    def test_missing_markers(self):

        with self.assertRaises(ValueError):

            update_readme(
                "# README without markers",
                "Dashboard"
            )

    def test_duplicate_markers(self):

        content = (
            START_MARKER
            + START_MARKER
            + END_MARKER
        )

        with self.assertRaises(ValueError):

            update_readme(
                content,
                "Dashboard"
            )

    def test_idempotent_update(self):

        original = (
            START_MARKER
            + "\nOld dashboard\n"
            + END_MARKER
        )

        first = update_readme(
            original,
            "Dashboard"
        )

        second = update_readme(
            first,
            "Dashboard"
        )

        self.assertEqual(first, second)


if __name__ == "__main__":

    unittest.main()
